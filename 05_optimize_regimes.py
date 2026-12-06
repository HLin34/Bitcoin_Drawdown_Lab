from itertools import product
from pathlib import Path
from runpy import run_path

study = run_path(str(Path(__file__).with_name("04_compare_regimes.py")))
old = study["OLD"]
CAPITAL = old["CAPITAL"]
CORE_WEIGHT = study["CORE_WEIGHT"]
FEE = old["FEE"]
SLIPPAGE = old["SLIPPAGE"]

LEVELS = (0.01, 0.02, 0.03, 0.05, 0.08, 0.12)
REENTRIES = (None, 0.02, 0.04, 0.06, 0.10)


def bull(bars, params):
    values, _, trades = old["simulate"](bars, None, *params)
    return values, len(trades)


def bear(bars, params):
    values, buys, sells = study["simulate_cash_sleeve"](bars, True, *params)
    return values, buys + sells


def monthly_70_30(bars):
    cash = CAPITAL * (1 - CORE_WEIGHT)
    first_open = bars[0][1]
    btc = (CAPITAL - cash) / (first_open * (1 + SLIPPAGE) * (1 + FEE))
    previous_month = bars[0][0][:7]
    values = [CAPITAL]
    trades = 0

    for day, open_price, close in bars:
        month = day[:7]
        if month != previous_month:
            btc_value = btc * open_price
            gap = CORE_WEIGHT * (btc_value + cash) - btc_value
            if gap > 0:
                cash_per_btc = open_price * (1 + SLIPPAGE) * (1 + FEE)
            else:
                cash_per_btc = open_price * (1 - SLIPPAGE) * (1 - FEE)

            # Size the trade to hit the target weight after transaction costs.
            change = gap / (open_price + CORE_WEIGHT * (cash_per_btc - open_price))
            cash -= change * cash_per_btc
            btc += change
            trades += int(change != 0)
            previous_month = month

        values.append(cash + btc * close)

    return values, trades


def score(result):
    values, trades = result
    return values[-1], -trades


def print_metrics(label, result, hold_final):
    values, trades = result
    net_return = values[-1] / CAPITAL - 1
    drawdown = old["max_drawdown"](values)
    excess_pp = (values[-1] - hold_final) / CAPITAL * 100
    print(f"{label:<23} {net_return:>9.2%} {drawdown:>9.2%} "
          f"{excess_pp:>+10.2f} {trades:>6}")


def compare(label, train, test, grid, names, original, run_strategy):
    best = max(grid, key=lambda params: score(run_strategy(train, params)))
    print(f"\n{label}")
    print(f"Train: {train[0][0]} to {train[-1][0]}")
    print(f"Test:  {test[0][0]} to {test[-1][0]}")
    for name, parameter in zip(names, best):
        print(f"  {name}: {parameter:.0%}" if parameter is not None else f"  {name}: off")
    best_training_values, _ = run_strategy(train, best)
    print(f"Training return: {best_training_values[-1] / CAPITAL - 1:.2%}")

    _, hold, _ = old["simulate"](test, None)
    fixed = [value * CORE_WEIGHT + CAPITAL * (1 - CORE_WEIGHT) for value in hold]
    tests = [
        ("100% BTC hold", (hold, 0)),
        ("100% cash", ([CAPITAL], 0)),
        ("70/30 fixed cash", (fixed, 0)),
        ("70/30 monthly rebalance", monthly_70_30(test)),
        ("Original parameters", run_strategy(test, original)),
        ("Train-best parameters", run_strategy(test, best)),
    ]
    print(f"{'Out-of-sample':<23} {'Return':>9} {'Max DD':>9} "
          f"{'vs BTC pp':>10} {'Trades':>6}")
    for name, result in tests:
        print_metrics(name, result, hold[-1])


def window(daily, start, end):
    bars = [bar for bar in daily if start <= bar[0] <= end]
    if not bars or bars[0][0] != start or bars[-1][0] != end:
        raise ValueError(f"Missing daily CSV data for {start} to {end}.")
    return bars


def main():
    daily = study["read_daily"]()
    compare(
        "BULL", window(daily, "2022-11-10", "2024-06-30"),
        window(daily, "2024-07-01", "2025-10-06"),
        product(LEVELS, LEVELS, REENTRIES),
        ("Sell on rise", "Buy back on drop", "Buy back on further rise"),
        (0.02, 0.02, None), bull,
    )
    compare(
        "BEAR", window(daily, "2021-11-09", "2022-11-09"),
        window(daily, "2025-10-07", "2026-12-04"),
        product(LEVELS, LEVELS),
        ("Add on drop", "Sell on rebound"),
        (0.05, 0.02), bear,
    )


if __name__ == "__main__":
    main()