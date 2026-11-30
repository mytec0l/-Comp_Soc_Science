# GameStop Reddit Dataset — Pipeline

The scripts turn raw Reddit dumps into cleaned GameStop-related activity datasets and join daily activity with GME prices.

## Setup and paths

Install Python, pandas and yfinance (`python -m pip install pandas yfinance`), then place the original
`RC_*.csv` and `RS_*.csv` files in `data/RedditFiltered/` inside this repository.
CSV data is excluded from Git and must be supplied separately.

Run the pipeline from the repository root:

```sh
python scripts/reddit_pipeline/filter.py
python scripts/reddit_pipeline/merge.py
python scripts/reddit_pipeline/check.py
python scripts/market_data/download_prices.py
python scripts/market_data/merges_prices.py
```

Optionally, run `python scripts/reddit_pipeline/combine.py` after filtering to produce daily
activity statistics in `data/intermediate/reddit_daily.csv`.

`download_prices.py` requires internet access. Run `notebooks/Data_analysis.ipynb`
with the working directory set to the repository root or `notebooks/`; it reads
the intermediate datasets. Its additional dependencies are Jupyter, NumPy,
Matplotlib and seaborn (`python -m pip install jupyter numpy matplotlib seaborn`).

All data paths are resolved relative to the script's location, independently of
the current working directory or computer username. When running from another
directory, specify the path to the script. The data layout is:

```text
data/
  RedditFiltered/        # Original monthly CSV files (provide these)
  GameStopSubset/         # Filtered CSV files and summary.csv (generated)
  intermediate/
    gamestop_dataset.csv  # Merged Reddit dataset
    gamestop_clean.csv    # Cleaned Reddit dataset
    reddit_daily.csv      # Daily Reddit statistics (UTC)
    gme_prices.csv        # Downloaded GME prices
    daily_reddit_gme.csv  # Daily Reddit activity joined with prices
  final/
    reddit_final.csv     # One row per Reddit record; 35 selected fields
    daily_final.csv      # One row per New York calendar day, with existing prices
```

All five CSV files in `intermediate/` are intermediate datasets. Output
directories are created as needed; `data/` is excluded from Git.

## Final research datasets

**Google Drive (final datasets):** https://drive.google.com/drive/folders/1EaQChGqJW0jlMo84Ubhk6UYkENpJFRK8?usp=sharing

```sh
python -m pip install pandas==3.0.1 numpy==2.3.5 tzdata
python scripts/final_dataset/build_final.py
```

Requires Python 3.11+. Add `--overwrite` to rebuild existing outputs.
Close the output CSVs in other applications before rebuilding.
Using only the existing `gamestop_clean.csv` and `gme_prices.csv`, the script
creates two UTF-8 CSV files in `data/final/`:

- **`reddit_final.csv`**: one post/comment per row; 35 selected fields. Typed
  IDs distinguish posts from comments. Exact duplicates are removed; conflicting
  IDs stop the build. Unknown authors and deleted/removed body placeholders
  become empty cells; `text_status` preserves the reason. Text keeps case,
  punctuation, emoji and paragraphs. Combine `title` and `text` for post content.
  `thread_id` links to a post's `record_id`; some parent posts are absent.
  Added context includes absolute `permalink` URLs, account IDs and flairs,
  moderator/submitter roles, locked/stickied flags, awards, upvote ratios,
  crosspost counts, community-size snapshots, source links and removal reasons.
  `parent_post_title` is the actual root post's title for matched comments only;
  unmatched comments stay empty. It repeats context, not additional observations.
  `is_edited`, `edited_utc` and `retrieved_utc` describe edits and collection time;
  source `retrieved_on`/`retrieved_utc` are unified. Engagement and subscriber
  counts are collection snapshots, not necessarily values at publication time.
- **`daily_final.csv`**: counts, unique known authors, records per known author,
  existing adjusted price/volume, and trading-day returns by New York date.
  Non-market values stay empty; bots are not filtered. `is_trading_day` reflects
  the existing price file, and `is_partial_day` flags source boundary days.

UTC timestamps use `YYYY-MM-DDTHH:MM:SSZ`; `date_ny` uses `YYYY-MM-DD`.
Account creation dates remain nullable, without imputation. Missing CSV values
are empty cells; use `keep_default_na=False` when reading text with pandas.
The default UTC coverage is `[2020-11-01, 2021-05-01)`. The script reads/writes
in chunks, reopens CSVs to verify counts, and prints checks to the console.
The main CSV must reach **1 GiB (1,073,741,824 bytes)** before it replaces an
existing output. Small test inputs can use `--min-bytes 0`. Added fields and
parent titles come from the same existing corpus; no new records are downloaded.
Current build: **1,908,350 records, 35 fields, 1,103,982,835 bytes
(1.104 GB / 1.028 GiB)**, covering November 2020 through April 2021.
Original inputs stay unchanged. No separate documentation or report files are
created. See `python scripts/build_final.py --help` for optional paths and dates.

