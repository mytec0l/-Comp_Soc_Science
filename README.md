# Reddit Expectations and GameStop (GME)

Computational Social Science · National University of Kyiv-Mohyla Academy  
Team 11 — Nikita Dyshlyuk, Dmytrii Saliuk

We study how Reddit attention, community participation and price expectations changed during the GameStop episode, and whether morning expectations help predict subsequent GME returns.

## Data

The corpus contains **1,908,350 posts and comments** from **November 2020 to April 2021**, covering r/wallstreetbets, r/stocks, r/investing, r/StockMarket, r/options and r/GME. The final Reddit CSV has 30 columns and is approximately 1.15 GB. The expectation analysis uses 9,703 labelled texts across 123 trading sessions.

- [Final datasets and supporting files](https://drive.google.com/drive/folders/1EaQChGqJW0jlMo84Ubhk6UYkENpJFRK8?usp=sharing)
- [Original Homework 2 dataset](https://drive.google.com/file/d/12uJ6CQ1TaRlWhLNIU0tF4MryfmxVm7lY/view?usp=sharing)
- Sources: [Pushshift Reddit archives](https://academictorrents.com/details/ba051999301b109eab37d16f027b3f49ade2de13) and [Yahoo Finance](https://finance.yahoo.com/quote/GME/history/).

## Repository structure

| Path | Contents |
| --- | --- |
| [notebooks/](notebooks/) | Initial EDA (`Data_analysis_pt1.ipynb`), extended EDA (`Data_analysis_pt2.ipynb`) and final research (`Final_analysis.ipynb`) |
| [scripts/](scripts/) | Reddit filtering and cleaning, market data, final dataset construction and text labelling |
| [annotations/](annotations/) | Manual annotations and saved model predictions |
| [intermediate_reports/](intermediate_reports/) | Earlier project reports |
| [Final_report.pdf](Final_report.pdf) | Homework 4 report with findings, figures and validation |
| `data/` | Downloaded and generated datasets; excluded from Git |

## Setup and final analysis

### 1. Install

Use **Python 3.11+** and Git. Run in a terminal:

```bash
git clone https://github.com/mytec0l/-Comp_Soc_Science.git
cd ./-Comp_Soc_Science
python -m venv .venv
```

Activate with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell, or `source .venv/bin/activate` on macOS/Linux. Then install:

```bash
python -m pip install jupyter pandas==3.0.1 numpy==2.3.5 matplotlib scipy statsmodels pydantic tzdata seaborn scikit-learn yfinance
```

### 2. Download the inputs

Place files from the final-data link above under the repository root:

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

Keep these files unchanged: the notebook checks their integrity. Annotations and the classification prompt are included in the repository.

### 3. Run

From the repository root, with the environment activated:

```bash
jupyter notebook notebooks/Final_analysis.ipynb
```

Select the environment's Python kernel, restart it and run all cells. Alternatively, open the notebook in VS Code with the Python/Jupyter extensions and select `.venv` as its kernel. Results appear in the notebook; earlier notebooks do not need to run first. **No API key or new model inference is required.**

## Rebuild the data (optional)

1. Download comments and submissions for **November 2020–April 2021** from the archive linked above.
2. Follow the [Reddit dump extractor](https://github.com/SanGreel/reddit-dump-extractor) instructions to select the six subreddits and export CSVs. Place the monthly `RC_*.csv` and `RS_*.csv` files in `data/RedditFiltered/`.
3. Run these commands sequentially from the repository root:

```bash
python scripts/reddit_pipeline/filter.py
python scripts/reddit_pipeline/merge.py
python scripts/reddit_pipeline/check.py
python scripts/market_data/download_prices.py
python scripts/market_data/merges_prices.py
python scripts/final_dataset/build_final.py
```

These steps filter GME text, merge and clean records, obtain prices, create the EDA market table and build the final datasets. For exact reproduction, retain the supplied prices and skip `download_prices.py`. Earlier scripts overwrite generated outputs; the final builder requires `--overwrite` to replace existing final files. The saved sampling and classification files are still required for the final analysis.

## Earlier notebooks

Run `Data_analysis_pt1.ipynb`, then `Data_analysis_pt2.ipynb` to follow the EDA stages. Both require `data/intermediate/gamestop_clean.csv` from Homework 2 or the pipeline; the second also requires `daily_reddit_gme.csv` produced by `merges_prices.py`.

In the first notebook, set `BASE` to your absolute `data/intermediate` path. Start Jupyter from the repository root. If the cleaned CSV changes, remove the generated `eda_cache_v2.pkl` before rerunning.

## Main findings and limitations

- March reached 76.3% of January's peak closing price but only 24.8% of its peak Reddit activity.
- r/GME's share grew from 0.84% in January to 44.57% in March.
- Morning bullishness aligned with previous-session returns (Spearman ρ = 0.263); reliable additional forecast value was not established.
- The most active 1% of identified authors produced approximately 17–20% of monthly records.

Results describe a keyword-selected, observational corpus and do not establish causality. Manual labels were reviewed after model predictions, so the 83.3% test agreement is post-hoc, not independent accuracy. Methods, robustness checks and further limitations are documented in the final notebook and report.
