import os
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INTERMEDIATE_DIR = DATA_DIR / "intermediate"
input_file = INTERMEDIATE_DIR / 'gamestop_dataset.csv'
output_file = INTERMEDIATE_DIR / 'gamestop_clean.csv'

df = pd.read_csv(input_file, low_memory=False)
rows_initial = len(df)
cols_initial = df.shape[1]

df = df.dropna(axis=1, how='all')
cols_after_empty = df.shape[1]

if 'id' in df.columns:
    df = df.drop_duplicates(subset=['id'])
else:
    df = df.drop_duplicates()
rows_after_dups = len(df)

date_col = next((c for c in ['created_utc', 'date'] if c in df.columns), None)
if date_col == 'created_utc':
    df['datetime'] = pd.to_datetime(pd.to_numeric(df['created_utc'], errors='coerce'), unit='s', utc=True)
    df['date'] = df['datetime'].dt.strftime('%Y-%m-%d')
elif date_col == 'date':
    df['datetime'] = pd.to_datetime(df['date'], errors='coerce')
    df['date'] = df['datetime'].dt.strftime('%Y-%m-%d')

text_parts = []
for col in ['title', 'selftext', 'body']:
    if col in df.columns:
        text_parts.append(df[col].fillna('').astype(str))

if text_parts:
    df['clean_text'] = text_parts[0]
    for part in text_parts[1:]:
        df['clean_text'] = df['clean_text'] + ' ' + part
    df['clean_text'] = df['clean_text'].str.strip()
    df['clean_text'] = df['clean_text'].replace({'[deleted]': '', '[removed]': ''})

df.to_csv(output_file, index=False)

size_mb = os.path.getsize(output_file) / (1024 * 1024)

print(f"final size: {size_mb:.2f} mb")
print(f"total rows: {len(df)}")
print(f"cols before: {cols_initial} -> after: {df.shape[1]}")
print(f"empty cols dropped: {cols_initial - cols_after_empty}")
print(f"duplicates dropped: {rows_initial - rows_after_dups}")

type_col = next((c for c in ['record_type', 'type'] if c in df.columns), None)
if type_col:
    print("record types:")
    print(df[type_col].value_counts())

if 'subreddit' in df.columns:
    print("subreddits:")
    print(df['subreddit'].value_counts())

if 'datetime' in df.columns:
    print("by month:")
    print(df['datetime'].dt.to_period('M').value_counts().sort_index())

print("missing values:")
print(df.isna().sum()[df.isna().sum() > 0])

print("head:")
print(df.head())
