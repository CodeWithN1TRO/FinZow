"""Generate a reproducible, entirely fictional commercial payments portfolio."""

from pathlib import Path

import numpy as np
import pandas as pd

# Category: typical ticket in rupees, transaction weight, merchant names.
MARKET = {
    "Software": (5200, 20, "Stacklane|KodeDesk|Cirrusly|ModuLab|Flux Suite|Nestware"),
    "Travel": (8400, 13, "Jetway Go|Route Nine|CloudRail|Tripvista|Aero Cove|Flybloom"),
    "Logistics": (
        2900,
        16,
        "Swiftloom|ParcelMint|Haulbase|Docktrail|Rapid Box|Milepost",
    ),
    "Office": (
        2700,
        13,
        "Deskberry|Office Cove|Paper Tide|Workbay|Pencil Loft|Cabinet Co",
    ),
    "Advertising": (
        10600,
        9,
        "Reachline|Pixel Arc|Signal Grove|Adstreamz|Brandfield|Sprout Media",
    ),
    "Meals": (
        1050,
        14,
        "Lunchline|Bean Yard|Spice Room|Mealport|Canteen Co|Bowl Alley",
    ),
    "Utilities": (4150, 9, "Gridway|Wattline|Netlane|Flow Works|IndiFiber|Urban Watts"),
    "Equipment": (
        13700,
        6,
        "Kit Depot|Circuit Bay|Optic Desk|CoreCart|Wire Labs|Gear House",
    ),
}
CITIES = [
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Chennai",
    "Hyderabad",
    "Pune",
    "Kolkata",
    "Ahmedabad",
]
SEGMENTS = ["Small business", "Mid-market", "Enterprise"]
METHODS = ["Corporate card", "UPI", "Bank transfer", "Virtual card"]


def generate(folder: Path, seed=42, size=60_000):
    if size < 1000:
        raise ValueError("Use at least 1,000 attempts.")
    folder.mkdir(exist_ok=True, parents=True)
    rng = np.random.default_rng(seed)
    months = pd.date_range("2024-12-01", periods=24, freq="MS")
    labels = list(MARKET)
    names = [
        (i * 6 + j + 1, m, c)
        for i, (c, (_, _, ms)) in enumerate(MARKET.items())
        for j, m in enumerate(ms.split("|"))
    ]
    merchants = pd.DataFrame(names, columns=["merchant_id", "merchant", "category"])
    segment = rng.choice(3, 600, p=[0.57, 0.30, 0.13])
    city = rng.choice(CITIES, 600)
    customers = pd.DataFrame(
        {
            "account_id": np.arange(1, 601),
            "segment": np.take(SEGMENTS, segment),
            "city": city,
        }
    )
    # A mix of established accounts, new accounts and accounts going dormant.
    begin = rng.integers(-18, 22, 600).clip(0)
    end = np.maximum(begin + 2, rng.integers(12, 51, 600)).clip(max=24)
    weight = np.take([1.0, 1.55, 2.2], segment) * rng.lognormal(0, 0.68, 600)
    spend_scale = np.take([0.72, 1.12, 1.82], segment) * rng.lognormal(0, 0.2, 600)
    seasonal = np.array(
        [
            1.1 if m.month in [3, 10, 11] else 0.93 if m.month in [1, 6] else 1
            for m in months
        ]
    )
    demand = (1 + np.arange(24) * 0.032) * seasonal * rng.uniform(0.96, 1.04, 24)
    tickets = np.array([v[0] for v in MARKET.values()])
    mix = np.array([v[1] for v in MARKET.values()]) / 100
    rows, plans = [], []
    counts = rng.multinomial(size, demand / demand.sum())
    for i, (month, n) in enumerate(zip(months, counts)):
        active_weight = weight * (begin <= i) * (end > i)
        acc = rng.choice(600, n, p=active_weight / active_weight.sum())
        p = mix.copy()
        if month.month in [3, 10, 11]:
            p[[1, 4]] *= 1.35
        cat = rng.choice(len(p), n, p=p / p.sum())
        merchant = (
            6 * cat + rng.choice(6, n, p=[0.32, 0.23, 0.17, 0.13, 0.09, 0.06]) + 1
        )
        method = rng.choice(4, n, p=[0.46, 0.24, 0.20, 0.10])
        days = pd.date_range(month, periods=month.days_in_month)
        dw = np.where(days.weekday < 5, 1.0, 0.28)
        second = (
            rng.choice(len(days), n, p=dw / dw.sum()) * 86400
            + rng.normal(14, 3.3, n).clip(0, 23) * 3600
            + rng.integers(0, 3600, n)
        )
        second = second.astype(int).clip(max=len(days) * 86400 - 1)
        amounts = (
            (100 * tickets[cat] * spend_scale[acc] * rng.lognormal(0, 0.57, n))
            .round()
            .astype(int)
        )
        # Simulate a few large orders, possible repeats and clusters of attempts.
        amounts[rng.choice(n, max(1, n // 240), replace=False)] *= 10
        decline = rng.random(n) < (
            0.025
            + 0.039 * (method == 1)
            + 0.052 * (merchant % 6 == 0)
            + 0.05 * (amounts > 3_500_000)
        )
        for start in range(0, int(n * 0.010), 2):
            (
                acc[start + 1],
                merchant[start + 1],
                amounts[start + 1],
                method[start + 1],
            ) = (acc[start], merchant[start], amounts[start], method[start])
            second[start] = max(0, second[start] - 270)
            second[start + 1] = second[start] + int(rng.integers(15, 270))
            decline[start : start + 2] = False
        for start in range(n // 2, n // 2 + n // 230, 4):
            acc[start : start + 4] = acc[start]
            second[start : start + 4] = max(0, second[start] - 450) + np.arange(4) * 110
            decline[start + 3] = False
        give_back = (rng.random(n) < (0.023 + 0.041 * (merchant % 6 == 4))) & ~decline
        refunds = np.where(
            give_back, np.where(rng.random(n) < 0.7, amounts, amounts // 2), 0
        )
        ts = month + pd.to_timedelta(second, unit="s")
        rows.append(
            pd.DataFrame(
                dict(
                    paid_at=ts,
                    account_id=acc + 1,
                    merchant_id=merchant,
                    method=np.take(METHODS, method),
                    amount_paise=amounts,
                    status=np.where(decline, "Declined", "Approved"),
                    refund_paise=refunds,
                )
            )
        )
        # Independent plan based on a volume assumption and typical category tickets.
        planned_n = size * (1 + i * 0.032) / sum(1 + j * 0.032 for j in range(24))
        for c, v in enumerate(planned_n * mix * tickets * 1.31):
            plans.append(
                (month.strftime("%Y-%m"), labels[c], max(1, round(v / 1000)) * 100_000)
            )
    tx = pd.concat(rows).sort_values("paid_at", kind="stable").reset_index(drop=True)
    tx.insert(0, "payment_id", np.arange(1, len(tx) + 1))
    tx["paid_at"] = tx.paid_at.dt.strftime("%Y-%m-%d %H:%M:%S")
    budgets = pd.DataFrame(plans, columns=["period", "category", "budget_paise"])
    for name, frame in [
        ("accounts", customers),
        ("merchants", merchants),
        ("payments", tx),
        ("budgets", budgets),
    ]:
        frame.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")
