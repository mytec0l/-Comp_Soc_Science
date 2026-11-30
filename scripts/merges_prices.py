from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INTERMEDIATE_DIR = DATA_DIR / "intermediate"
REDDIT_FILE = INTERMEDIATE_DIR / "gamestop_clean.csv"

parts = []
invalid_dates = 0

reader = pd.read_csv(
    REDDIT_FILE,
    usecols=["created_utc", "record_type"],
    chunksize=200_000
)

for number, chunk in enumerate(reader, start=1):
    timestamps = pd.to_numeric(chunk["created_utc"], errors="coerce")
    created = pd.to_datetime(
        timestamps, unit="s", utc=True, errors="coerce"
    )

    invalid_dates += int(created.isna().sum())

    chunk["date"] = (
        created.dt.tz_convert("America/New_York")
        .dt.tz_localize(None)
        .dt.normalize()
    )

    counts = (
        chunk.groupby(["date", "record_type"])
        .size()
        .unstack(fill_value=0)
    )

    parts.append(counts)
    print(f"Processed chunk: {number}")

daily = pd.concat(parts).groupby(level=0).sum()

daily = daily.reindex(
    columns=["comment", "submission"],
    fill_value=0
).fillna(0)

calendar = pd.date_range(daily.index.min(), daily.index.max())
daily = daily.reindex(calendar, fill_value=0).astype("int64")
daily.index.name = "date"

daily = daily.rename(columns={
    "comment": "comments",
    "submission": "submissions"
})

daily["total_records"] = daily["comments"] + daily["submissions"]
daily = daily.reset_index()

prices = pd.read_csv(
    INTERMEDIATE_DIR / "gme_prices.csv",
    parse_dates=["date"]
).sort_values("date")

prices["return_pct"] = (
    prices["close"].pct_change(fill_method=None) * 100
)
prices["abs_return_pct"] = prices["return_pct"].abs()

merged = daily.merge(
    prices,
    on="date",
    how="left",
    validate="one_to_one"
)

merged["is_trading_day"] = merged["close"].notna()

output = INTERMEDIATE_DIR / "daily_reddit_gme.csv"
merged.to_csv(output, index=False)

print(f"\nSaved: {output}")
print(f"Calendar days: {len(merged)}")
print(f"Reddit records: {merged['total_records'].sum():,}")
print(f"Matched trading days: {merged['is_trading_day'].sum()}")
print(f"Invalid timestamps: {invalid_dates}")
print(merged.head().to_string(index=False))
