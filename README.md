# Bitcoin Drawdown Lab

A quantitative research project on Bitcoin drawdowns, swing trading, entry timing, macro exposure, and TWD purchase routes on MAX. It asks whether active rules improve a portfolio using only information available at the time. The historical return studies use USD-denominated data through December 2026.

## Findings

- **Daily range was often wide.** From 2020-01-01 through 2026-12-04, BTC's median daily high/low range was 3.44%. It reached 2% on 78.8% of days and 3% on 58.0%. Absolute close-to-close moves reached 2% on 36.5% of days. SPY and QQQ had median session ranges of 1.01% and 1.43%, respectively. BTC trades through a 24-hour session, while the equity ETFs use regular exchange hours.
- **The initial hourly test was a small positive exception.** From 2026-10-16 through 2026-12-04, the swing strategy added 0.28 percentage points versus BTC buy-and-hold. The strategy completed one sell/buyback cycle. The interval was 1,200 hourly bars.
- **Tuned rules improved their respective untuned baselines.** On the bull test, the tuned rule returned 91.62% versus 73.04% for the initial parameters and 98.55% for BTC buy-and-hold. In the later bear test, the tuned rule returned −47.72% versus −53.05% for the initial parameters and −44.61% for the account that started with 70% BTC and held 30% of initial capital in cash.
- **The extra swing layer underperformed the matched trend strategy.** On the continuous walk-forward evaluation, swing reduced return by 0.98 percentage points, deepened maximum drawdown by 0.97 percentage points, and added 98 trades. This is evidence about the tested signals, bar intervals and execution assumptions. Minute-level, order-book and other strategies require experiments with their own data and costs.

## Continuous walk-forward results

Evaluation period: 2022-07-19 to 2026-12-04 UTC. The strategy uses the previous close vs. the previous 200-day moving average. Thresholds are selected on the prior 730 days and held for the following 182 days. Cash and BTC positions carry across evaluation windows.

| Strategy | Total return | Max drawdown | Trades |
|---|---:|---:|---:|
| Trend exposure plus swing | +32.65% | −10.75% | 142 |
| Same trend exposure, no swing | +33.63% | −9.78% | 44 |
| 70% BTC / 30% cash at inception, then hold | +70.96% | −59.07% | — |
| Hold from an initial 27.8% BTC allocation | +28.16% | −43.31% | — |
| 100% BTC buy-and-hold | +101.38% | −63.64% | — |
| 100% cash | 0.00% | 0.00% | — |

The matched trend strategy had a historical peak closing BTC weight of 29.33%, corresponding to an estimated −26.40% portfolio impact for a hypothetical instantaneous 90% BTC drop. Swing reached 26.60%, implying −23.94% under the same calculation. A modeled 180-day decline of 90% followed by flat prices produced losses of 5.77% and 19.59%, respectively, from their different final portfolios. Historical maximum drawdown and stress-path loss describe different risks.

## Bear-market lows

The four selected completed cycles made successively higher nominal USD daily closing lows: $2.11 in 2011, $175.64 in 2015, $3,185.07 in 2018, and $15,758.29 in 2022. The project defines the main drawdown periods using a running closing high and recovery to that high. Other bear-market definitions can split the same period differently.

![BTC bear-market lows and fitted power-law curves](btc_cycle_lows.svg)

The figure uses a power law fitted to BTC age since the genesis block. As of 2026-12-04 UTC, the four-point curve extrapolated to $80,333. Excluding 2011 gave $68,956. The observed low of the still-open 2025–26 drawdown was already $45,168 in the same close-price series. Fitting only the three earlier lows and evaluating at the known 2022 trough date yielded $22,913 versus the observed $15,758, about 45% too high. The holdout comparison uses the actual trough date retrospectively, so it tests the price fit conditional on that date.

These fits failed as price floors in the observed sample. Drawdown scenarios can be stated directly from the $124,824.45 reference closing peak. A 70% drawdown maps to $37,447, a 75% drawdown to $31,206, an 80% drawdown to $24,965, and a 90% drawdown to $12,482. Each figure is conditional on the chosen drawdown depth.

