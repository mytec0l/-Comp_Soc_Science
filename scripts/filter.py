from pathlib import Path
import pandas as pd
import re

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INPUT_DIR = DATA_DIR / "RedditFiltered"
OUTPUT_DIR = DATA_DIR / "GameStopSubset"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Match GME, $GME, GameStop, Game Stop
PATTERN = re.compile(r"\bGME\b|Game\s*Stop", re.IGNORECASE)

summary = []

for file in sorted(INPUT_DIR.glob("*.csv")):
    print(f"\nProcessing: {file.name}")

    output_file = OUTPUT_DIR / file.name

    total_rows = 0
    matched_rows = 0
    first_chunk = True

    # Read files in chunks to avoid excessive RAM usage
    for chunk in pd.read_csv(
        file,
        chunksize=200_000,
        low_memory=False,
        on_bad_lines="skip"
    ):
        total_rows += len(chunk)

        # Comments
        if file.name.startswith("RC_"):
            if "body" not in chunk.columns:
                print(f"Column 'body' not found in {file.name}")
                continue

            text = chunk["body"].fillna("").astype(str)

        # Submissions
        elif file.name.startswith("RS_"):
            title = (
                chunk["title"].fillna("").astype(str)
                if "title" in chunk.columns
                else ""
            )

            selftext = (
                chunk["selftext"].fillna("").astype(str)
                if "selftext" in chunk.columns
                else ""
            )

            text = title + " " + selftext

        else:
            continue

        mask = text.str.contains(PATTERN, na=False)
        filtered = chunk[mask]

        if not filtered.empty:
            filtered.to_csv(
                output_file,
                mode="w" if first_chunk else "a",
                header=first_chunk,
                index=False,
                encoding="utf-8"
            )

            first_chunk = False
            matched_rows += len(filtered)

        print(
            f"\rProcessed: {total_rows:,} | "
            f"GameStop-related: {matched_rows:,}",
            end=""
        )

    print()

    size_mb = (
        output_file.stat().st_size / 1024 / 1024
        if output_file.exists()
        else 0
    )

    summary.append({
        "file": file.name,
        "total_rows": total_rows,
        "gamestop_rows": matched_rows,
        "output_mb": round(size_mb, 2)
    })

    print(
        f"Finished: {matched_rows:,} matched rows | "
        f"{size_mb:.2f} MB"
    )


summary_df = pd.DataFrame(summary)

summary_file = OUTPUT_DIR / "summary.csv"
summary_df.to_csv(summary_file, index=False)

print("\n==============================")
print("PROCESSING COMPLETE")
print("==============================")

print(summary_df)

print(
    f"\nTotal GameStop-related rows: "
    f"{summary_df['gamestop_rows'].sum():,}"
)

print(
    f"Total output size: "
    f"{summary_df['output_mb'].sum() / 1024:.2f} GB"
)
