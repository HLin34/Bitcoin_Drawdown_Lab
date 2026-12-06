import csv
from datetime import date
from math import isfinite
from pathlib import Path

AS_OF = date(2026, 12, 4)
DISPLAY_DEPTH = 0.30


def read_prices(source):
    prices = []
    for row in csv.DictReader(source):
        if not row["PriceUSD"]:
            continue
        day = date.fromisoformat(row["time"][:10])
        close = float(row["PriceUSD"])
        if day <= AS_OF and isfinite(close) and close > 0:
            prices.append((day, close))

    prices.sort()
    if not prices:
        raise ValueError("No usable BTC prices found.")

    dates = {day for day, _ in prices}
    expected_days = (prices[-1][0] - prices[0][0]).days + 1
    if len(dates) != len(prices) or len(dates) != expected_days:
        raise ValueError("BTC price history has duplicate or missing days.")
    return prices


def find_drawdowns(prices):
    episodes = []
    peak = prices[0]
    trough = None

    for day, close in prices[1:]:
        if close >= peak[1]:
            if trough is not None:
                episodes.append((peak, trough, day))
            peak = (day, close)
            trough = None
        elif trough is None or close < trough[1]:
            trough = (day, close)

    if trough is not None:
        episodes.append((peak, trough, None))

    return episodes


def main():
    path = Path(__file__).with_name("btc_api.csv")
    with path.open(encoding="utf-8-sig", newline="") as source:
        prices = read_prices(source)

    print(f"Data: {prices[0][0]} to {prices[-1][0]} UTC")
    print("Peak date   Trough date     Peak USD   Trough USD   Drawdown   Regained")
    for (peak_day, peak), (trough_day, trough), regained in find_drawdowns(prices):
        drawdown = trough / peak - 1
        if drawdown <= -DISPLAY_DEPTH:
            status = regained.isoformat() if regained else "Open"
            print(
                f"{peak_day}  {trough_day}  {peak:>11,.2f}  "
                f"{trough:>11,.2f}  {drawdown:>9.1%}   {status}"
            )


if __name__ == "__main__":
    main()