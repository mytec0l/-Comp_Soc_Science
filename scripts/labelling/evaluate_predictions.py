"""Evaluate saved predictions against the unchanged human reference; no API calls."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd


LABELS = ['bullish', 'bearish', 'mixed_uncertain', 'no_expectation', 'unratable']


def binary_metrics(actual, predicted):
    tp = int((actual & predicted).sum())
    fp = int((~actual & predicted).sum())
    fn = int((actual & ~predicted).sum())
    tn = int((~actual & ~predicted).sum())
    return dict(tp=tp, fp=fp, fn=fn, tn=tn,
                accuracy=(tp + tn) / len(actual),
                precision=tp / (tp + fp) if tp + fp else None,
                recall=tp / (tp + fn) if tp + fn else None,
                f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None)


def evaluate(prediction_path, reference_path, split, reviewed_reference=False):
    predictions = pd.read_csv(prediction_path, dtype=str, keep_default_na=False)
    reference = pd.read_csv(reference_path, dtype=str, keep_default_na=False)
    reference = reference.loc[reference.split.eq(split)].set_index('record_id').sort_index()
    if not predictions.record_id.is_unique or not reference.index.is_unique:
        raise ValueError('Duplicate record IDs')
    predictions = predictions.set_index('record_id').sort_index()
    if reference.empty or set(predictions.index) != set(reference.index):
        raise ValueError('Prediction IDs must match the complete reference split')
    comparison_columns = reference.columns.drop(['human_label', 'has_buy_hold_sell_call']) if reviewed_reference else reference.columns
    if not predictions[comparison_columns].equals(reference[comparison_columns]):
        raise ValueError('Input fields or human labels differ from the current reference')
    if not predictions.llm_label.isin(LABELS).all() or not reference.human_label.isin(LABELS).all():
        raise ValueError('Unknown category')
    if not reference.has_buy_hold_sell_call.isin(['yes', 'no']).all():
        raise ValueError('Invalid human call flags')
    flags = predictions.llm_has_buy_hold_sell_call.str.lower()
    if not flags.isin(['true', 'false']).all():
        raise ValueError('Invalid model call flags')
    cm = pd.crosstab(reference.human_label, predictions.llm_label).reindex(
        index=LABELS, columns=LABELS, fill_value=0)
    per_class = []
    for label in LABELS:
        metrics = binary_metrics(reference.human_label.eq(label), predictions.llm_label.eq(label))
        per_class.append(dict(label=label, support=int(cm.loc[label].sum()),
                              predicted=int(cm[label].sum()), **metrics))
    correct = reference.human_label.eq(predictions.llm_label)
    return dict(
        reference=('Post-hoc assistant-reviewed annotation; NOT independent test accuracy or a model improvement'
                   if reviewed_reference else 'Single human annotation; agreement is not an error-free gold-standard accuracy'),
        reviewed_reference=reviewed_reference,
        split=split, n=len(reference), matches=int(correct.sum()), accuracy=float(correct.mean()),
        reference_sha256=hashlib.sha256(Path(reference_path).read_bytes()).hexdigest(),
        predictions_sha256=hashlib.sha256(Path(prediction_path).read_bytes()).hexdigest(),
        models=sorted(predictions.llm_model.unique().tolist()),
        macro_f1=sum(row['f1'] or 0 for row in per_class) / len(LABELS),
        majority_class_baseline=float(reference.human_label.value_counts().max() / len(reference)),
        per_class=per_class, label_order=LABELS,
        confusion_rows_reference_columns_model=cm.values.tolist(),
        buy_hold_sell_call=binary_metrics(reference.has_buy_hold_sell_call.eq('yes'), flags.eq('true')),
        call_always_no_baseline=float(reference.has_buy_hold_sell_call.eq('no').mean()),
        bullish_vs_other_exploratory=binary_metrics(reference.human_label.eq('bullish'), predictions.llm_label.eq('bullish')),
        caveat='Bullish-vs-other focus was selected after test inspection; it is exploratory, not an independently validated new task. Equal-month validation does not estimate corpus-weighted accuracy.',
        by_month=reference.assign(correct=correct).groupby('month').correct.agg(['sum', 'count']).to_dict('index'),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predictions', type=Path, required=True)
    parser.add_argument('--reference', type=Path, default=Path('annotations/manual_validation_sheet.csv'))
    parser.add_argument('--split', default='test')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reviewed-reference', action='store_true',
                        help='Explicitly compare unchanged predictions with revised labels; marks results as post-hoc')
    args = parser.parse_args()
    result = evaluate(args.predictions, args.reference, args.split, args.reviewed_reference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"{result['matches']}/{result['n']} agreement ({result['accuracy']:.1%}); macro-F1 {result['macro_f1']:.3f}")
    print(f"Saved metrics: {args.output}")


if __name__ == '__main__':
    main()
