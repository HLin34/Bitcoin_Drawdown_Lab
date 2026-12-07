"""Compare historical BTC purchase routes using daily closes and modeled fees."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

MAX = "https://max-api.maicoin.com/api/v2/k"
KRAKEN = "https://api.kraken.com/0/public/OHLC"
CBC = "https://cpx.cbc.gov.tw/api/OpenData/FTDOpenData_Day"
MAX_MARKETS = ("btctwd", "btcusdt", "usdttwd", "usdctwd", "usdcusdt")


def get(url, **params):
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    return response.json()


def closes(rows):
    dates = pd.to_datetime([row[0] for row in rows], unit="s", utc=True)
    dates = dates.tz_localize(None).normalize()
    prices = pd.Series([float(row[4]) for row in rows], index=dates).sort_index()
    return prices[~prices.index.duplicated(keep="last")]


def max_close(market, days):
    return closes(get(MAX, market=market, period=1440, limit=days + 2))


def kraken_close(pair):
    reply = get(KRAKEN, pair=pair, interval=1440)
    if reply["error"]:
        raise RuntimeError(", ".join(reply["error"]))
    rows = next(value for key, value in reply["result"].items() if key != "last")
    return closes(rows)


def fx_close():
    rows = pd.DataFrame(get(CBC))
    dates = pd.to_datetime(rows["日期"], format="%Y%m%d")
    rates = pd.to_numeric(rows["NTD_USD"], errors="coerce")
    return pd.Series(rates.to_numpy(), index=dates).dropna().sort_index()


def load(days):
    end = pd.Timestamp.now(tz="UTC").normalize().tz_localize(None) - pd.Timedelta(days=1)
    dates = pd.date_range(end=end, periods=days, freq="D")

    with ThreadPoolExecutor(max_workers=9) as pool:
        jobs = {m: pool.submit(max_close, m, days) for m in MAX_MARKETS}
        for name, pair in (("btcusd", "XBTUSD"), ("usdtusd", "USDTUSD"), ("usdcusd", "USDCUSD")):
            jobs[name] = pool.submit(kraken_close, pair)
        fx = pool.submit(fx_close)
        data = {name: task.result() for name, task in jobs.items()}
        data["usdtwd_fx"] = fx.result().reindex(
            dates, method="ffill", tolerance=pd.Timedelta(days=7)
        )

    # Use the same completed UTC days for every route. Do not fill missing crypto closes.
    return pd.DataFrame(data, index=dates).dropna()


def compare(data, fee):
    factor = 1 - fee
    direct = data["btctwd"] / factor
    usdt_gross = data["usdttwd"] * data["btcusdt"]
    usdc_gross = data["usdctwd"] / data["usdcusdt"] * data["btcusdt"]
    international = data["btcusd"] * data["usdtwd_fx"]

    result = pd.DataFrame(index=data.index)
    result["direct_twd_per_btc"] = direct
    result["via_usdt_twd_per_btc"] = usdt_gross / factor**2
    result["via_usdc_usdt_twd_per_btc"] = usdc_gross / factor**3
    result["international_twd_per_btc"] = international
    result["usdt_route_vs_direct_pct"] = 100 * (result["via_usdt_twd_per_btc"] / direct - 1)
    result["usdc_route_vs_direct_pct"] = 100 * (result["via_usdc_usdt_twd_per_btc"] / direct - 1)
    result["direct_vs_international_pct"] = 100 * (direct / international - 1)
    result["usdt_vs_twd_fx_pct"] = 100 * (data["usdttwd"] / factor / data["usdtwd_fx"] - 1)
    result["usdc_vs_twd_fx_pct"] = 100 * (data["usdctwd"] / factor / data["usdtwd_fx"] - 1)
    result["usdt_depeg_adjusted_pct"] = 100 * (
        data["usdttwd"] / factor / (data["usdtwd_fx"] * data["usdtusd"]) - 1
    )
    result["usdc_depeg_adjusted_pct"] = 100 * (
        data["usdctwd"] / factor / (data["usdtwd_fx"] * data["usdcusd"]) - 1
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--taker-pct", type=float, default=0.16)
    args = parser.parse_args()
    if not 7 <= args.days <= 365 or not 0 <= args.taker_pct < 100:
        parser.error("Use 7 to 365 days and a fee from 0 to less than 100 percent.")

    data = load(args.days)
    if data.empty:
        raise RuntimeError("No common dates across MAX, Kraken, and CBC.")
    result = compare(data, args.taker_pct / 100)
    print(f"Common UTC dates: {data.index[0].date()} to {data.index[-1].date()}")
    print(f"Matched days: {len(data)}/{args.days} | Modeled fee: {args.taker_pct}% per MAX leg\n")

    for column in result.filter(regex=r"_pct$"):
        series = result[column]
        cheaper = int(series.lt(-1e-9).sum())
        above = int(series.gt(1e-9).sum())
        print(f"{column:<30} median {series.median():+7.3f}% | "
              f"below benchmark {cheaper}/{len(series)} | above {above}/{len(series)}")

    output = Path(__file__).with_name("max_btc_historical_routes.csv")
    result.to_csv(output, index_label="date_utc", encoding="utf-8-sig", float_format="%.8f")
    print(f"\nSaved {output.name}")


if __name__ == "__main__":
    main()
