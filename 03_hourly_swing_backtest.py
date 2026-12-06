import pandas as pd
import yfinance as yf

START = "2026-10-16"
END = "2026-12-05"  # Exclusive, UTC
ENTRY_BELOW = None  # Set to 30_000 to test a conditional entry
CAPITAL = 10_000.0
SWING_WEIGHT = 0.30
STEP = 0.02
FEE = 0.002
SLIPPAGE = 0.0005


def load_hourly():
    start = pd.Timestamp(START, tz="UTC")
    end = pd.Timestamp(END, tz="UTC")
    data = yf.download(
        "BTC-USD", start=start, end=end, interval="1h",
        auto_adjust=False, ignore_tz=False, multi_level_index=False,
        progress=False,
    )
    if data is None or data.empty:
        raise RuntimeError("Yahoo Finance returned no BTC hourly prices.")

    prices = data[["Open", "Close"]].dropna().sort_index().tz_convert("UTC")
    expected = pd.date_range(start, end, freq="h", inclusive="left")
    if not prices.index.equals(expected):
        raise ValueError("BTC hourly prices are incomplete or have duplicate timestamps.")
    if (prices <= 0).any().any():
        raise ValueError("BTC hourly prices must be positive.")

    return list(prices.itertuples(name=None))


def simulate(bars, entry_below, sell_up=STEP, buy_back_down=STEP, buy_back_up=None):
    start_at = 0
    if entry_below is not None:
        start_at = next(
            (i for i in range(1, len(bars)) if bars[i - 1][2] <= entry_below),
            None,
        )
        if start_at is None:
            return [CAPITAL], [CAPITAL], []

    entry_price = bars[start_at][1] * (1 + SLIPPAGE)
    hold_btc = CAPITAL / (entry_price * (1 + FEE))
    core_btc = hold_btc * (1 - SWING_WEIGHT)
    swing_btc = hold_btc * SWING_WEIGHT
    cash = 0.0
    anchor = entry_price
    pending = None
    strategy_values = [CAPITAL]
    hold_values = [CAPITAL]
    trades = []

    for timestamp, open_price, close in bars[start_at:]:
        if pending == "SELL":
            anchor = open_price * (1 - SLIPPAGE)
            cash = swing_btc * anchor * (1 - FEE)
            swing_btc = 0.0
            trades.append((timestamp, "SELL", anchor))
        elif pending == "BUY":
            anchor = open_price * (1 + SLIPPAGE)
            swing_btc = cash / (anchor * (1 + FEE))
            cash = 0.0
            trades.append((timestamp, "BUY", anchor))

        strategy_values.append(cash + (core_btc + swing_btc) * close)
        hold_values.append(hold_btc * close)

        pending = None
        if swing_btc > 0 and close >= anchor * (1 + sell_up):
            pending = "SELL"
        elif swing_btc == 0 and (
            close <= anchor * (1 - buy_back_down)
            or (buy_back_up is not None and close >= anchor * (1 + buy_back_up))
        ):
            pending = "BUY"

    return strategy_values, hold_values, trades


def max_drawdown(values):
    peak = values[0]
    worst = 0.0
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return worst


def main():
    bars = load_hourly()
    strategy, hold, trades = simulate(bars, ENTRY_BELOW)

    print(f"UTC sample: {bars[0][0]} to {bars[-1][0]} | {len(bars):,} hours")
    for label, values in [("Swing strategy", strategy), ("Buy and hold", hold)]:
        total_return = values[-1] / CAPITAL - 1
        print(
            f"{label:<15} ${values[-1]:>10,.2f}  "
            f"return {total_return:>7.2%}  max drawdown {max_drawdown(values):>7.2%}"
        )

    excess_pp = (strategy[-1] - hold[-1]) / CAPITAL * 100
    completed_cycles = sum(side == "BUY" for _, side, _ in trades)
    print(f"Excess return: {excess_pp:+.2f} pp")
    print(f"Completed sell-buy cycles: {completed_cycles}")

    if len(strategy) == 1:
        print("No entry signal with a following bar. Both portfolios stayed in cash.")

    for time, side, price in trades[-6:]:
        print(f"{time}  {side:<4}  ${price:,.2f}")


if __name__ == "__main__":
    main()