## Pipeline

**1. `filter.py` — Extract GME-related rows**
Scans raw Reddit comment (`RC_*.csv`) and submission (`RS_*.csv`) files month by month, in 200k-row chunks to keep memory usage low. A regex (`\bGME\b|Game\s*Stop`, case-insensitive) is matched against `body` (comments) or `title` + `selftext` (submissions). Matching rows are written to `GameStopSubset/`, one output file per input file, plus a `summary.csv` with row counts and output size per file.

**2. `merge.py` — Merge filtered files into one dataset**
Merges every `RC_*.csv`/`RS_*.csv` file in `GameStopSubset/` into a single `gamestop_dataset.csv`. First does a header-only pass over all files to build a unified column set (since comment and submission files don't share the exact same schema), then re-reads each file in 100k-row chunks, adds three derived columns — `record_type` (`comment`/`submission`, from the `RC_`/`RS_` prefix), `source_file` (for provenance), and `date` (parsed from `created_utc`) — and reindexes each chunk to the unified column order before appending to the output. This is the exact step that produces the input `check.py` consumes.

**3. `check.py` — Clean the merged dataset**
Takes `gamestop_dataset.csv` (produced by `merge.py`) and:
- drops fully empty columns
- deduplicates by `id` (or full-row if no `id`)
- normalizes `created_utc`/`date` into a single `date` column
- builds a unified `clean_text` field from `title` + `selftext` + `body`, stripping `[deleted]`/`[removed]` placeholders
- prints summary stats (row/column counts, duplicates dropped, breakdown by type/subreddit/month, missing values)

Output: `gamestop_clean.csv`.

**4. `download_prices.py` — Download GME prices**
Downloads daily adjusted OHLCV prices for November 2020 through April 2021 using
yfinance and saves `data/intermediate/gme_prices.csv`.

**5. `merges_prices.py` — Join daily Reddit activity with prices**
Reads `gamestop_clean.csv`, groups comments and submissions by date in
`America/New_York`, and joins them with `gme_prices.csv`. Saves calendar-day
activity, prices, returns and a trading-day flag to
`data/intermediate/daily_reddit_gme.csv`.

**Optional: `combine.py` — Aggregate filtered Reddit files**
Reads `data/GameStopSubset/` and saves counts, unique users and score statistics
by UTC date to `data/intermediate/reddit_daily.csv`.

## Dataset snapshot (from the last `check.py` run)

- **Time range:** November 2020 – April 2021
- **Row count by month:**

| Month | Rows |
|---|---|
| 2020-11 | 14,951 |
| 2020-12 | 42,622 |
| 2021-01 | 683,155 |
| 2021-02 | 540,608 |
| 2021-03 | 497,579 |
| 2021-04 | 129,435 |

This traces the Reddit activity spike around the GameStop short squeeze (late Jan 2021 peak).

- **Shape:** 111 columns after cleaning
- **Row types:** `comment` (from `RC_*` files) and `submission`-derived rows (from `RS_*` files), tracked via `record_type`
- **Key columns:** `record_type`, `source_file`, `date`, `datetime`, `clean_text`, plus ~87 columns with missing values (mostly Reddit metadata like `author_flair_*`, `gallery_data`, `poll_data`, `crosspost_parent_list` — these are mostly empty because most posts don't use those features, not a data quality issue)
- **`clean_text` examples:** short stock-ticker mentions ("AMZN FDX TAN GME") up to full comment threads discussing GME positions and options plays — confirms the filter is correctly capturing GME-related discussion, not noise

## Notes for the report

- The filter is intentionally broad (any GME/GameStop mention), so `gamestop_clean.csv` is a discussion corpus, not a pre-labeled sentiment or event dataset — that would be a next step.
- With `merge.py` included, every preprocessing step from raw dumps to `gamestop_clean.csv` is reproducible from this repo (`filter.py` → `merge.py` → `check.py`), given the original monthly Reddit dumps as input to `filter.py`.
- `check.py` doesn't hardcode a schema — it checks for known column names and adapts, so it would tolerate minor differences in source files.
