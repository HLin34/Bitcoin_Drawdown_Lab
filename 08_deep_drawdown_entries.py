"""Compare BTC entry policies after the first deep drawdown in each episode."""
import argparse
from pathlib import Path
from runpy import run_path

import pandas as pd

FEE = 0.002
SLIPPAGE = 0.0005
MONTHS = (6, 12, 24)
WEEKLY_BUYS = 8


def load_closes(folder):
    existing = run_path(str(folder / "01_btc_drawdowns.py"))
    with (folder / "btc_api.csv").open(encoding="utf-8-sig", newline="") as source:
        observations = existing["read_prices"](source)
    return pd.Series(
        [price for _, price in observations],
        index=pd.to_datetime([day for day, _ in observations]),
        name="BTC",
    )


def find_events(prices, drawdown, start):
    peak = float(prices.iloc[0])
    fired = False
    for index, (day, close) in enumerate(prices.items()):
        if close >= peak:
            peak = close
            fired = False
        elif not fired and close <= peak * (1 - drawdown):
            fired = True
            if day >= start:
                yield index, peak


def first_fill(condition, event_index):
    for index in range(event_index, len(condition)):
        if condition.iloc[index]:
            return index + 1
    return len(condition)


def entry_plans(prices, sma, event_index, peak, deep, budget):
    first_day = event_index + 1
    return {
        "Buy immediately": {first_day: budget},
        "Weekly DCA (8)": {
            first_day + 7 * i: budget / WEEKLY_BUYS for i in range(WEEKLY_BUYS)
        },
        "Wait for SMA200": {first_fill(prices >= sma, event_index): budget},
        f"Wait for -{deep:.0%}": {
            first_fill(prices <= peak * (1 - deep), event_index): budget
        },
    }


def evaluate(window, positions, schedule, budget):
    cash = budget
    btc = 0.0
    equity_peak = budget
    drawdown = 0.0
    first_buy = None

    for position, (day, close) in zip(positions, window.items()):
        if position in schedule:
            amount = schedule[position]
            cash -= amount
            btc += amount / (close * (1 + SLIPPAGE) * (1 + FEE))
            if first_buy is None:
                first_buy = day.date().isoformat()

        value = cash + btc * close
        equity_peak = max(equity_peak, value)
        drawdown = min(drawdown, value / equity_peak - 1)

    return {
        "FirstBuy": first_buy,
        "FinalUSD": value,
        "Return": value / budget - 1,
        "MaxDrawdown": drawdown,
        "CashUSD": cash,
        "BTC": btc,
    }


def run(prices, drawdown, deep, start, budget):
    sma = prices.rolling(200).mean()
    results = []
    for event_index, peak in find_events(prices, drawdown, start):
        event_day = prices.index[event_index]
        plans = entry_plans(prices, sma, event_index, peak, deep, budget)
        for months in MONTHS:
            planned_end = event_day + pd.DateOffset(months=months)
            observed_end = min(planned_end, prices.index[-1])
            stop = prices.index.searchsorted(observed_end, side="right")
            window = prices.iloc[event_index:stop]

            for name, schedule in plans.items():
                metrics = evaluate(window, range(event_index, stop), schedule, budget)
                results.append({
                    "Event": event_day.date().isoformat(),
                    "SignalDrawdown": prices.iloc[event_index] / peak - 1,
                    "Months": months,
                    "Complete": planned_end <= prices.index[-1],
                    "ObservedEnd": observed_end.date().isoformat(),
                    "Strategy": name,
                    **metrics,
                })

    if not results:
        raise ValueError("No qualifying drawdown events in the selected data.")
    return pd.DataFrame(results)


def report(results):
    complete = results.loc[results["Complete"]].copy()
    if not complete.empty:
        benchmark = complete.loc[
            complete["Strategy"] == "Buy immediately", ["Event", "Months", "Return"]
        ].rename(columns={"Return": "ImmediateReturn"})
        complete = complete.merge(benchmark, on=["Event", "Months"], validate="many_to_one")
        complete["Excess"] = complete["Return"] - complete["ImmediateReturn"]
        summary = complete.groupby(["Months", "Strategy"]).agg(
            Events=("Event", "size"),
            MedianReturn=("Return", "median"),
            MedianMaxDD=("MaxDrawdown", "median"),
            MedianVsImmediate=("Excess", "median"),
        )
        rates = ("MedianReturn", "MedianMaxDD", "MedianVsImmediate")
        print("\nCompleted horizons")
        print(summary.to_string(formatters={col: "{:+.1%}".format for col in rates}))

    partial = results.loc[~results["Complete"] & (results["Months"] == min(MONTHS))]
    if not partial.empty:
        print("\nIncomplete events (value through the data cutoff)")
        cols = ["Event", "ObservedEnd", "Strategy", "FirstBuy", "FinalUSD", "Return", "CashUSD"]
        print(partial[cols].to_string(index=False, formatters={"Return": "{:+.1%}".format}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drawdown", type=float, default=0.60)
    parser.add_argument("--deep", type=float, default=0.75)
    parser.add_argument("--start", default="2013-01-01")
    parser.add_argument("--budget", type=float, default=3500.0)
    args = parser.parse_args()
    if not 0 < args.drawdown < args.deep < 1 or args.budget <= 0:
        parser.error("Require 0 < drawdown < deep < 1 and a positive budget.")

    folder = Path(__file__).resolve().parent
    prices = load_closes(folder)
    results = run(prices, args.drawdown, args.deep, pd.Timestamp(args.start), args.budget)
    print(f"Coin Metrics close data through {prices.index[-1].date()} UTC")
    print("A fill uses the close of the day after its signal. Cash earns zero.")
    report(results)
    output = folder / "btc_deep_drawdown_entries.csv"
    results.to_csv(output, index=False, encoding="utf-8-sig", float_format="%.6f")
    print(f"\nSaved {output.name}")


if __name__ == "__main__":
    main()