## Entry after a 60% drawdown

Script 08 triggers on the first 60% closing drawdown from the running high in each episode. Each rule starts with the same hypothetical USD 3,500 and is valued 6, 12 and 24 months after the trigger. Orders use the day-after-signal Coin Metrics closing reference price. Weekly contributions are spaced seven calendar days apart. Signals near the data cutoff remain open until the required next-day or horizon data is available.

| Entry rule | 6-month median return | 12-month median return | 24-month median return | 24-month median max drawdown |
|---|---:|---:|---:|---:|
| Enter on the next close | −13.3% | −14.0% | +68.3% | −73.1% |
| Eight weekly purchases | −19.1% | −11.7% | +52.5% | −71.4% |
| Wait for BTC to close at or above SMA200 | −9.5% | −18.8% | +61.7% | −73.2% |
| Wait for a 75% drawdown from the same peak | 0.0% | −4.0% | +87.4% | −30.7% |

There are **four completed events** at each horizon. The 75% rule beat immediate entry in three of four 24-month comparisons. It never entered the April 2013 event and missed the immediate-entry return of +112.4%. Three of four episodes were still entirely in cash at six months under the 75% rule. The 2026-12-04 trigger remains open in the snapshot. The SMA200 rule is an entry filter followed by holding.

[Event-level results](results/btc_deep_drawdown_entries.csv)

## BTC, equities, gold and macro indicators

Script 09 aligns markets on the last common observation date each week. It uses log returns for BTC, ETFs and the broad USD index, basis-point changes for yields, and point changes for VIX. The first and last common observation dates are 2020-01-03 and 2026-11-27, producing 360 weekly changes. The date labels align across series while the daily observation times may differ.

| Indicator | Full-sample Pearson | Latest 52 weeks | Lowest to highest rolling correlation |
|---|---:|---:|---:|
| Nasdaq 100 (QQQ) | +0.309 | +0.381 | −0.203 to +0.587 |
| S&P 500 (SPY) | +0.303 | +0.351 | −0.182 to +0.533 |
| Gold (GLD) | +0.192 | +0.312 | −0.139 to +0.459 |
| US 10-year nominal yield | +0.022 | +0.134 | −0.172 to +0.285 |
| US 10-year inflation-indexed yield | −0.158 | −0.042 | −0.441 to +0.218 |
| Effective federal funds rate | −0.125 | +0.057 | −0.446 to +0.095 |
| Broad USD index | −0.254 | −0.285 | −0.429 to +0.026 |
| VIX | −0.293 | −0.316 | −0.465 to +0.032 |

VIX and the broad dollar index had the most consistent negative signs:

| Indicator | Negative windows | Below −0.05 | Within ±0.05 | Positive windows | Highest reading |
|---|---:|---:|---:|---:|---:|
| VIX | 304/309 | 299 | 10 | 5 | +0.032 on 2024-07-19 |
| Broad USD index | 300/309 | 263 | 46 | 9 | +0.026 on 2024-11-29 |

The positive readings all fall within ±0.05. The near-zero window counts use ±0.05 as a descriptive cutoff. Adjacent 52-week windows share 51 weeks of data, so these counts describe the history of the relationship. The study measures same-week association, and forecasting would require a separate lagged test with data available at the decision time.

Over the 90 weakest SPY weeks, average simple returns were −2.63% for BTC, −0.36% for GLD, −2.87% for SPY and −3.47% for QQQ. BTC fell in 70.0% of those weeks and GLD in 52.2%.

[Correlation summary](results/btc_macro_correlations.csv) · [52-week rolling correlations](results/btc_macro_rolling_52w.csv)

## MAX BTC purchase routes in TWD

Script 10 compares BTC received from the same initial TWD budget. It reads public MAX order books and walks the displayed asks or bids for each leg. The default taker fee is 0.16% per leg, deducted from the asset received in the model. Market availability and minimum sizes are checked against the public market list.

