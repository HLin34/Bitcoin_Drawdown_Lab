from pathlib import Path

import pandas as pd
import yfinance as yf

START = "2020-01-01"
LAST_DAY = "2026-12-04"
END = (pd.Timestamp(LAST_DAY) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
TICKERS = ("BTC-USD", "SPY", "QQQ")
OHLC = ["Open", "High", "Low", "Close"]


def download_daily(ticker):
    data = yf.download(
        ticker,
        start=START,
        end=END,
        interval="1d",
        auto_adjust=True,
        ignore_tz=True,
        multi_level_index=False,
        progress=False,
    )
    if data is None or data.empty:
        raise RuntimeError(f"No daily prices received for {ticker}.")

    daily = data[OHLC].dropna().sort_index()
    if daily.empty or not daily.index.is_unique:
        raise ValueError(f"Missing or duplicate daily prices for {ticker}.")
    if (daily <= 0).any().any() or (daily["High"] < daily["Low"]).any():
        raise ValueError(f"Invalid OHLC prices for {ticker}.")

    if ticker == "BTC-USD":
        expected_days = pd.date_range(START, LAST_DAY, freq="D")
        if not daily.index.equals(expected_days):
            raise ValueError("BTC data does not cover every requested UTC day.")

    return daily


def measure_moves(daily):
    return pd.DataFrame({
        "intraday_range": daily["High"] / daily["Low"] - 1,
        "abs_close_move": daily["Close"].pct_change(fill_method=None).abs(),
    })


def print_summary(label, moves):
    ranges = moves["intraday_range"]
    close_moves = moves["abs_close_move"].dropna()
    print(
        f"{label:<12} {len(ranges):>6,} {ranges.median():>9.2%}"
        f" {(ranges >= 0.02).mean():>9.1%} {(ranges >= 0.03).mean():>9.1%}"
        f" {(close_moves >= 0.02).mean():>10.1%}"
    )


def main():
    daily = {ticker: download_daily(ticker) for ticker in TICKERS}
    btc = daily["BTC-USD"]
    btc.to_csv(Path(__file__).with_name("btc_daily_ohlc.csv"), index_label="Date")

    print(f"Daily OHLC: {START} to {LAST_DAY}")
    print("Asset / year   Days    Median  Range>=2% Range>=3% |Ret|>=2%")
    for ticker, prices in daily.items():
        print_summary(ticker, measure_moves(prices))

    print("\nBTC by calendar year")
    btc_moves = measure_moves(btc)
    for year, moves in btc_moves.groupby(btc_moves.index.year):
        print_summary(str(year), moves)


if __name__ == "__main__":
    main()