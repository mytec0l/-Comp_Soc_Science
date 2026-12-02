"""Reduce the existing hash-ranked scoring sample without changing human labels.

The salt matches prepare_samples.py: top 40 of its top 80 is the same
selection as taking top 40 directly from the original eligible corpus.
"""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SALT = 'gme-window-cap80'


def reduce_sample(source, cap):
    if cap < 1 or cap > 80:
        raise ValueError('Cap must be between 1 and the source cap of 80')
    if source.empty or not source.record_id.is_unique:
        raise ValueError('Source must contain unique records')
    group = ['date_ny', 'window']
    expected = source.groupby(group).size().clip(upper=cap)
    ranked = source.assign(_rank=source.record_id.map(
        lambda rid: hashlib.sha256(f'{SALT}|{rid}'.encode()).hexdigest()))
    selected = (ranked.sort_values(['_rank', 'record_id']).groupby(group).head(cap)
                .sort_values(group + ['_rank', 'record_id']).drop(columns='_rank').reset_index(drop=True))
    if not selected.groupby(group).size().equals(expected):
        raise ValueError('Sampling changed stratum coverage')
    original = source.set_index('record_id').loc[selected.record_id].reset_index()
    if not original[selected.columns].equals(selected):
        raise ValueError('Source content changed')
    return selected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'data/intermediate/window_sample_18k.csv')
    parser.add_argument('--output',type=Path,default=ROOT/'data/intermediate/window_sample_cap40.csv')
    parser.add_argument('--cap-per-window',type=int,default=40)
    args=parser.parse_args()
    manifest=args.output.with_suffix('.manifest.json')
    if args.output.exists() or manifest.exists():
        raise FileExistsError('Output already exists; choose a new output to preserve previous samples')
    source=pd.read_csv(args.input,dtype=str,keep_default_na=False)
    selected=reduce_sample(source,args.cap_per_window)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    selected.to_csv(args.output,index=False,encoding='utf-8-sig')
    assert pd.read_csv(args.output,dtype=str,keep_default_na=False).equals(selected)
    metadata=dict(source=str(args.input),source_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
                  output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
                  source_rows=len(source),selected_rows=len(selected),cap_per_window=args.cap_per_window,
                  hash_salt=SALT,selection='Lowest SHA256(salt|record_id) in each date_ny × window; no label-based selection',
                  complete_trading_days=int(selected.date_ny.nunique()),
                  strata=int(selected.groupby(['date_ny','window']).ngroups),
                  month_window_counts=selected.groupby(['month','window']).size().rename('n').reset_index().to_dict('records'),
                  interpretation='Sampling cap preserves date/window coverage, not equal month counts. Use within-window proportions and actual n; pooled monthly proportions need population weights if estimating corpus-wide shares.',
                  reason='Reduce annotation costs; 40 rather than 80 per date/window increases sampling uncertainty. Original scoring sample and annotations are untouched.')
    manifest.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(f'Saved {len(selected):,} records across {metadata["complete_trading_days"]} days / {metadata["strata"]} strata -> {args.output}')
    print(selected.groupby(['month','window']).size().unstack().to_string())


if __name__=='__main__':
    main()