| Route | Net BTC per NT$10,000 | Effective TWD per BTC | Difference vs direct |
|---|---:|---:|---:|
| TWD → BTC | 0.00621305 | 1,609,515.93 | +0.000% |
| TWD → USDT → BTC | 0.00620357 | 1,611,974.05 | +0.153% |
| TWD → USDC → USDT → BTC | 0.00618747 | 1,616,170.28 | +0.413% |

This snapshot was collected at **2026-12-07 09:00:53 UTC**. The direct route delivered the most BTC after fees. The USDT route was marginally cheaper before fees. The public MAX market list had no BTC/USDC pair at the time, so the displayed USDC route includes a third leg.

The USD benchmark uses the available Coinbase and Kraken BTC/USD midpoints and converts them to TWD at a dated Frankfurter reference rate or a manually entered USD/TWD rate. The pre-fee international reference was NT$1,601,104.48 per BTC in the snapshot. MAX's fee-inclusive stablecoin purchase costs exceeded the USD/TWD reference by 0.452% for USDT and 0.582% for USDC at USD parity. Using each stablecoin's actual USD midpoint, the differences were 0.512% and 0.597%. A converted midpoint is a benchmark; execution costs depend on the exchange, bank, conversion and transfer method.

```powershell
python .\10_max_btc_price_routes.py --budget-twd 10000
python .\10_max_btc_price_routes.py --budget-twd 10000 --usd-twd 33.10
python .\10_max_btc_price_routes.py --budget-twd 10000 --summary
```

Each run appends to `max_btc_price_snapshots.csv`. The summary groups observations by budget and fee. Use repeated observations to evaluate typical pricing. Historical candle closes can compare indicative routes and fees; historical execution comparisons require timestamped bid/ask or book data. The snapshot model excludes transfer fees and exchange-specific rounding, and assumes the quoted legs remain available between fills.

