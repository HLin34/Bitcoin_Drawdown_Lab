"""Test whether historical BTC bear-market lows describe the current cycle."""
import argparse
from datetime import date, timedelta
from math import exp, log
from pathlib import Path
from runpy import run_path
from statistics import mean

GENESIS = date(2009, 1, 3)
PEAK_DATES = [date.fromisoformat(day) for day in (
    "2011-06-08", "2013-12-04", "2017-12-16", "2021-11-08"
)]


def money(value, digits=0):
    return "$" + format(value, f",.{digits}f")


def log_age(day):
    return log((day - GENESIS).days / 365.25)


def fit_power_law(points):
    xs = [log_age(day) for day, _ in points]
    ys = [log(price) for _, price in points]
    x_mean, y_mean = mean(xs), mean(ys)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
    slope /= sum((x - x_mean) ** 2 for x in xs)
    intercept = y_mean - slope * x_mean
    return lambda day: exp(intercept + slope * log_age(day))


def read_episodes(project_dir):
    drawdowns = run_path(str(project_dir / "01_btc_drawdowns.py"))
    with (project_dir / "btc_api.csv").open(encoding="utf-8-sig", newline="") as source:
        prices = drawdowns["read_prices"](source)
    episodes = drawdowns["find_drawdowns"](prices)
    completed = {peak[0]: trough for peak, trough, regained in episodes if regained}
    selected = [completed[day] for day in PEAK_DATES]
    active = next((row for row in reversed(episodes) if row[2] is None), None)
    if active is None:
        raise ValueError("No active drawdown exists at this study cutoff.")
    peak, trough, _ = active
    return selected, peak, trough, prices[-1][0]


def render_plot(points, active, cutoff, models, backtest, output):
    left, right, top, bottom = 100, 820, 135, 500
    start = date(2011, 1, 1)
    end = date(cutoff.year + 1, 4, 1)

    def x(day):
        return left + (right - left) * (day - start).days / (end - start).days

    def y(price):
        return bottom - (bottom - top) * log(price) / log(100_000)

    def label(px, py, value, size=16, color="#18313e", weight=400, anchor="start"):
        return (f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" fill="{color}" '
                f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="610" '
        'viewBox="0 0 1160 610" role="img" aria-labelledby="title desc">',
        '<title id="title">Bitcoin cycle lows and two power-law fits</title>',
        '<desc id="desc">Both extrapolations exceed the observed 2026 low. '
        'The completed cycle lows are shown on a logarithmic US-dollar axis.</desc>',
        '<rect width="1160" height="610" fill="#f7f9fa"/>',
        '<g font-family="Segoe UI, Arial, sans-serif">',
        label(47, 38, "BITCOIN DRAWDOWN LAB", 14, "#32616f", 700),
        label(47, 77, "Two fitted curves sit above the latest observed low", 31, weight=700),
        label(47, 104, "Four completed cycle lows · Nominal USD · UTC daily closes", color="#47616c"),
        label(left, 125, "BTC price · USD, log scale", 13, "#47616c"),
    ]
    for level in (1, 10, 100, 1_000, 10_000, 100_000):
        py = y(level)
        svg += [
            f'<path d="M{left},{py:.1f} H{right}" stroke="#d5e0e4"/>',
            label(left - 12, py + 5, money(level), 13, "#47616c", anchor="end"),
        ]

    for year in (2012, 2015, 2018, 2021, 2024, 2026):
        px = x(date(year, 1, 1))
        svg.append(label(px, bottom + 23, str(year), 13, "#47616c", anchor="middle"))

    colors = ("#176580", "#9c613b")
    for (fit_start, model), color, dash in zip(models, colors, ("", "7 5")):
        count = 110
        interval = (cutoff - fit_start).days
        samples = [fit_start + timedelta(days=round(i * interval / count)) for i in range(count + 1)]
        path = " ".join(f"{x(day):.2f},{y(model(day)):.2f}" for day in samples)
        svg.append(f'<polyline points="{path}" fill="none" stroke="{color}" '
                   f'stroke-width="2.8" stroke-dasharray="{dash}"/>')

    for day, price in points:
        px, py = x(day), y(price)
        svg += [
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="#18313e" stroke="#f7f9fa" '
            'stroke-width="1.6"/>',
            label(px + 10, py + 19, f"{day.year} · {money(price, 2)}", 13, weight=600),
        ]

    active_day, active_price = active
    px, py = x(active_day), y(active_price)
    svg += [
        f'<path d="M{px:.1f},{py-7:.1f} l7,7 -7,7 -7,-7 Z" fill="#20755d" '
        'stroke="#f7f9fa" stroke-width="1.6"/>',
        f'<path d="M850,{top} V{bottom}" stroke="#d5e0e4"/>',
        label(878, 162, f"Values on {cutoff.isoformat()}", 16, weight=700),
        label(878, 194, "Four-low fit", 15, colors[0]),
        label(878, 218, money(models[0][1](cutoff)), 22, colors[0], 700),
        label(878, 253, "Fit excluding 2011", 15, colors[1]),
        label(878, 277, money(models[1][1](cutoff)), 22, colors[1], 700),
        label(878, 312, "Observed low to date", 15, "#20755d"),
        label(878, 336, money(active_price), 22, "#20755d", 700),
        label(878, 359, "Current drawdown remains open", 13, "#47616c"),
        label(878, 406, "Holdout of the 2022 low", 15, weight=700),
        label(878, 431, f"Fit from earlier lows: {money(backtest)}", 14),
        label(878, 455, f"Observed: {money(points[-1][1])}", 14),
        label(47, 557, "Source: Coin Metrics PriceUSD. The first fit uses 2011, 2015, 2018 and 2022.", 14, "#47616c"),
        label(47, 580, "The current drawdown is held out of both fits. The curves are descriptive extrapolations.", 14, "#47616c"),
        "</g></svg>",
    ]
    output.write_text("\n".join(svg), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent
    parser.add_argument("--project-dir", type=Path, default=here)
    parser.add_argument("--output", type=Path, default=here / "btc_cycle_lows.svg")
    args = parser.parse_args()

    points, peak, active, cutoff = read_episodes(args.project_dir)
    models = [(points[0][0], fit_power_law(points)), (points[1][0], fit_power_law(points[1:]))]
    holdout = fit_power_law(points[:-1])(points[-1][0])
    render_plot(points, active, cutoff, models, holdout, args.output)

    print(f"Coin Metrics cutoff: {cutoff} UTC")
    print(f"Open cycle: peak {peak[0]} {money(peak[1], 2)}; low {active[0]} {money(active[1], 2)}")
    print(f"Power law using four lows: {money(models[0][1](cutoff), 2)}")
    print(f"Power law excluding 2011: {money(models[1][1](cutoff), 2)}")
    print(f"2022 holdout: {money(holdout, 2)} fitted vs {money(points[-1][1], 2)} observed")
    for drawdown in (0.70, 0.75, 0.80, 0.85, 0.90):
        print(f"{drawdown:>5.0%} drawdown scenario: {money(peak[1] * (1-drawdown), 2)}")
    print(args.output)


if __name__ == "__main__":
    main()
