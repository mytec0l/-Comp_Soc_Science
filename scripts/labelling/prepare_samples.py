"""Prepare the blind human-validation sheet and stratified window scoring sample."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PRE_OPEN_END_MINUTE = 9 * 60 + 30
POST_CLOSE_START_MINUTE = 16 * 60


def sha_rank(salt: str, series: pd.Series) -> pd.Series:
    return series.map(lambda v: hashlib.sha256(f"{salt}|{v}".encode("utf-8")).hexdigest())


def load_pilot_ids(reddit_path: Path, chunksize: int) -> set[str]:
    """Recompute the 24-record pilot sample IDs so validation stays strictly disjoint."""
    parts = []
    cols = ["record_id", "record_type", "date_ny", "full_text"]
    for chunk in pd.read_csv(reddit_path, usecols=cols, dtype=str,
                             keep_default_na=False, chunksize=chunksize):
        chunk["month"] = chunk["date_ny"].str[:7]
        sub = chunk.loc[chunk["month"].between("2020-11", "2021-04") &
                        chunk["full_text"].str.strip().ne("")].copy()
        if sub.empty:
            continue
        sub["sample_rank"] = sha_rank("gme-examples-42", sub["record_id"])
        parts.append(sub.sort_values("sample_rank").groupby(["month", "record_type"]).head(2))

    examples = (pd.concat(parts, ignore_index=True)
                .sort_values("sample_rank")
                .groupby(["month", "record_type"]).head(2))
    if len(examples) != 24:
        raise ValueError(f"Expected 24 pilot records, found {len(examples)}")
    return set(examples["record_id"])


def build_samples(args: argparse.Namespace) -> None:
    if args.cap_per_window <= 0 or args.chunksize <= 0:
        raise ValueError("Sampling cap and chunk size must be positive")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    val_path = args.validation_sheet
    val_path.parent.mkdir(parents=True, exist_ok=True)
    win_path = args.output_dir / "window_sample_18k.csv"
    if not args.overwrite and (val_path.exists() or win_path.exists()):
        raise FileExistsError("Output files already exist; pass --overwrite to regenerate")

    daily = pd.read_csv(args.daily, parse_dates=["date_ny"])
    trading_dates = set(
        daily.loc[daily["is_trading_day"] & ~daily["is_partial_day"], "date_ny"]
        .dt.strftime("%Y-%m-%d")
    )
    pilot_ids = load_pilot_ids(args.reddit, args.chunksize)
    manifest_path = Path(__file__).with_name("validation_manifest.json")
    manifest = pd.DataFrame(json.loads(manifest_path.read_text(encoding="utf-8"))["records"])
    if len(manifest) != 240 or not manifest["record_id"].is_unique:
        raise ValueError("Invalid frozen validation manifest")
    manifest_ids = set(manifest["record_id"])

    window_parts = []
    val_parts = []
    cols = ["record_id", "record_type", "subreddit", "date_ny", "created_utc",
            "text_status", "full_text", "parent_post_title"]

    for chunk in pd.read_csv(args.reddit, usecols=cols, dtype=str,
                             keep_default_na=False, chunksize=args.chunksize):
        mask = (chunk["date_ny"].isin(trading_dates) &
                chunk["text_status"].isin(["available", "title_only"]))
        sub = chunk.loc[mask].copy()
        if sub.empty:
            continue

        dt_ny = pd.to_datetime(sub["created_utc"], utc=True).dt.tz_convert("America/New_York")
        mins = dt_ny.dt.hour * 60 + dt_ny.dt.minute
        sub["window"] = ""
        sub.loc[mins < PRE_OPEN_END_MINUTE, "window"] = "pre_open"
        sub.loc[mins >= POST_CLOSE_START_MINUTE, "window"] = "post_close"
        sub = sub.loc[sub["window"].ne("")].copy()
        if sub.empty:
            continue
        sub["month"] = sub["date_ny"].str[:7]

        sub["win_rank"] = sha_rank("gme-window-cap80", sub["record_id"])
        window_parts.append(sub.sort_values("win_rank").groupby(["date_ny", "window"]).head(args.cap_per_window))

        val_cand = sub.loc[sub["record_id"].isin(manifest_ids)].copy()
        val_cand["val_rank"] = sha_rank("gme-val-360", val_cand["record_id"])
        val_parts.append(val_cand.sort_values("val_rank").groupby(["month", "window", "record_type"]).head(24))

    window_sample = (pd.concat(window_parts, ignore_index=True)
                     .sort_values("win_rank")
                     .groupby(["date_ny", "window"], as_index=False).head(args.cap_per_window)
                     .sort_values(["date_ny", "window", "win_rank"])
                     .drop(columns=["win_rank", "val_rank"], errors="ignore")
                     .reset_index(drop=True))

    val_pool = (pd.concat(val_parts, ignore_index=True)
                .sort_values("val_rank")
                .groupby(["month", "window", "record_type"], as_index=False).head(24))
    # The historical 360-row sample was reduced before completion. Its exact
    # balanced subset is frozen by ID; never choose a new subset using labels.
    validation = manifest.merge(val_pool, on="record_id", how="inner", validate="one_to_one")
    expected = {(month, split, window, kind): count
                for month in pd.period_range("2020-11", "2021-04", freq="M").astype(str)
                for split in ["dev", "test"] for window in ["pre_open", "post_close"]
                for kind, count in [("comment", 8), ("submission", 2)]}
    if validation.groupby(["month", "split", "window", "record_type"]).size().to_dict() != expected:
        raise ValueError("Frozen validation sample is incomplete or its strata changed")
    validation["human_label"] = ""
    validation["has_buy_hold_sell_call"] = ""

    if len(validation) != 240 or not validation["record_id"].is_unique:
        raise ValueError("Validation sample count or uniqueness check failed")
    if not set(validation["record_id"]).isdisjoint(pilot_ids):
        raise ValueError("Validation sample overlaps pilot examples")
    if window_sample["date_ny"].nunique() != len(trading_dates):
        raise ValueError("Window sample does not cover all complete trading days")

    sheet_cols = [
        "sample_id", "split", "month", "window", "record_type", "subreddit",
        "record_id", "parent_post_title", "full_text",
        "human_label", "has_buy_hold_sell_call",
    ]
    if val_path.exists():
        # Never overwrite human work, even with --overwrite. Check identity,
        # content and split before refreshing the separate scoring sample.
        existing = pd.read_csv(val_path, dtype=str, keep_default_na=False)
        compare_cols = [c for c in sheet_cols if c not in
                        {"human_label", "has_buy_hold_sell_call"}]
        if not existing["record_id"].is_unique:
            raise ValueError("Existing validation has duplicate record IDs; refusing to overwrite")
        old = existing[compare_cols].sort_values("record_id").reset_index(drop=True)
        new = validation[compare_cols].astype(str).sort_values("record_id").reset_index(drop=True)
        if not old.equals(new):
            raise ValueError("Existing validation differs from generated sample; use a separate output directory. Human labels were not changed.")
        print("Existing validation sheet verified and preserved byte-for-byte.")
    else:
        validation[sheet_cols].to_csv(val_path, index=False, encoding="utf-8-sig")
    window_sample.to_csv(win_path, index=False, encoding="utf-8-sig")

    print(f"Validation sheet ready: {len(validation):,} rows -> {val_path}")
    print(f"Saved window sample:    {len(window_sample):,} rows -> {win_path}")
    print(validation.groupby(["split", "window", "record_type"]).size().unstack(fill_value=0))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reddit", type=Path, default=ROOT / "data/final/reddit_final.csv")
    parser.add_argument("--daily", type=Path, default=ROOT / "data/final/daily_final.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/intermediate",
                        help="Directory for the generated window scoring sample")
    parser.add_argument("--validation-sheet", type=Path,
                        default=ROOT / "annotations/manual_validation_sheet.csv",
                        help="Human annotation CSV (existing annotations are preserved)")
    parser.add_argument("--cap-per-window", type=int, default=80)
    parser.add_argument("--chunksize", type=int, default=250_000)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    build_samples(args)


if __name__ == "__main__":
    main()
