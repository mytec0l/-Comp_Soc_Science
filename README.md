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
| [`notebooks/Data_analysis_pt1.ipynb`](notebooks/Data_analysis_pt1.ipynb) | Initial exploratory analysis and research hypotheses |
| [`notebooks/Data_analysis_pt2.ipynb`](notebooks/Data_analysis_pt2.ipynb) | Extended exploratory analysis, including market comparisons |
| [`scripts/reddit_pipeline/`](scripts/reddit_pipeline/) | Topic filtering, merging and cleaning |
| [`scripts/market_data/`](scripts/market_data/) | Market data processing and NYSE session calendar |
| [`scripts/final_dataset/`](scripts/final_dataset/) | Construction and validation of the final datasets |
| [`scripts/labelling/`](scripts/labelling/) | Text classification, evaluation and prompts |
| [`annotations/`](annotations/) | Reviewed manual annotations and final model predictions |
| [`intermediate_reports/`](intermediate_reports/) | Reports from earlier project stages |
| [`Final_report.pdf`](Final_report.pdf) | Homework 4 research report: findings, figures, validation and limitations |

## Instructions to set up the project

### Installation

Use **Python 3.11 or later** and Git. Run the following commands in a terminal to download the complete repository, preserving its folder structure:

```bash
git clone https://github.com/mytec0l/-Comp_Soc_Science.git
cd ./-Comp_Soc_Science
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

Then install the dependencies for the final analysis, both EDA notebooks and the data preparation scripts:

```bash
python -m pip install jupyter pandas==3.0.1 numpy==2.3.5 matplotlib scipy statsmodels pydantic tzdata seaborn scikit-learn yfinance
```

The final analysis uses saved classifications and does not require a Gemini API key. Running new classifications through `scripts/labelling/classify_gemini.py` additionally requires `google-genai` and authentication; this is separate from reproducing the submitted results.

Keep the terminal in the repository root when following the commands below. The final notebook and current pipeline use paths relative to the project. The initial EDA notebook has a legacy local path; see the notebook instructions below before running it.

### Download the files for the final analysis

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

### How to open and use notebooks on your device

1. Complete the installation and place the downloaded files in the folders shown above.
2. Open a terminal in the repository root and activate the same `.venv` environment.
3. Start the final notebook:

```bash
jupyter notebook notebooks/Final_analysis.ipynb
```

4. In the browser window opened by Jupyter, select the Python kernel for this environment, then restart the kernel and run all cells from top to bottom.
5. Read the tables, figures and explanations directly in the notebook. Save the notebook to retain newly generated outputs.

You can also open the project folder in VS Code with its Python and Jupyter extensions, open the `.ipynb` file, and select the project's `.venv` as the notebook kernel.

`Final_analysis.ipynb` runs independently of the earlier notebooks once its inputs are in place. It uses saved model predictions, so reproducing its figures and statistics does not require new inference. Opening the notebook on GitHub lets you inspect its saved outputs without installing Python or downloading the data.

To follow the research chronologically, use this order:

| Step | Material | Required inputs / setup |
| --- | --- | --- |
| 1 | `notebooks/Data_analysis_pt1.ipynb` | `data/intermediate/gamestop_clean.csv`; update the legacy `BASE` path as described below |
| 2 | `notebooks/Data_analysis_pt2.ipynb` | `data/intermediate/gamestop_clean.csv` and `data/intermediate/daily_reddit_gme.csv` |
| 3 | `notebooks/Final_analysis.ipynb` | Final research files listed above, plus the annotations and prompt included in the repository |
| 4 | `Final_report.pdf` | Read the report summarizing the final analysis |

For the first notebook, replace `BASE` in its setup cell with the **absolute path to your own `data/intermediate` folder**. Both `DATA_PATH` and `CACHE` are derived from `BASE`. For example, on Windows:

```python
BASE = r"C:\path\to\-Comp_Soc_Science\data\intermediate"
```

The two EDA notebooks share `eda_cache_v2.pkl`. If you change the underlying cleaned CSV, remove that generated cache before rerunning them so they read the updated data. Start Jupyter from the repository root or its `notebooks/` directory for the second EDA notebook and the final notebook.

The final research files do not replace the earlier `gamestop_clean.csv` input. To rerun the EDA stages, restore the original Homework 2 cleaned dataset as `data/intermediate/gamestop_clean.csv`, or rebuild it using the pipeline below. Generate `daily_reddit_gme.csv` with `merges_prices.py` after the cleaned corpus and market prices are available.

### Rebuild the datasets from the beginning

Use this workflow to repeat data collection and preparation. For reproducing the final figures and statistics, use the supplied research files and the final notebook above.

1. Download the raw **comments and submissions for November 2020 through April 2021** from the [Pushshift Reddit archives](https://academictorrents.com/details/ba051999301b109eab37d16f027b3f49ade2de13): six monthly comment archives (`RC_*.zst`) and six monthly submission archives (`RS_*.zst`).
2. Use the external [Reddit dump extractor](https://github.com/SanGreel/reddit-dump-extractor), following its own installation instructions, to select `wallstreetbets`, `stocks`, `investing`, `StockMarket`, `options` and `GME`, and export CSV files. Set its input and output paths for your computer. This extraction tool is separate from this repository.
3. Place the extracted, uncompressed monthly CSVs in `data/RedditFiltered/`, retaining their `RC_` and `RS_` prefixes. Include the comment `body` and submission `title`/`selftext` fields, alongside identifiers, timestamps, authors and available metadata. The repository's topic filter expects CSV input, not compressed raw archives.
4. Run the following scripts **sequentially from the repository root**, waiting for each one to finish:

```bash
python scripts/reddit_pipeline/filter.py
python scripts/reddit_pipeline/merge.py
python scripts/reddit_pipeline/check.py
python scripts/market_data/download_prices.py
python scripts/market_data/merges_prices.py
python scripts/final_dataset/build_final.py
```

| Order | Script | Result |
| --- | --- | --- |
| 1 | `scripts/reddit_pipeline/filter.py` | Selects GME/GameStop-related text into `data/GameStopSubset/` |
| 2 | `scripts/reddit_pipeline/merge.py` | Combines monthly files into `data/intermediate/gamestop_dataset.csv` |
| 3 | `scripts/reddit_pipeline/check.py` | Cleans the merged data and writes `data/intermediate/gamestop_clean.csv` |
| 4 | `scripts/market_data/download_prices.py` | Downloads GME prices into `data/intermediate/gme_prices.csv`; requires internet access |
| 5 | `scripts/market_data/merges_prices.py` | Creates `data/intermediate/daily_reddit_gme.csv` for the extended EDA notebook |
| 6 | `scripts/final_dataset/build_final.py` | Builds `data/final/reddit_final.csv` and `data/final/daily_final.csv` |

The optional `scripts/reddit_pipeline/combine.py` can run after filtering to produce `data/intermediate/reddit_daily.csv`, an earlier UTC daily summary. It is not an input to the final notebook.

The final builder uses the cleaned corpus and market CSV, adds New York time and trading-session information, and uses available parent-post titles. Original monthly submission CSVs may supplement missing parent titles. These steps rebuild the corpus and market tables; the final notebook also needs the saved sampling and classification files listed in the download section.

For exact reproduction of the reported analysis, use the saved datasets and market prices rather than downloading new prices or rebuilding the corpus. If using the supplied `gme_prices.csv`, skip the download command. The final builder refuses to replace existing final files unless `--overwrite` is supplied; earlier pipeline scripts can overwrite their generated CSVs.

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
