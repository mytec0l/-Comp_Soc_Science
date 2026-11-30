from pathlib import Path
import yfinance as yf

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INTERMEDIATE_DIR = DATA_DIR / "intermediate"
INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)

prices = yf.Ticker("GME").history(
    start="2020-11-01",
    end="2021-05-01",
    interval="1d",
    auto_adjust=True
)

if prices.empty:
    raise ValueError("No price data downloaded")

prices = prices[["Open", "High", "Low", "Close", "Volume"]].copy()
prices.index = prices.index.strftime("%Y-%m-%d")
prices.index.name = "date"

prices = prices.reset_index()
prices.columns = prices.columns.str.lower()

output = INTERMEDIATE_DIR / "gme_prices.csv"
prices.to_csv(output, index=False)

print(f"Saved: {output}")
print(f"Trading days: {len(prices)}")
print(f"Date range: {prices['date'].min()} — {prices['date'].max()}")
print(prices.head().to_string(index=False))
