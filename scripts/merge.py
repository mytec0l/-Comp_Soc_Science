from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INTERMEDIATE_DIR = DATA_DIR / "intermediate"
INPUT_DIR = DATA_DIR / "GameStopSubset"
OUTPUT_FILE = INTERMEDIATE_DIR / "gamestop_dataset.csv"

CHUNK_SIZE = 100_000

files = sorted(
    list(INPUT_DIR.glob("RC_*.csv")) +
    list(INPUT_DIR.glob("RS_*.csv"))
)

if not files:
    raise FileNotFoundError(
        f"No RC_*.csv or RS_*.csv files found in: {INPUT_DIR}"
    )

print(f"Found {len(files)} files.")
INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)

all_columns = []
seen = set()

for file in files:
    header = pd.read_csv(file, nrows=0)

    for col in header.columns:
        if col not in seen:
            seen.add(col)
            all_columns.append(col)

derived_columns = [
    "record_type",
    "source_file",
    "date"
]

output_columns = derived_columns + all_columns

if OUTPUT_FILE.exists():
    OUTPUT_FILE.unlink()

first_write = True
total_rows = 0

for index, file in enumerate(files, start=1):

    record_type = (
        "comment"
        if file.name.startswith("RC_")
        else "submission"
    )

    print(
        f"\n[{index}/{len(files)}] "
        f"Processing: {file.name}"
    )

    file_rows = 0

    for chunk in pd.read_csv(
        file,
        chunksize=CHUNK_SIZE,
        low_memory=False,
        on_bad_lines="skip"
    ):

        chunk["record_type"] = record_type
        chunk["source_file"] = file.name

        if "created_utc" in chunk.columns:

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

        else:
            chunk["date"] = pd.NA

        chunk = chunk.reindex(
            columns=output_columns
        )

        chunk.to_csv(
            OUTPUT_FILE,
            mode="w" if first_write else "a",
            header=first_write,
            index=False,
            encoding="utf-8"
        )

        first_write = False

        file_rows += len(chunk)
        total_rows += len(chunk)

        print(
            f"\rRows written: {total_rows:,} | "
            f"Current file: {file_rows:,}",
            end=""
        )

    print("\nFinished.")

size_gb = (
    OUTPUT_FILE.stat().st_size /
    (1024 ** 3)
)

print("\n========================================")
print("MERGE COMPLETE")
print("========================================")
print(f"Output file: {OUTPUT_FILE}")
print(f"Total rows: {total_rows:,}")
print(f"File size: {size_gb:.2f} GB")
