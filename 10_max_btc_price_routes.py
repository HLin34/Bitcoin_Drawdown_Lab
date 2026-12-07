"""Compare BTC purchase routes with public MAX order books. No trading API."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from statistics import median

import requests

MAX = "https://max-api.maicoin.com/api/v2"
LOG = Path(__file__).with_name("max_btc_price_snapshots.csv")
ROUTES = (
    ("TWD", "BTC"),
    ("TWD", "USDT", "BTC"),
    ("TWD", "USDC", "BTC"),
    ("TWD", "USDC", "USDT", "BTC"),
    ("TWD", "USDT"),
    ("TWD", "USDC"),
)
D = Decimal


def get(url, params=None):
    reply = requests.get(url, params=params, timeout=9)
    reply.raise_for_status()
    return reply.json()


def markets():
    return {
        (m["base_unit"].upper(), m["quote_unit"].upper()): m
        for m in get(f"{MAX}/markets") if m.get("market_status", "active") == "active"
    }


def get_leg(pairs, source, target):
    if (target, source) in pairs:
        return pairs[target, source], "asks"
    if (source, target) in pairs:
        return pairs[source, target], "bids"
    raise ValueError(f"No active {source}/{target} market on MAX")


def get_book(market):
    data = get(f"{MAX}/depth", {"market": market, "limit": 80})
    for side in ("asks", "bids"):
        data[side] = sorted(
            [(D(str(level[0])), D(str(level[1]))) for level in data[side]],
            reverse=side == "bids",
        )
    return data


def convert(amount, market, side, book, fee):
    remaining = amount
    output = D("0")
    for price, size in book[side]:
        if price <= 0 or size <= 0:
            continue
        if side == "asks":
            used = min(remaining, price * size)
            output += used / price
        else:
            used = min(remaining, size)
            output += used * price
        remaining -= used
        if remaining <= 0:
            break

    if remaining > D("0.00000001") or output <= 0:
        raise ValueError(f"Insufficient displayed order depth on {market['name']}")

    base, quote = (output, amount - remaining) if side == "asks" else (amount - remaining, output)
    if base < D(str(market.get("min_base_amount") or 0)) or quote < D(str(market.get("min_quote_amount") or 0)):
        raise ValueError(f"Below MAX's reported minimum order on {market['name']}")
    return output * (1 - fee)


def price_route(path, books, budget, fee):
    amount = budget
    for market, side in path:
        if market["id"] not in books:
            raise ValueError(f"Missing order book on {market['name']}")
        amount = convert(amount, market, side, books[market["id"]], fee)
    return amount


def coinbase_mid():
    ticker = get("https://api.exchange.coinbase.com/products/BTC-USD/ticker")
    return (D(ticker["bid"]) + D(ticker["ask"])) / 2


def kraken_mids():
    reply = get("https://api.kraken.com/0/public/Ticker", {"pair": "XBTUSD,USDTUSD,USDCUSD"})
    if reply["error"]:
        raise ValueError(", ".join(reply["error"]))
    mids = {}
    for key, ticker in reply["result"].items():
        for coin, symbols in {"BTC": ("XBT", "BTC"), "USDT": ("USDT",), "USDC": ("USDC",)}.items():
            if any(symbol in key for symbol in symbols):
                mids[coin] = (D(ticker["b"][0]) + D(ticker["a"][0])) / 2
    return mids


def fx_reference():
    row = get("https://api.frankfurter.dev/v2/rate/USD/TWD")
    return D(str(row["rate"])), row["date"], "Frankfurter"


def collect(paths, manual_fx):
    market_ids = {m["id"] for path in paths.values() for m, _ in path}
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = {market: pool.submit(get_book, market) for market in market_ids}
        jobs["Coinbase"] = pool.submit(coinbase_mid)
        jobs["Kraken"] = pool.submit(kraken_mids)
        if manual_fx is None:
            jobs["FX"] = pool.submit(fx_reference)

        data = {}
        for name, task in jobs.items():
            try:
                data[name] = task.result()
            except (requests.RequestException, ValueError, KeyError, TypeError, ArithmeticError) as error:
                print(f"Unavailable [{name}]: {error}")
    if manual_fx is not None:
        data["FX"] = (manual_fx, "", "Manual")
    return data


def pct(price, reference):
    return 100 * (price / reference - 1) if reference else None


def number(value, decimals=4):
    return "n/a" if value is None else f"{value:,.{decimals}f}"


def percent(value):
    return "n/a" if value is None else f"{value:+.3f}%"


def snapshot(budget, fee_pct, manual_fx):
    pairs = markets()
    paths = {}
    for route in ROUTES:
        try:
            paths[route] = [get_leg(pairs, a, b) for a, b in zip(route, route[1:])]
        except ValueError as error:
            print(f"{' -> '.join(route)}: {error}")

    data = collect(paths, manual_fx)
    fx, fx_date, fx_source = data.get("FX", (None, "", ""))
    kraken = data.get("Kraken", {})
    sources = {
        name: value for name, value in
        (("Coinbase", data.get("Coinbase")), ("Kraken", kraken.get("BTC"))) if value
    }
    btc_usd = sum(sources.values(), D("0")) / len(sources) if sources else None
    btc_reference = fx * btc_usd if fx and btc_usd else None
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"\nSnapshot {stamp} | NTD {budget:,} | fee {fee_pct}% per leg")
    print(f"USD/TWD reference: {number(fx)} | {fx_source or 'unavailable'} | {fx_date or 'no dated fixing'}")
    print(f"BTC/USD midpoint: {number(btc_usd, 2)} | {', '.join(sources) or 'unavailable'}")
    print(f"International BTC reference: NTD {number(btc_reference, 2)} per BTC before fees")
    print("\nMAX route                             Net amount     Gross NTD/unit    Net NTD/unit"
          "    vs direct    vs reference")

    direct = None
    rows = []
    for route, path in paths.items():
        name = " -> ".join(route)
        try:
            gross = price_route(path, data, budget, D("0"))
            net = price_route(path, data, budget, fee_pct / 100)
        except ValueError as error:
            print(f"{name}: {error}")
            continue

        cost = budget / net
        is_btc = route[-1] == "BTC"
        if route == ("TWD", "BTC"):
            direct = cost
        vs_direct = pct(cost, direct) if is_btc else None
        vs_reference = pct(cost, btc_reference if is_btc else fx)
        stable_usd = kraken.get(route[-1])
        adjusted = pct(cost, fx * stable_usd) if fx and stable_usd else None
        times = [int(data[m["id"]]["timestamp"]) for m, _ in path if data[m["id"]].get("timestamp")]
        if times and max(times) - min(times) > 30:
            print(f"  Timing warning for {name}: MAX order books are more than 30 seconds apart.")

        print(f"{name:<34} {number(net, 8 if is_btc else 4):>13} {number(budget / gross):>17}"
              f" {number(cost):>15} {percent(vs_direct):>12} {percent(vs_reference):>15}")
        if not is_btc:
            print(f"  {route[-1]}/USD midpoint: {number(stable_usd, 6)}; "
                  f"premium adjusted for the stablecoin's USD price: {percent(adjusted)}")

        rows.append(dict(utc=stamp, kind="btc" if is_btc else "stable", route=name,
                         budget_twd=budget, fee_pct=fee_pct, net_quantity=net,
                         twd_per_unit_before_fee=budget / gross, twd_per_unit=cost,
                         vs_direct_pct=vs_direct, vs_reference_pct=vs_reference,
                         vs_depeg_adjusted_fx_pct=adjusted, usd_twd=fx, fx_date=fx_date,
                         fx_source=fx_source, btc_usd_mid=btc_usd, btc_ref_sources="+".join(sources),
                         stable_usd_mid=stable_usd, max_book_timestamp=max(times) if times else ""))

    if not rows:
        raise ValueError("No route could be priced. Check the budget and MAX connectivity.")
    new_file = not LOG.exists() or LOG.stat().st_size == 0
    with LOG.open("a", newline="", encoding="utf-8-sig" if new_file else "utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved this snapshot to {LOG.name}")


def summarize(budget, fee_pct):
    if not LOG.is_file():
        raise ValueError("Run a snapshot without --summary first.")
    groups = {}
    with LOG.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if D(row["budget_twd"]) != budget or D(row["fee_pct"]) != fee_pct:
                continue
            is_btc = row["kind"] == "btc"
            column = "vs_direct_pct" if is_btc else "vs_reference_pct"
            label = "direct BTC/TWD" if is_btc else row["fx_source"]
            if row[column]:
                groups.setdefault((row["route"], label), []).append(D(row[column]))

    if not groups:
        raise ValueError("No matching snapshots for this budget and fee.")
    for (route, benchmark), values in groups.items():
        print(f"{route} vs {benchmark}: n={len(values)}, median {percent(median(values))}, "
              f"range {percent(min(values))} to {percent(max(values))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-twd", type=D, default=D("10000"))
    parser.add_argument("--taker-pct", type=D, default=D("0.16"))
    parser.add_argument("--usd-twd", type=D, help="Override the FX reference with TWD per USD.")
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()

    values = [args.budget_twd, args.taker_pct]
    if args.usd_twd is not None:
        values.append(args.usd_twd)
    if not all(x.is_finite() for x in values):
        parser.error("Inputs must be finite numbers.")
    if args.budget_twd <= 0 or not 0 <= args.taker_pct < 100:
        parser.error("Use a positive budget and a per-leg fee from 0 to less than 100 percent.")
    if args.usd_twd is not None and args.usd_twd <= 0:
        parser.error("--usd-twd must be positive.")
    try:
        if args.summary:
            summarize(args.budget_twd, args.taker_pct)
        else:
            snapshot(args.budget_twd, args.taker_pct, args.usd_twd)
    except (requests.RequestException, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
