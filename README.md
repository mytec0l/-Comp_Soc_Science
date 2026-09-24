# GameStop Reddit Dataset — Pipeline

Three scripts turn raw Reddit dumps into a clean, analysis-ready CSV of GameStop-related activity.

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