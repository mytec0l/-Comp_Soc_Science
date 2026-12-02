"""Build the two final research datasets from existing local inputs only."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import sys

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.market_data.nyse_calendar import session_flags

INPUT_COLUMNS = [
    "record_type", "id", "subreddit", "author", "created_utc", "title",
    "body", "selftext", "link_id", "parent_id", "score", "author_created_utc",
    "source_file", "permalink", "author_fullname", "is_submitter",
    "controversiality", "retrieved_on", "retrieved_utc", "total_awards_received",
]

OUTPUT_COLUMNS = [
    "record_id", "record_type", "subreddit", "author", "author_fullname",
    "author_created_utc", "account_age_days", "is_new_account_2021",
    "created_utc", "date_ny", "ny_hour", "is_nyse_open",
    "thread_id", "parent_id", "parent_post_title",
    "full_text", "text_status", "char_count", "word_count",
    "score", "total_awards_received", "controversiality", "is_submitter",
    "retrieved_utc",
    "has_hold_slang", "has_dd_terms", "has_robinhood_outrage", "has_other_meme_ticker",
    "permalink", "source_file",
]

HOLD_RE = re.compile(
    r"\b(?:hold|hodl|diamond\s*hands?|apes?|to\s+the\s+moon|tendies|rocket)\b|[🚀💎🙌🦍]",
    re.IGNORECASE,
)
DD_RE = re.compile(
    r"\b(?:short\s+interest|short\s+squeeze|gamma\s+squeeze|float|sec|13f|ftd|"
    r"failure\s+to\s+deliver|options|calls|puts|strike|expiry|dd|due\s+diligence|"
    r"fundamental|valuation)\b",
    re.IGNORECASE,
)
RH_RE = re.compile(
    r"\b(?:robinhood|vlad|citadel|melvin|rigged|manipulat\w*|halt(?:ed)?|"
    r"restrict\w*|buy\s+button)\b",
    re.IGNORECASE,
)
OTHER_TICKER_RE = re.compile(
    r"\b(?:AMC|BB|NOK|KOSS|EXPR|NAKD|BBBY|SLV|PLTR)\b"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def clean_text(values):
    # Preserve paragraphs, case, punctuation, emoji, URLs and repeated messages.
    return (values.str.replace("\r\n", "\n", regex=False)
            .str.replace("\r", "\n", regex=False)
            .str.replace(r"[^\S\n]+", " ", regex=True)
            .str.replace(r" *\n *", "\n", regex=True)
            .str.replace(r"\n{3,}", "\n\n", regex=True).str.strip())


def epoch(values):
    numbers = pd.to_numeric(values, errors="coerce")
    numbers = numbers.where(np.isfinite(numbers) & numbers.mod(1).eq(0))
    return pd.to_datetime(numbers, unit="s", utc=True, errors="coerce")


def integer_field(values, name, changes, nonnegative=False):
    numbers = pd.to_numeric(values, errors="coerce")
    valid = np.isfinite(numbers) & numbers.mod(1).eq(0) & numbers.abs().lt(2**63)
    if nonnegative:
        valid &= numbers.ge(0)
    changes[f"invalid_{name}_set_null"] += int((values.ne("") & ~valid).sum())
    return numbers.where(valid).astype("Int64")


def boolean_field(values, name, changes):
    values = values.str.strip().str.lower()
    parsed = values.map({"true": True, "false": False, "1": True, "0": False,
                         "1.0": True, "0.0": False}).astype("boolean")
    changes[f"invalid_{name}_set_null"] += int((values.ne("") & parsed.isna()).sum())
    return parsed


def load_post_titles(path, chunksize, filtered_dir=None):
    """Load post titles from gamestop_clean.csv and supplement from RedditFiltered/RS_*.csv."""
    titles = {}
    print("Loading parent-post titles from the existing corpus...", flush=True)
    for chunk in pd.read_csv(path, usecols=["record_type", "id", "title"],
                             dtype=str, keep_default_na=False, chunksize=chunksize):
        posts = chunk.loc[chunk["record_type"].str.strip().str.lower().eq("submission")]
        ids = posts["id"].str.strip().str.lower()
        require(ids.str.fullmatch(r"[a-z0-9]+").all(), "Invalid post ID in context lookup")
        cleaned = clean_text(posts["title"])
        for key, title in zip("t3_" + ids, cleaned):
            require(key not in titles or titles[key] == title, f"Conflicting post title: {key}")
            if title:
                titles[key] = title

    if filtered_dir is not None and filtered_dir.exists():
        rs_files = sorted(filtered_dir.glob("RS_*.csv"))
        if rs_files:
            print(f"Supplementing parent-post titles from {len(rs_files)} RS_*.csv files...", flush=True)
            for rs_file in rs_files:
                header = pd.read_csv(rs_file, nrows=0).columns.tolist()
                if "id" not in header or "title" not in header:
                    continue
                for chunk in pd.read_csv(rs_file, usecols=["id", "title"], dtype=str,
                                         keep_default_na=False, chunksize=chunksize):
                    ids = chunk["id"].str.strip().str.lower()
                    valid = ids.str.fullmatch(r"[a-z0-9]+")
                    cleaned = clean_text(chunk.loc[valid, "title"])
                    for key, title in zip("t3_" + ids.loc[valid], cleaned):
                        if key not in titles and title:
                            titles[key] = title

    print(f"Loaded {len(titles):,} post titles", flush=True)
    return titles


def prepare(chunk, changes, start, end, post_titles):
    kind = chunk["record_type"].str.strip().str.lower()
    require(kind.isin(["comment", "submission"]).all(), "Unexpected record_type")
    comments = kind.eq("comment")
    prefix = pd.Series(np.where(comments, "t1_", "t3_"), index=chunk.index)
    ids = chunk["id"].str.strip().str.lower()
    require(ids.str.fullmatch(r"[a-z0-9]+").all(), "Missing or malformed record id")

    out = pd.DataFrame(index=chunk.index)
    out["record_id"] = prefix + ids
    out["record_type"] = kind
    out["subreddit"] = chunk["subreddit"].str.strip().str.lower()
    require(out["subreddit"].ne("").all(), "Missing subreddit")

    author = chunk["author"].str.strip()
    unknown = author.str.lower().isin(["", "[deleted]", "[removed]"])
    changes["unknown_author_records"] += int(unknown.sum())
    out["author"] = author.mask(unknown, pd.NA)

    fullname = chunk["author_fullname"].str.strip().str.lower()
    valid_fullname = fullname.str.fullmatch(r"t2_[a-z0-9]+")
    changes["invalid_author_fullname_set_null"] += int((fullname.ne("") & ~valid_fullname).sum())
    out["author_fullname"] = fullname.where(valid_fullname & ~unknown, pd.NA)

    out["created_utc"] = epoch(chunk["created_utc"])
    require(out["created_utc"].notna().all(), "Invalid record creation timestamp")
    require(out["created_utc"].ge(start).all() and out["created_utc"].lt(end).all(),
            "Record outside declared UTC coverage; check --coverage-start/--coverage-end")

    ny_dt = out["created_utc"].dt.tz_convert("America/New_York")
    out["date_ny"] = ny_dt.dt.date
    out["ny_hour"] = ny_dt.dt.hour.astype("Int64")
    out["is_nyse_open"] = session_flags(out["created_utc"])["is_nyse_open"]

    account_created = epoch(chunk["author_created_utc"])
    invalid_age = account_created.lt(pd.Timestamp("1970-01-01", tz="UTC")) | account_created.gt(out["created_utc"])
    supplied_age = chunk["author_created_utc"].ne("")
    changes["invalid_author_created_utc_set_null"] += int((supplied_age & (account_created.isna() | invalid_age)).sum())
    changes["author_created_utc_removed_for_unknown_author"] += int((unknown & account_created.notna() & ~invalid_age).sum())
    out["author_created_utc"] = account_created.mask(invalid_age | unknown)

    valid_age = out["author_created_utc"].notna()
    age_days = ((out["created_utc"] - out["author_created_utc"]).dt.total_seconds() / 86400.0).round().astype("Int64")
    out["account_age_days"] = age_days.where(valid_age, pd.NA)
    jan2021 = pd.Timestamp("2021-01-01", tz="UTC")
    out["is_new_account_2021"] = out["author_created_utc"].ge(jan2021).where(valid_age, pd.NA).astype("boolean")

    title = clean_text(chunk["title"]).where(~comments, "")
    body = clean_text(chunk["body"].where(comments, chunk["selftext"]))
    deleted = body.str.lower().eq("[deleted]")
    removed = body.str.lower().eq("[removed]")
    body = body.mask(deleted | removed, "")
    title = title.mask(title.str.lower().isin(["[deleted]", "[removed]"]), "")

    status = pd.Series("available", index=chunk.index)
    status.loc[body.eq("")] = "empty"
    status.loc[~comments & body.eq("") & title.ne("")] = "title_only"
    status.loc[deleted] = "deleted"
    status.loc[removed] = "removed"
    out["text_status"] = status

    # Unified full_text eliminates 85.94% structural nulls in `title`
    has_title = (~comments) & title.ne("")
    has_body = body.ne("")
    full_text = body.copy()
    full_text = full_text.where(~(has_title & ~has_body), title)
    full_text = full_text.where(~(has_title & has_body), title + "\n\n" + body)
    out["full_text"] = full_text.mask(full_text.eq(""), pd.NA)
    out["char_count"] = full_text.str.len().astype("Int64")
    out["word_count"] = full_text.str.split().str.len().astype("Int64")

    # Behavioral & lexical indicators (0% null)
    out["has_hold_slang"] = full_text.str.contains(HOLD_RE, regex=True).astype("boolean")
    out["has_dd_terms"] = full_text.str.contains(DD_RE, regex=True).astype("boolean")
    out["has_robinhood_outrage"] = full_text.str.contains(RH_RE, regex=True).astype("boolean")
    out["has_other_meme_ticker"] = full_text.str.contains(OTHER_TICKER_RE, regex=True).astype("boolean")

    link = chunk["link_id"].str.strip().str.lower()
    valid_link = link.str.fullmatch(r"t3_[a-z0-9]+")
    changes["invalid_comment_link_id_set_null"] += int((comments & link.ne("") & ~valid_link).sum())
    out["thread_id"] = link.where(valid_link, pd.NA).where(comments, out["record_id"])

    parent = chunk["parent_id"].str.strip().str.lower()
    valid_parent = parent.str.fullmatch(r"t[13]_[a-z0-9]+")
    changes["invalid_comment_parent_id_set_null"] += int((comments & parent.ne("") & ~valid_parent).sum())
    out["parent_id"] = parent.where(comments & valid_parent, pd.NA)

    context_title = out["thread_id"].map(post_titles).where(comments, pd.NA).astype("string")
    out["parent_post_title"] = context_title.mask(
        context_title.fillna("").str.lower().isin(["", "[deleted]", "[removed]"]), pd.NA)

    out["score"] = integer_field(chunk["score"], "score", changes)
    out["total_awards_received"] = integer_field(chunk["total_awards_received"], "total_awards_received", changes, nonnegative=True)
    out["controversiality"] = integer_field(chunk["controversiality"].where(comments, ""),
                                            "controversiality", changes, nonnegative=True)
    out["is_submitter"] = boolean_field(chunk["is_submitter"].where(comments, ""), "is_submitter", changes)

    retrieved = epoch(chunk["retrieved_utc"]).fillna(epoch(chunk["retrieved_on"]))
    bad_retrieved = retrieved.notna() & retrieved.lt(out["created_utc"])
    changes["invalid_retrieved_utc_set_null"] += int(bad_retrieved.sum())
    out["retrieved_utc"] = retrieved.mask(bad_retrieved)

    permalink = chunk["permalink"].str.strip()
    permalink = permalink.where(~permalink.str.startswith("/"), "https://www.reddit.com" + permalink)
    out["permalink"] = permalink.mask(permalink.eq(""), pd.NA)
    out["source_file"] = chunk["source_file"].str.strip()
    require(out["source_file"].ne("").all(), "Missing source_file")

    return out[OUTPUT_COLUMNS]


def load_prices(path):
    prices = pd.read_csv(path, usecols=["date", "close", "volume"])
    prices["date_ny"] = pd.to_datetime(prices.pop("date"), format="%Y-%m-%d", errors="raise")
    require(prices["date_ny"].notna().all() and not prices["date_ny"].duplicated().any(),
            "Missing or duplicated market date")
    prices = prices.sort_values("date_ny")
    prices["close_adjusted_usd"] = pd.to_numeric(prices.pop("close"), errors="raise")
    require((np.isfinite(prices["close_adjusted_usd"]) & prices["close_adjusted_usd"].gt(0)).all(), "Invalid closing price")
    prices["volume"] = pd.to_numeric(prices["volume"], errors="raise")
    require((np.isfinite(prices["volume"]) & prices["volume"].ge(0) & prices["volume"].mod(1).eq(0)).all(), "Invalid volume")
    prices["volume"] = prices["volume"].astype("Int64")
    prices["return_pct"] = prices["close_adjusted_usd"].pct_change(fill_method=None) * 100
    prices["abs_return_pct"] = prices["return_pct"].abs()
    prices["is_trading_day"] = True
    return prices


def build(args):
    start = pd.Timestamp(args.coverage_start, tz="UTC")
    end = pd.Timestamp(args.coverage_end, tz="UTC")
    require(start < end, "Coverage end must follow start")
    require(args.chunksize > 0, "chunksize must be positive")
    require(args.min_bytes >= 0, "min-bytes must be nonnegative")

    source_header = pd.read_csv(args.reddit, nrows=0).columns.tolist()
    require(set(INPUT_COLUMNS) <= set(source_header), "Required Reddit input columns are missing")
    prices = load_prices(args.prices)
    args.output.mkdir(parents=True, exist_ok=True)
    names = ["reddit_final.csv", "daily_final.csv"]
    require(args.overwrite or not any((args.output / name).exists() for name in names),
            "Final output already exists; use --overwrite to replace generated outputs")

    post_titles = load_post_titles(args.reddit, args.chunksize, args.reddit_filtered)
    changes = Counter()
    totals = Counter()
    by_type, statuses, missing = (Counter() for _ in range(3))
    daily_counts, daily_known, daily_authors = Counter(), Counter(), defaultdict(set)
    seen, posts, thread_counts = {}, set(), Counter()

    with tempfile.TemporaryDirectory(prefix=".build-", dir=args.output) as work:
        work = Path(work)
        with (work / names[0]).open("w", encoding="utf-8-sig", newline="") as writer:
            written_header = False
            reader = pd.read_csv(args.reddit, usecols=INPUT_COLUMNS, dtype=str,
                                 keep_default_na=False, chunksize=args.chunksize, encoding="utf-8")
            for number, chunk in enumerate(reader, 1):
                totals["input_rows"] += len(chunk)
                out = prepare(chunk, changes, start, end, post_titles)
                keep = []
                for position, (key, row) in enumerate(zip(out["record_id"], chunk[INPUT_COLUMNS].itertuples(index=False, name=None))):
                    digest = hashlib.blake2b(json.dumps(row, ensure_ascii=False).encode("utf-8"), digest_size=16).digest()
                    if key in seen:
                        require(seen[key] == digest, f"Conflicting duplicate record: {key}")
                        totals["exact_duplicate_rows_removed"] += 1
                    else:
                        seen[key] = digest
                        keep.append(position)
                out = out.iloc[keep]
                if out.empty:
                    continue
                totals["output_rows"] += len(out)
                by_type.update(out["record_type"].value_counts().to_dict())
                statuses.update(out["text_status"].value_counts().to_dict())
                missing.update(out.isna().sum().to_dict())
                daily_counts.update(out.groupby(["date_ny", "record_type"]).size().to_dict())
                known = out.loc[out["author"].notna()]
                daily_known.update(known.groupby("date_ny").size().to_dict())
                for day, group in known.groupby("date_ny"):
                    daily_authors[day].update(group["author"].str.lower())
                is_post = out["record_type"].eq("submission")
                posts.update(out.loc[is_post, "record_id"])
                thread_counts.update(out.loc[~is_post, "thread_id"].dropna().value_counts().to_dict())
                out.to_csv(writer, index=False, header=not written_header,
                           date_format="%Y-%m-%dT%H:%M:%SZ", lineterminator="\n")
                written_header = True
                print(f"Chunk {number}: {totals['input_rows']:,} read; {totals['output_rows']:,} retained", flush=True)

        require(totals["output_rows"] > 0, "Empty Reddit output")
        csv_bytes = (work / names[0]).stat().st_size
        require(csv_bytes >= args.min_bytes,
                f"Reddit CSV is {csv_bytes:,} bytes, below required {args.min_bytes:,}; existing outputs were not replaced")

        first_day = start.tz_convert("America/New_York").normalize()
        last_day = (end - pd.Timedelta(nanoseconds=1)).tz_convert("America/New_York").normalize()
        local_days = pd.date_range(first_day, last_day, freq="D")
        daily = pd.DataFrame({"date_ny": local_days.tz_localize(None)})
        dates = daily["date_ny"].dt.date
        daily["comments"] = [daily_counts[(day, "comment")] for day in dates]
        daily["submissions"] = [daily_counts[(day, "submission")] for day in dates]
        daily["total_records"] = daily["comments"] + daily["submissions"]
        daily["known_author_records"] = [daily_known[day] for day in dates]
        daily["unique_authors"] = [len(daily_authors[day]) for day in dates]
        daily["records_per_author"] = daily["known_author_records"].div(daily["unique_authors"].replace(0, np.nan))
        daily = daily.merge(prices, on="date_ny", how="left", validate="one_to_one")
        daily["is_trading_day"] = daily["is_trading_day"].eq(True)
        next_midnights = pd.date_range(first_day, periods=len(local_days) + 1, freq="D")[1:]
        daily["is_partial_day"] = (local_days.tz_convert("UTC") < start) | (next_midnights.tz_convert("UTC") > end)

        require(int(daily["total_records"].sum()) == totals["output_rows"], "Daily/record count mismatch")
        require(daily["unique_authors"].le(daily["known_author_records"]).all(), "Author count mismatch")
        require(daily["known_author_records"].le(daily["total_records"]).all(), "Known-author records exceed total")
        require(daily.loc[~daily["is_trading_day"], ["close_adjusted_usd", "volume", "return_pct"]].isna().all().all(), "Market values on non-market dates")
        daily.to_csv(work / names[1], index=False, date_format="%Y-%m-%d", encoding="utf-8-sig", lineterminator="\n")

        check_rows = 0
        check_daily = Counter()
        for check in pd.read_csv(work / names[0], dtype=str, keep_default_na=False,
                                 chunksize=args.chunksize, encoding="utf-8-sig"):
            require(check.columns.tolist() == OUTPUT_COLUMNS, "Unexpected output CSV columns")
            check_rows += len(check)
            check_daily.update(check.groupby(["date_ny", "record_type"]).size().to_dict())
        require(check_rows == totals["output_rows"], "Reddit CSV row count mismatch")
        require(check_daily == Counter({(day.isoformat(), kind): count
                                        for (day, kind), count in daily_counts.items()}),
                "Persisted Reddit CSV daily counts mismatch")
        csv_check = pd.read_csv(work / names[1])
        require(int(csv_check["total_records"].sum()) == totals["output_rows"], "CSV count mismatch")

        referenced = sum(thread_counts.values())
        matched = sum(count for key, count in thread_counts.items() if key in posts)
        all_authors = set().union(*daily_authors.values())
        for name in names:
            pending = args.output / ("." + name + ".pending")
            shutil.copyfile(work / name, pending)
            try:
                pending.replace(args.output / name)
            except OSError as exc:
                raise OSError(f"Could not replace {name}; the validated new CSV is preserved at {pending}. "
                              "Close any app holding the existing file and retry the replacement.") from exc

    null_pct = {col: round(cnt / totals["output_rows"] * 100, 2) for col, cnt in missing.items()}
    summary = {
        "output": str(args.output),
        "input_rows": totals["input_rows"],
        "output_rows": totals["output_rows"],
        "columns": len(OUTPUT_COLUMNS),
        "csv_bytes": csv_bytes,
        "csv_gib": round(csv_bytes / 1024**3, 4),
        "exact_duplicates_removed": totals["exact_duplicate_rows_removed"],
        "rows_by_type": dict(by_type),
        "text_status_counts": dict(statuses),
        "null_pct": null_pct,
        "cleaning_actions": dict(changes),
        "unique_known_authors": len(all_authors),
        "daily_rows": len(daily),
        "matched_price_days": int(daily["is_trading_day"].sum()),
        "comments_with_parent_post_in_corpus": matched,
        "comments_with_valid_thread_id": referenced,
        "partial_ny_dates": daily.loc[daily["is_partial_day"], "date_ny"].dt.strftime("%Y-%m-%d").tolist(),
        "validation": "CSV files reopened; record counts and daily totals reconcile",
    }
    print(json.dumps(summary, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reddit", type=Path, default=ROOT / "data/intermediate/gamestop_clean.csv")
    parser.add_argument("--reddit-filtered", type=Path, default=ROOT / "data/RedditFiltered",
                        help="Optional directory with RS_*.csv to fill missing parent_post_title")
    parser.add_argument("--prices", type=Path, default=ROOT / "data/intermediate/gme_prices.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data/final")
    parser.add_argument("--coverage-start", default="2020-11-01", help="Inclusive UTC source coverage")
    parser.add_argument("--coverage-end", default="2021-05-01", help="Exclusive UTC source coverage")
    parser.add_argument("--chunksize", type=int, default=100_000)
    parser.add_argument("--min-bytes", type=int, default=1024**3,
                        help="Minimum Reddit CSV size before publishing (default: 1 GiB); use 0 for small test inputs")
    parser.add_argument("--overwrite", action="store_true", help="Replace generated final outputs after successful build")
    args = parser.parse_args()
    args.reddit = args.reddit.resolve()
    args.reddit_filtered = args.reddit_filtered.resolve() if args.reddit_filtered else None
    args.prices = args.prices.resolve()
    args.output = args.output.resolve()
    build(args)


if __name__ == "__main__":
    main()
