import csv
from datetime import date
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parent
OLD = run_path(str(ROOT / "03_hourly_swing_backtest.py"))
CAPITAL = OLD["CAPITAL"]
CORE_WEIGHT = 1 - OLD["SWING_WEIGHT"]
FEE = OLD["FEE"]
SLIPPAGE = OLD["SLIPPAGE"]

BUY_DROP = 0.05
SELL_REBOUND = 0.02
BUY_USD = 500.0

WINDOWS = [
    ("2021-22 Bear", "2021-11-08", "2022-11-09"),
    ("2022-25 Bull", "2022-11-09", "2025-10-06"),
    ("2025-26 Bear", "2025-10-06", "2026-12-04"),
]


def read_daily():
    with (ROOT / "btc_daily_ohlc.csv").open(encoding="utf-8", newline="") as source:
        return [
            (row["Date"][:10], float(row["Open"]), float(row["Close"]))
            for row in csv.DictReader(source)
        ]


def simulate_cash_sleeve(
    bars, allow_sell, buy_drop=BUY_DROP, sell_rebound=SELL_REBOUND
):
    first_fill = bars[0][1] * (1 + SLIPPAGE)
    core_btc = CAPITAL * CORE_WEIGHT / (first_fill * (1 + FEE))
    cash = CAPITAL * (1 - CORE_WEIGHT)
    buy_anchor = first_fill
    lots = []
    pending = None
    buys = sells = 0
    values = [CAPITAL]

    for _, open_price, close in bars:
        if pending == "BUY":
            fill = open_price * (1 + SLIPPAGE)
            units = BUY_USD / (fill * (1 + FEE))
            lots.append((fill, units))
            cash -= BUY_USD
            buy_anchor = fill
            buys += 1
        elif pending == "SELL":
            _, units = lots.pop()
            fill = open_price * (1 - SLIPPAGE)
            cash += units * fill * (1 - FEE)
            buy_anchor = fill
            sells += 1

        values.append(cash + (core_btc + sum(units for _, units in lots)) * close)

        pending = None
        if allow_sell and lots and close >= lots[-1][0] * (1 + sell_rebound):
            pending = "SELL"
        elif cash >= BUY_USD and close <= buy_anchor * (1 - buy_drop):
            pending = "BUY"

    return values, buys, sells


def print_result(label, values, buys, sells):
    total_return = values[-1] / CAPITAL - 1
    drawdown = OLD["max_drawdown"](values)
    print(
        f"{label:<23} ${values[-1]:>10,.2f} {total_return:>9.2%}"
        f" {drawdown:>9.2%} {buys:>6} {sells:>6}"
    )


def main():
    daily = read_daily()
    for label, start, end in WINDOWS:
        bars = [bar for bar in daily if start < bar[0] <= end]
        expected_days = (date.fromisoformat(end) - date.fromisoformat(start)).days
        if len({bar[0] for bar in bars}) != expected_days or len(bars) != expected_days:
            raise ValueError(f"Missing or duplicate daily prices for {label}.")

        old_swing, hold, trades = OLD["simulate"](bars, None)
        static = [v * CORE_WEIGHT + CAPITAL * (1 - CORE_WEIGHT) for v in hold]
        buy_only, adds, _ = simulate_cash_sleeve(bars, False)
        buy_sell, buys, sells = simulate_cash_sleeve(bars, True)

        print(f"\n{label}: {bars[0][0]} to {bars[-1][0]} UTC")
        print(f"{'Strategy':<23} {'Final USD':>11} {'Return':>9} "
              f"{'Max DD':>9} {'Buys':>6} {'Sells':>6}")
        print_result("100% BTC hold", hold, 0, 0)
        old_buys = sum(side == "BUY" for _, side, _ in trades)
        old_sells = sum(side == "SELL" for _, side, _ in trades)
        print_result("Original swing", old_swing, old_buys, old_sells)
        print_result("70% BTC / 30% cash", static, 0, 0)
        print_result("Add on drops only", buy_only, adds, 0)
        print_result("Add drops / sell rally", buy_sell, buys, sells)
        print(f"Original swing vs hold: {(old_swing[-1] - hold[-1]) / CAPITAL * 100:+.2f} pp")
        print(f"Adding rebound sales: {(buy_sell[-1] - buy_only[-1]) / CAPITAL * 100:+.2f} pp vs add-only")


if __name__ == "__main__":
    main()