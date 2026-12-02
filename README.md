# Reddit Expectations and GameStop (GME)

Computational Social Science · National University of Kyiv-Mohyla Academy  
Team 11 — Nikita Dyshlyuk, Dmytrii Saliuk

## Project overview

This project investigates Reddit discussion of GameStop between November 2020 and April 2021. It examines changes in online attention, participation across communities and expressed price expectations, and whether morning expectations provide additional information about subsequent GME returns.

The project covers data collection and preparation (Homework 2), exploratory analysis (Homework 3) and the final behavioural research (Homework 4).

## Data

- [Final research data and supporting files (Google Drive)](https://drive.google.com/drive/folders/1EaQChGqJW0jlMo84Ubhk6UYkENpJFRK8?usp=sharing)
- [Original Homework 2 dataset](https://drive.google.com/file/d/12uJ6CQ1TaRlWhLNIU0tF4MryfmxVm7lY/view?usp=sharing)
- Sources: [Pushshift Reddit archives](https://academictorrents.com/details/ba051999301b109eab37d16f027b3f49ade2de13) and [Yahoo Finance — GME](https://finance.yahoo.com/quote/GME/history/).

| Dataset characteristic | Value |
| --- | --- |
| Collection period (UTC) | 1 Nov 2020 – 30 Apr 2021 |
| Reddit records | 1,908,350 |
| Comments | 1,639,969 |
| Submissions | 268,381 |
| Final Reddit CSV | 30 columns, approximately 1.150 GB |
| Complete New York calendar dates | 180 |
| Labelled expectation sample | 9,703 texts across 123 trading sessions |
| Manual annotation sample | 240 texts (120 dev / 120 test) |

**Subreddits:** r/wallstreetbets, r/stocks, r/investing, r/StockMarket, r/options and r/GME.

`reddit_final.csv` contains individual Reddit records with identifiers, author and account information, timestamps, text and text status, thread context, engagement fields, lexical indicators and source information. `daily_final.csv` contains activity and author counts aggregated by New York date, joined with adjusted GME market data. The two incomplete boundary dates are flagged; market values remain missing on non-trading days.

## Repository structure

| Path | Purpose |
| --- | --- |
| [`notebooks/Final_analysis.ipynb`](notebooks/Final_analysis.ipynb) | Final research: validation, statistics, figures and robustness checks |
| [`notebooks/Data_analysis.ipynb`](notebooks/Data_analysis.ipynb) | Earlier exploratory analysis |
| [`scripts/reddit_pipeline/`](scripts/reddit_pipeline/) | Topic filtering, merging and cleaning |
| [`scripts/market_data/`](scripts/market_data/) | Market data processing and NYSE session calendar |
| [`scripts/final_dataset/`](scripts/final_dataset/) | Construction and validation of the final datasets |
| [`scripts/labelling/`](scripts/labelling/) | Text classification, evaluation and prompts |
| [`annotations/`](annotations/) | Reviewed manual annotations and final model predictions |
| [`intermediate_reports/`](intermediate_reports/) | Reports from earlier project stages |

## Reproduce the final analysis

### 1. Clone the repository and install dependencies

Use Python 3.11 or later. From a terminal:

```bash
git clone https://github.com/mytec0l/-Comp_Soc_Science.git
cd ./-Comp_Soc_Science
python -m pip install jupyter pandas==3.0.1 numpy==2.3.5 matplotlib scipy statsmodels pydantic tzdata
```

### 2. Download the research files

Download the required inputs from the [Google Drive data folder](https://drive.google.com/drive/folders/1EaQChGqJW0jlMo84Ubhk6UYkENpJFRK8?usp=sharing). The `data/` directory is excluded from Git. Place the files in the repository root using the following layout:

```text
data/
├── final/
│   ├── reddit_final.csv
│   └── daily_final.csv
├── intermediate/
│   ├── gme_prices.csv
│   ├── window_sample_cap40.csv
│   ├── window_sample_cap40.manifest.json
│   ├── gemini_window_cap40_vertex38_low_v2.csv.checkpoint.jsonl
│   └── gemini_window_cap40_vertex38_low_v2.csv.checkpoint.jsonl.meta.json
└── labelling_experiments/
    ├── gemini_dev_vertex38_low_v2.csv
    └── gemini_test_vertex38_low_v2.csv
```

The annotation CSVs and the fixed prompt are referenced from the repository itself. Keep the downloaded files unchanged: the notebook checks hashes, record IDs, text and model metadata against the saved artefacts.

### 3. Run the notebook

```bash
jupyter notebook notebooks/Final_analysis.ipynb
```

Select **Restart Kernel and Run All Cells**. The notebook uses saved model predictions, so reproducing its figures and statistics does not require a Gemini API key or new inference. The results and figures are displayed in the notebook.

## Data preparation pipeline

The following steps are for rebuilding the datasets, not for running the final analysis from the supplied research files.

The original monthly comment (`RC_*.csv`) and submission (`RS_*.csv`) files, already restricted to the selected subreddits, belong in `data/RedditFiltered/`. They can be obtained from the archive using the [Reddit dump extractor](https://github.com/SanGreel/reddit-dump-extractor).

```bash
python -m pip install yfinance
python scripts/reddit_pipeline/filter.py
python scripts/reddit_pipeline/merge.py
python scripts/reddit_pipeline/check.py
python scripts/market_data/download_prices.py
python scripts/final_dataset/build_final.py
```

The pipeline selects GME-related text, combines monthly files, removes duplicate IDs and empty fields, and prepares the record-level and daily datasets. The final builder uses the cleaned corpus and market CSV, adds New York time and trading-session information, and uses available parent-post titles. Original monthly submission CSVs may supplement missing parent titles.

For exact reproduction of the reported analysis, use the saved datasets and market prices rather than downloading new prices or rebuilding the corpus. The builder refuses to replace existing final files unless `--overwrite` is supplied. Earlier exploratory processing also includes `combine.py` and `merges_prices.py`.

## Research methodology

The expectation analysis uses a deterministic sample of up to 40 texts per trading day and time window (00:00–09:29 and 16:00–23:59, New York time). Saved Gemini 3.8 Flash classifications (LOW thinking level, prompt v2) distinguish bullish, bearish, mixed/uncertain, no expectation and unratable texts. The primary measure is the daily bullish share; this measures expressed price expectations rather than general sentiment.

The final analysis combines community transitions, author concentration (Gini and Lorenz curves), vocabulary comparisons, event and weekly activity patterns, Spearman correlations, moving-block bootstrap intervals, and regression with HAC uncertainty. Forecasts are evaluated chronologically, using data through February for training and March–April for testing.

## Main findings

- March recovered 76.3% of January's peak closing price, but only 24.8% of its peak daily Reddit activity.
- r/GME's share increased from 0.84% in January to 44.57% in March; most observed prior-WSB entrants also continued participating in WSB during the follow-up period.
- Morning bullishness was associated with the previous trading session's return (Spearman ρ = 0.263). Reliable additional forecast value was not established.
- The most active 1% of identified authors accounted for approximately 17–20% of monthly records.

## Limitations

The corpus is keyword-selected and does not represent all investors or complete Reddit threads. Accounts are not necessarily individual people. Manual labels were reviewed after model predictions were seen; the 83.3% test agreement is therefore post-hoc, not independent held-out accuracy (macro-F1: 0.484). Rare categories remain poorly measured. The analyses are exploratory and observational; associations do not establish causality or a reliable trading strategy.
