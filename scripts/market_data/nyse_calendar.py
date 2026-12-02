"""Frozen NYSE cash-equity calendar for this study's NY dates only.
Regular session: 09:30 inclusive to close exclusive, America/New_York.
This describes scheduled sessions, not intraday trading halts.
"""

import pandas as pd

FIRST_DATE = "2020-10-31"
LAST_DATE = "2021-04-30"
HOLIDAYS = frozenset({"2020-11-26", "2020-12-25", "2021-01-01",
                      "2021-01-18", "2021-02-15", "2021-04-02"})
EARLY_CLOSES = frozenset({"2020-11-27", "2020-12-24"})


def session_flags(timestamps):
    """Return flags indexed like a Series of UTC-aware timestamps."""
    ny = pd.to_datetime(timestamps, utc=True, errors="raise").dt.tz_convert("America/New_York")
    dates = ny.dt.strftime("%Y-%m-%d")
    if not dates.between(FIRST_DATE, LAST_DATE).all():
        raise ValueError("NYSE calendar covers NY dates 2020-10-31 through 2021-04-30 only")
    trading = (ny.dt.day_of_week < 5) & ~dates.isin(HOLIDAYS)
    early = trading & dates.isin(EARLY_CLOSES)
    minute = ny.dt.hour * 60 + ny.dt.minute
    close = pd.Series(16 * 60, index=ny.index).mask(early, 13 * 60)
    return pd.DataFrame({
        "is_trading_day": trading,
        "is_early_close": early,
        "is_nyse_open": (trading & minute.ge(9 * 60 + 30) & minute.lt(close)).astype("boolean"),
    }, index=ny.index)
