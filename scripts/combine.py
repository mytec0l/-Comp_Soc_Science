from pathlib import Path
from collections import defaultdict
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INTERMEDIATE_DIR = DATA_DIR / "intermediate"
INPUT_DIR = DATA_DIR / "GameStopSubset"
OUTPUT_FILE = INTERMEDIATE_DIR / "reddit_daily.csv"

INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)

daily = defaultdict(lambda: {
    "comments": 0,
    "submissions": 0,
    "score_sum": 0,
    "score_count": 0,
    "authors": set()
})

for file in sorted(INPUT_DIR.glob("*.csv")):
    print(f"\nProcessing: {file.name}")

    is_comment = file.name.startswith("RC_")
    is_submission = file.name.startswith("RS_")

    processed = 0

    for chunk in pd.read_csv(
        file,
        chunksize=200_000,
        low_memory=False,
        on_bad_lines="skip"
    ):
        if "created_utc" not in chunk.columns:
            print(f"Skipping {file.name}: 'created_utc' column not found")
            continue

        # Convert Reddit Unix timestamps to UTC dates
        timestamps = pd.to_numeric(
            chunk["created_utc"],
            errors="coerce"
        )

        chunk["date"] = pd.to_datetime(
            timestamps,
            unit="s",
            utc=True,
            errors="coerce"
        ).dt.strftime("%Y-%m-%d")

        chunk = chunk.dropna(subset=["date"])

        # Convert score to numeric
        if "score" in chunk.columns:
            chunk["score_numeric"] = pd.to_numeric(
                chunk["score"],
                errors="coerce"
            )
        else:
            chunk["score_numeric"] = pd.NA

        for date, group in chunk.groupby("date"):
            record = daily[date]

            if is_comment:
                record["comments"] += len(group)

            elif is_submission:
                record["submissions"] += len(group)

            scores = group["score_numeric"].dropna()

            record["score_sum"] += scores.sum()
            record["score_count"] += len(scores)

            if "author" in group.columns:
                authors = (
                    group["author"]
                    .dropna()
                    .astype(str)
                )

                # Ignore deleted Reddit accounts
                authors = authors[
                    (authors != "[deleted]") &
                    (authors != "AutoModerator")
                ]

                record["authors"].update(authors.unique())

        processed += len(chunk)

        print(
            f"\rProcessed: {processed:,} rows",
            end=""
        )

    print("\nFinished.")


rows = []

for date in sorted(daily):
    record = daily[date]

    comments = record["comments"]
    submissions = record["submissions"]

    average_score = (
        record["score_sum"] / record["score_count"]
        if record["score_count"] > 0
        else 0
    )

    rows.append({
        "date": date,
        "gme_comments": comments,
        "gme_submissions": submissions,
        "gme_activity": comments + submissions,
        "unique_users": len(record["authors"]),
        "average_score": round(average_score, 2),
        "total_score": int(record["score_sum"])
    })


daily_df = pd.DataFrame(rows)

daily_df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8"
)

print("\n==============================")
print("DAILY AGGREGATION COMPLETE")
print("==============================")

print(f"Days: {len(daily_df):,}")
print(f"Total comments: {daily_df['gme_comments'].sum():,}")
print(f"Total submissions: {daily_df['gme_submissions'].sum():,}")
print(f"Total GME activity: {daily_df['gme_activity'].sum():,}")
print(f"Output: {OUTPUT_FILE}")

print("\nFirst rows:")
print(daily_df.head())
