# GameStop Reddit Dataset — Pipeline

The scripts turn raw Reddit dumps into cleaned GameStop-related activity datasets and join daily activity with GME prices.

## Setup and paths

Install Python, pandas and yfinance (`python -m pip install pandas yfinance`), then place the original
`RC_*.csv` and `RS_*.csv` files in `data/RedditFiltered/` inside this repository.
CSV data is excluded from Git and must be supplied separately.

Run the pipeline from the repository root:

```sh
python scripts/filter.py
python scripts/merge.py
python scripts/check.py
python scripts/download_prices.py
python scripts/merges_prices.py
```

Optionally, run `python scripts/combine.py` after filtering to produce daily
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
  final/                 # Reserved for the future final dataset
```

All five CSV files in `intermediate/` are intermediate datasets. The current
scripts do not produce the future final dataset. Output directories are created
as needed; `data/` is excluded from Git.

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
