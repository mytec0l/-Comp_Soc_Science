"""Simple interactive CLI to fill human_label in manual_validation_sheet.csv."""

import argparse
from pathlib import Path
import textwrap

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
LABEL_KEYS = {
    "1": "bullish",
    "2": "bearish",
    "3": "mixed_uncertain",
    "4": "no_expectation",
    "5": "unratable",
}
CALL_KEYS = {
    "y": "yes",
    "1": "yes",
    "n": "no",
    "0": "no",
    "": "no",
}


def show_record(row: pd.Series, done_count: int, total_count: int) -> None:
    print("\n" + "=" * 78)
    print(
        f"sample_id={row['sample_id']} | split={row['split']} | {row['month']} | "
        f"{row['window']} | {row['record_type']} | r/{row['subreddit']} | "
        f"progress={done_count}/{total_count}"
    )
    if str(row.get("parent_post_title", "")).strip():
        print(f"PARENT POST: {row['parent_post_title']}")
    print("-" * 78)
    for para in str(row["full_text"]).splitlines() or [""]:
        print(textwrap.fill(para, width=78))
    print("-" * 78)
    print(
        "[1] bullish   [2] bearish   [3] mixed_uncertain   "
        "[4] no_expectation   [5] unratable   [b] back   [q] quit"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", type=Path, default=ROOT / "annotations/manual_validation_sheet.csv")
    parser.add_argument("--split", choices=["dev", "test"], default=None, help="Filter to dev or test only")
    parser.add_argument("--start-id", type=int, default=1, help="First sample_id to label (inclusive)")
    parser.add_argument("--end-id", type=int, default=None, help="Last sample_id (default: all rows)")
    args = parser.parse_args()

    df = pd.read_csv(args.sheet, dtype=str, keep_default_na=False)
    sample_ids = df["sample_id"].astype(int)
    mask = sample_ids.between(args.start_id, args.end_id if args.end_id is not None else sample_ids.max())
    if args.split:
        mask &= df["split"].eq(args.split)

    target_indices = list(df.index[mask])
    if not target_indices:
        print("No matching rows found.")
        return

    # Start at the first unlabelled row in the selected slice
    pos = next((i for i, idx in enumerate(target_indices) if not df.at[idx, "human_label"].strip()), 0)
    if df.at[target_indices[pos], "human_label"].strip():
        print("All rows in this selection already have human_label.")
        return

    while 0 <= pos < len(target_indices):
        idx = target_indices[pos]
        row = df.loc[idx]
        done_count = int(df.loc[target_indices, "human_label"].str.strip().ne("").sum())
        show_record(row, done_count, len(target_indices))

        choice = input("Label (1-5 / b / q): ").strip().lower()
        if choice == "q":
            break
        if choice == "b":
            pos = max(0, pos - 1)
            continue
        if choice not in LABEL_KEYS:
            print("Invalid key. Enter 1, 2, 3, 4, 5, b, or q.")
            continue

        call_raw = input("Explicit buy/hold/sell call? [y/N]: ").strip().lower()
        while call_raw not in CALL_KEYS:
            call_raw = input("Enter y or n (Enter = no): ").strip().lower()

        df.at[idx, "human_label"] = LABEL_KEYS[choice]
        df.at[idx, "has_buy_hold_sell_call"] = CALL_KEYS[call_raw]

        df.to_csv(args.sheet, index=False, encoding="utf-8-sig")
        pos += 1

    done_final = int(df.loc[target_indices, "human_label"].str.strip().ne("").sum())
    print(f"\nSaved to {args.sheet} ({done_final}/{len(target_indices)} labelled in this range).")


if __name__ == "__main__":
    main()