[MAX public API](https://github.com/maicoin/max-exchange-api-go) · [MAX fee schedule](https://support.maicoin.com/zh-TW/support/solutions/articles/32000026028) · [Coinbase ticker](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-ticker) · [Kraken public market data](https://support.kraken.com/articles/360000919986-public-endpoint-examples-you-can-try-them-directly-in-a-web-browser-) · [Frankfurter FX](https://frankfurter.dev/)

### Historical daily route comparison

Script 11 estimates how each MAX purchase route priced over a rolling window of completed UTC days. It uses MAX daily closes for the five local markets, Kraken daily BTC/USD, USDT/USD and USDC/USD closes, and the Central Bank of Taiwan's (CBC) daily interbank USD/TWD reference. The last published FX observation can carry forward for up to seven calendar days. Crypto closes must be available for every leg on a date for that date to enter the sample.

The comparison starts with TWD and applies a modeled 0.16% fee per MAX leg. Direct BTC/TWD uses one trade, TWD → USDT → BTC uses two, and TWD → USDC → USDT → BTC uses three.

The recorded run matched **90 of 90 days between 2026-09-08 and 2026-12-06 UTC**. Direct BTC/TWD was cheapest on **87 days (96.7%)**, the USDT route on three, and the USDC route on zero.

| Fee-inclusive MAX cost versus benchmark | Median difference | Days below | Days above |
|---|---:|---:|---:|
| BTC via USDT vs direct BTC/TWD | +0.155% | 3/90 | 87/90 |
| BTC via USDC and USDT vs direct BTC/TWD | +0.325% | 0/90 | 90/90 |
| Direct BTC/TWD vs Kraken BTC/USD × CBC USD/TWD | +0.605% | 1/90 | 89/90 |
| USDT/TWD vs CBC USD/TWD at USD parity | +0.491% | 3/90 | 87/90 |
| USDC/TWD vs CBC USD/TWD at USD parity | +0.590% | 2/90 | 88/90 |
| USDT/TWD vs CBC USD/TWD × Kraken USDT/USD | +0.610% | 1/90 | 89/90 |
| USDC/TWD vs CBC USD/TWD × Kraken USDC/USD | +0.610% | 1/90 | 89/90 |

The international and FX benchmarks exclude execution fees and bank spreads. Daily closes align by date and may come from different observation times. The historical model excludes bid/ask spreads, depth, slippage and transfer fees. Script 10 uses current order-book depth when estimating costs for a specific budget.

```powershell
python .\11_max_btc_historical_routes.py --days 90 --taker-pct 0.16
```

The command downloads public data and writes `max_btc_historical_routes.csv` next to the script. Rerunning it moves the window to the most recent completed UTC day.

[MAX public API](https://github.com/maicoin/max-exchange-api-go) · [Kraken public OHLC](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/) · [CBC USD/TWD data](https://data.gov.tw/dataset/7232)

## Run the scripts

Use Python 3.12. The project was run with NumPy 2.5.5, pandas 3.1.2, yfinance 1.8.0 and requests 2.34.2.

```powershell
conda create -n bitcoin-backtest python=3.12
conda activate bitcoin-backtest
python -m pip install -r requirements.txt
```

Run from the repository root. Download Coin Metrics daily PriceUSD as CSV and save it as `btc_api.csv` in this folder. A fixed range matches the reported results. [Coin Metrics Community API CSV](https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=PriceUSD&frequency=1d&end_time=2026-12-04&page_size=10000&paging_from=start&format=csv)

| Script | Purpose | Input or output |
|---|---|---|
| [01_btc_drawdowns.py](01_btc_drawdowns.py) | Find peaks, troughs and recovery dates | Reads `btc_api.csv` |
| [02_daily_range.py](02_daily_range.py) | Compare BTC, SPY and QQQ daily ranges | Downloads daily OHLC and writes `btc_daily_ohlc.csv` |
| [03_hourly_swing_backtest.py](03_hourly_swing_backtest.py) | Compare a 2% hourly swing rule with buy-and-hold | Downloads BTC hourly bars |
| [04_compare_regimes.py](04_compare_regimes.py) | Compare strategies in retrospective bull and bear windows | Reads daily BTC OHLC |
| [05_optimize_regimes.py](05_optimize_regimes.py) | Tune parameters in earlier data and verify them in later windows | Reads earlier strategy code and daily BTC OHLC |
| [06_walk_forward.py](06_walk_forward.py) | Test trend exposure, swing and stress paths | Reads daily BTC OHLC |
| [07_bear_market_lows.py](07_bear_market_lows.py) | Fit and challenge a historical trough curve | Uses script 01 and produces the SVG chart |
| [08_deep_drawdown_entries.py](08_deep_drawdown_entries.py) | Compare immediate, scheduled and conditional entries | Uses script 01 and writes an event-level CSV |
| [09_btc_macro_correlations.py](09_btc_macro_correlations.py) | Calculate weekly and rolling correlations | Reads daily BTC OHLC and downloads ETF and FRED observations |
| [10_max_btc_price_routes.py](10_max_btc_price_routes.py) | Compare fee-adjusted MAX purchase routes from TWD | Reads public order books and appends a local snapshot CSV |
| [11_max_btc_historical_routes.py](11_max_btc_historical_routes.py) | Compare historical MAX purchase costs and FX premiums | Downloads daily market and FX data and writes a local CSV |

Use `python .\01_btc_drawdowns.py` and `python .\02_daily_range.py` to establish the inputs, then run the analyses you want. Script 09 uses Windows `curl.exe` for FRED downloads and caches the data as `fred_btc_macro_input.csv`. It can also read a manually downloaded CSV named the same way. [FRED download help](https://fred.stlouisfed.org/help/data/downloading/using-the-download-data-link/)

Scripts 03–06 typically make a decision at a bar close and model execution at the next bar's open. Script 08 uses the next day's closing reference price. Trading costs are 0.20% fee and 0.05% slippage per side. Cash earns zero. Script 03 used a fixed 2026 hourly sample. Yahoo Finance limits access to older intraday data, so the [recorded hourly run](results/hourly_swing_snapshot.txt) is included for reference.

The repository includes charts and research outputs. Rebuild raw inputs from [Coin Metrics](https://github.com/coinmetrics/data), [Yahoo Finance via yfinance](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html), and [FRED](https://fred.stlouisfed.org/). Coin Metrics community exports are subject to their published license and FRED series can have different source terms.
