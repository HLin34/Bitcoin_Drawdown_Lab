from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

import pandas as pd

CAPITAL = 10_000
FEE = 0.002
SLIPPAGE = 0.0005

STRESS_DROP = 0.90
STRESS_BUDGET = 0.25
CAP = STRESS_BUDGET / STRESS_DROP
TARGET = {True: 0.85 * CAP, False: 0.35 * CAP}

LOOKBACK = 200
TRAIN = 730
FORWARD = 182
GRID = list(product((0.02, 0.05, 0.08), (0.02, 0.06, 0.12), repeat=2))


@dataclass
class Portfolio:
    cash: float = CAPITAL
    btc: float = 0.0
    anchor: float | None = None
    regime: bool | None = None
    trades: int = 0
    max_close_weight: float = 0.0

    def value(self, price):
        return self.cash + self.btc * price

    def rebalance(self, price, target):
        gap = target * self.value(price) - self.btc * price
        if abs(gap) < 1e-8:
            return

        if gap > 0:
            cash_per_btc = price * (1 + SLIPPAGE) * (1 + FEE)
        else:
            cash_per_btc = price * (1 - SLIPPAGE) * (1 - FEE)

        change = gap / (price + target * (cash_per_btc - price))
        self.cash -= change * cash_per_btc
        self.btc += change
        self.anchor = price
        self.trades += 1


def simulate(rows, params, account):
    equity = []
    for _, opening, closing, prev_close, bull in rows:
        target = TARGET[bull]
        prev_weight = account.btc * prev_close / account.value(prev_close)
        swing = False

        if params is not None and account.anchor is not None:
            up, down = params[:2] if bull else params[2:]
            swing = (
                prev_close >= account.anchor * (1 + up)
                or prev_close <= account.anchor * (1 - down)
            )

        if bull != account.regime or prev_weight > CAP or swing:
            account.rebalance(opening, target)
        account.regime = bull

        value = account.value(closing)
        weight = account.btc * closing / value
        account.max_close_weight = max(account.max_close_weight, weight)
        equity.append(value)

    return equity


def read_signals():
    path = Path(__file__).with_name("btc_daily_ohlc.csv")
    data = pd.read_csv(path, parse_dates=["Date"]).sort_values("Date")
    expected = pd.date_range(data["Date"].iloc[0], data["Date"].iloc[-1], freq="D")
    if not pd.DatetimeIndex(data["Date"]).equals(expected):
        raise ValueError("BTC daily CSV has a missing or duplicate date.")

    data["PrevClose"] = data["Close"].shift(1)
    data["PrevSMA"] = data["Close"].rolling(LOOKBACK).mean().shift(1)
    data["Bull"] = data["PrevClose"] >= data["PrevSMA"]
    rows = data.dropna(subset=["PrevSMA"])
    fields = ["Date", "Open", "Close", "PrevClose", "Bull"]
    return list(rows[fields].itertuples(index=False, name=None))


def max_drawdown(values):
    peak = CAPITAL
    worst = 0.0
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return worst


def fixed_hold(rows, weight):
    first_open = rows[0][1]
    cash = CAPITAL * (1 - weight)
    btc = CAPITAL * weight / (first_open * (1 + FEE) * (1 + SLIPPAGE))
    return [cash + btc * row[2] for row in rows]


def slow_stress(rows, account, params):
    stressed = replace(account)
    history = [row[2] for row in rows[-LOOKBACK:]]
    start_price = history[-1]
    start_value = stressed.value(start_price)
    path = []

    for day in range(1, 366):
        prior = history[-1]
        bull = prior >= sum(history[-LOOKBACK:]) / LOOKBACK
        closing = start_price * (1 - STRESS_DROP) ** (min(day, 180) / 180)
        path.append((None, prior, closing, prior, bull))
        history.append(closing)

    values = simulate(path, params, stressed)
    return min(values) / start_value - 1, values[-1] / start_value - 1


def main():
    rows = read_signals()
    if len(rows) <= TRAIN:
        raise ValueError("More data is needed after the SMA warm-up.")

    forward_rows = rows[TRAIN:]
    swing = Portfolio()
    trend = Portfolio()
    equity = []

    for start in range(TRAIN, len(rows), FORWARD):
        train = rows[start - TRAIN:start]
        test = rows[start:start + FORWARD]
        best = max(GRID, key=lambda p: simulate(train, p, Portfolio())[-1])
        equity.extend(simulate(test, best, swing))
        thresholds = "/".join(f"{p:.0%}" for p in best)
        print(f"{test[0][0]:%Y-%m-%d} to {test[-1][0]:%Y-%m-%d}: {thresholds}")

    trend_equity = simulate(forward_rows, None, trend)
    print("\nRule                      Return     Max DD")
    for label, values in [
        ("Walk-forward swing", equity),
        ("Same trend, no swing", trend_equity),
        ("Fixed 70% BTC / 30% cash", fixed_hold(forward_rows, 0.70)),
        ("Hold at initial cap", fixed_hold(forward_rows, CAP)),
        ("100% BTC hold", fixed_hold(forward_rows, 1.0)),
        ("100% cash", [CAPITAL]),
    ]:
        print(f"{label:<25} {values[-1] / CAPITAL - 1:>8.2%} "
              f"{max_drawdown(values):>9.2%}")

    print(f"Swing trades: {swing.trades} | Trend trades: {trend.trades}")
    print(f"Swing max BTC close weight: {swing.max_close_weight:.2%}")
    print(f"Trend max BTC close weight: {trend.max_close_weight:.2%}")
    gap_loss = -STRESS_DROP * swing.max_close_weight
    print(f"{-STRESS_DROP:.0%} gap at swing max weight: {gap_loss:.2%}")

    slow_low, slow_end = slow_stress(rows, swing, best)

    print(f"Slow decline / no recovery: low {slow_low:.2%}, end {slow_end:.2%}")
    print(f"Trend gap loss: {-STRESS_DROP * trend.max_close_weight:.2%}")
    trend_low, trend_end = slow_stress(rows, trend, None)
    print(f"Trend slow decline / no recovery: low {trend_low:.2%}, end {trend_end:.2%}")

if __name__ == "__main__":
    main()
