"""Measure weekly BTC correlations with financial markets and macro indicators."""
from gzip import decompress
from io import BytesIO
from pathlib import Path
from subprocess import CalledProcessError, run
from zlib import error as ZlibError
from urllib.parse import urlencode

import numpy as np
import pandas as pd
import yfinance as yf

MARKET = {"GLD": "Gold", "SPY": "SP500", "QQQ": "Nasdaq100"}
FRED = {
    "DGS10": "US10Y_nominal",
    "DFII10": "US10Y_real",
    "DFF": "FedFunds",
    "DTWEXBGS": "USD_broad",
    "VIXCLS": "VIX",
}
PRICE_COLUMNS = ["BTC", "Gold", "SP500", "Nasdaq100", "USD_broad"]
YIELD_COLUMNS = ["US10Y_nominal", "US10Y_real", "FedFunds"]
ROLLING_WEEKS = 52


def load_btc(folder):
    frame = pd.read_csv(
        folder / "btc_daily_ohlc.csv", usecols=["Date", "Close"], parse_dates=["Date"]
    )
    return frame.set_index("Date")["Close"].sort_index().rename("BTC")


def load_market(start, end):
    data = yf.download(
        list(MARKET),
        start=start.date().isoformat(),
        end=(end + pd.Timedelta(days=1)).date().isoformat(),
        auto_adjust=True,
        group_by="column",
        ignore_tz=True,
        progress=False,
    )
    if data is None or data.empty:
        raise RuntimeError("Yahoo Finance returned no ETF data.")
    prices = data["Close"].reindex(columns=list(MARKET)).rename(columns=MARKET)
    missing = prices.columns[prices.isna().all()]
    if len(missing):
        raise RuntimeError(f"Missing Yahoo Finance data for: {', '.join(missing)}")
    return prices


def fred_url(series, start, end):
    query = urlencode({
        "id": ",".join(series),
        "cosd": ",".join([start.date().isoformat()] * len(series)),
        "coed": ",".join([end.date().isoformat()] * len(series)),
    })
    return f"https://fred.stlouisfed.org/graph/fredgraph.csv?{query}"


def parse_fred(source, series):
    frame = pd.read_csv(source, encoding="utf-8-sig")
    date_column = next(
        (column for column in frame.columns
         if column.strip().lower() in {"date", "observation_date"}),
        None,
    )
    if date_column is None or any(code not in frame for code in series):
        raise ValueError("FRED CSV is missing its date or requested series columns.")

    frame = frame.rename(columns={date_column: "Date"})
    frame["Date"] = pd.to_datetime(frame["Date"])
    levels = frame.set_index("Date")[list(series)].sort_index()
    levels = levels.apply(pd.to_numeric, errors="coerce")
    if levels.empty or not levels.index.is_unique or levels.isna().all().any():
        raise ValueError("FRED CSV has no usable data or has duplicate dates.")
    return levels


def download_fred(series, start, end):
    reply = run(
        ["curl.exe", "--fail", "--silent", "--show-error", "--location",
         "--compressed", "--max-time", "45", fred_url(series, start, end)],
        check=True,
        capture_output=True,
    )
    content = reply.stdout
    if content.startswith(b"\x1f\x8b"):
        content = decompress(content)
    return parse_fred(BytesIO(content), series)


def load_macro(folder, start, end):
    override = folder / "fred_btc_macro_input.csv"
    if override.is_file():
        try:
            return parse_fred(override, FRED).rename(columns=FRED)
        except (OSError, ValueError) as error:
            raise RuntimeError(
                f"{override.name} could not be read as a FRED CSV. "
                f"Download a fresh copy from {fred_url(FRED, start, end)}."
            ) from error

    try:
        levels = download_fred(FRED, start, end)
    except (OSError, ValueError, CalledProcessError, EOFError, ZlibError):
        # A failed combined export can still leave the single-series exports usable.
        try:
            levels = pd.concat(
                [download_fred((code,), start, end) for code in FRED], axis=1, sort=True
            ).sort_index()
        except (OSError, ValueError, CalledProcessError, EOFError, ZlibError) as error:
            raise RuntimeError(
                f"FRED download failed. Save {fred_url(FRED, start, end)} "
                f"as {override.name} beside this script and rerun."
            ) from error

    levels.to_csv(override, encoding="utf-8-sig")
    print(f"Saved reusable FRED data as {override.name}")
    return levels.rename(columns=FRED)


def weekly_changes(daily, cutoff):
    # Drop incomplete dates before sampling to use a common date each week.
    common = daily.dropna().sort_index().copy()
    if common.empty:
        raise ValueError("No common dates in the market and FRED data.")
    common["ObservationDate"] = common.index
    weekly = common.resample("W-FRI").last().loc[:cutoff]

    if (weekly[PRICE_COLUMNS].dropna() <= 0).any().any():
        raise ValueError("Price series must be positive before taking logarithms.")

    changes = np.log(weekly[PRICE_COLUMNS]).diff()
    changes[YIELD_COLUMNS] = weekly[YIELD_COLUMNS].diff() * 100
    changes["VIX"] = weekly["VIX"].diff()
    return weekly, changes


def summarize(changes):
    complete = changes.dropna()
    if len(complete) < 2:
        raise ValueError("Not enough aligned weekly changes to estimate correlation.")

    rolling = changes.rolling(ROLLING_WEEKS, min_periods=ROLLING_WEEKS).corr(
        changes["BTC"]
    ).drop(columns="BTC")

    summary = pd.DataFrame({
        "Pearson": complete.corr()["BTC"],
        "Spearman": complete.rank().corr()["BTC"],
        "Weeks": len(complete),
        "Latest52W": rolling.iloc[-1],
        "Min52W": rolling.min(),
        "Max52W": rolling.max(),
    }).drop(index="BTC")
    return summary, rolling


def main():
    folder = Path(__file__).resolve().parent
    btc = load_btc(folder)
    start, end = btc.index[0], btc.index[-1]
    market = load_market(start, end)
    macro = load_macro(folder, start, end)
    daily = pd.concat([btc, market, macro], axis=1).loc[start:end]

    weekly, changes = weekly_changes(daily, end)
    summary, rolling = summarize(changes)
    actual_dates = weekly["ObservationDate"].dropna()
    print(f"Common weekly observations: {actual_dates.iloc[0].date()} "
          f"to {actual_dates.iloc[-1].date()}")
    print("Price/dollar: weekly log returns. Yields: basis points. VIX: points.")
    print(summary.to_string(float_format=lambda value: f"{value:+.3f}"))

    changes.insert(0, "ObservationDate", weekly["ObservationDate"])
    outputs = {
        "btc_macro_correlations.csv": summary,
        "btc_macro_weekly_changes.csv": changes,
        "btc_macro_rolling_52w.csv": rolling,
    }
    for filename, table in outputs.items():
        table.to_csv(folder / filename, encoding="utf-8-sig")
        print(f"Saved {filename}")


if __name__ == "__main__":
    main()
