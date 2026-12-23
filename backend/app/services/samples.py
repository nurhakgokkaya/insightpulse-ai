"""Deterministic realistic business datasets for instant exploration."""

import random


def _build_ecommerce_tr() -> tuple[list[str], list[list[object]]]:
    rng = random.Random(42)
    headers = [
        "tarih",
        "bolge",
        "kategori",
        "kanal",
        "urun_grubu",
        "siparis_adedi",
        "gelir_tl",
        "maliyet_tl",
        "kar_tl",
        "memnuniyet_puani",
    ]
    regions = ["Marmara", "Ege", "İç Anadolu", "Akdeniz", "Karadeniz"]
    region_w = {"Marmara": 1.35, "Ege": 1.05, "İç Anadolu": 1.0, "Akdeniz": 0.92, "Karadeniz": 0.78}
    categories = [
        ("Elektronik", "Akıllı Cihaz", 3400, 0.24),
        ("Ev & Yaşam", "Mutfak", 1250, 0.34),
        ("Moda", "Spor Giyim", 980, 0.42),
        ("Kozmetik", "Cilt Bakımı", 740, 0.48),
        ("Kitap & Hobi", "Teknoloji", 420, 0.36),
    ]
    channels = ["Web", "Mobil Uygulama", "Pazaryeri"]

    rows: list[list[object]] = []
    for idx in range(120):
        year = 2025 if idx < 72 else 2026
        month = (idx % 12) + 1
        day = rng.randint(1, 28)
        date_str = f"{year}-{month:02d}-{day:02d}"

        region = regions[idx % len(regions)]
        cat, product, unit_price, margin = categories[(idx // 2 + rng.randint(0, 2)) % len(categories)]
        channel = channels[rng.randint(0, len(channels) - 1)]

        seasonal = 1.25 if month in (11, 12) else (1.08 if month in (5, 6) else 0.95)
        orders = max(12, int(rng.randint(25, 110) * region_w[region] * seasonal))
        revenue = round(orders * unit_price * rng.uniform(0.86, 1.18), 2)
        cost = round(revenue * (1.0 - margin * rng.uniform(0.85, 1.12)), 2)
        profit = round(revenue - cost, 2)
        csat = round(min(5.0, max(3.1, rng.uniform(3.8, 4.9) - (0.25 if channel == "Pazaryeri" else 0.0))), 2)

        rows.append([date_str, region, cat, channel, product, orders, revenue, cost, profit, csat])
    return headers, rows


def _build_saas_en() -> tuple[list[str], list[list[object]]]:
    rng = random.Random(108)
    headers = [
        "month",
        "region",
        "segment",
        "plan",
        "active_accounts",
        "mrr_usd",
        "expansion_usd",
        "churned_accounts",
        "nps_score",
        "support_tickets",
    ]
    regions = ["EMEA", "North America", "APAC", "LATAM"]
    segments = ["Enterprise", "Mid-Market", "SMB"]
    plans = [
        ("Starter", 140),
        ("Growth", 480),
        ("Scale", 1450),
    ]

    rows: list[list[object]] = []
    for idx in range(100):
        year = 2025 if idx < 60 else 2026
        month = (idx % 12) + 1
        date_str = f"{year}-{month:02d}-01"

        region = regions[idx % len(regions)]
        segment = segments[(idx // 3) % len(segments)]
        plan, arpa = plans[0 if segment == "SMB" else (1 if segment == "Mid-Market" else 2)]

        growth_factor = 1.0 + (idx * 0.008)
        accounts = max(8, int(rng.randint(15, 70) * growth_factor * (0.6 if segment == "Enterprise" else 1.2)))
        mrr = round(accounts * arpa * rng.uniform(0.9, 1.14), 2)
        expansion = round(mrr * rng.uniform(0.05, 0.19), 2)
        churned = max(0, int(accounts * rng.uniform(0.01, 0.055)))
        nps = rng.randint(28, 74) if segment == "Enterprise" else rng.randint(18, 62)
        tickets = max(3, int(accounts * rng.uniform(0.18, 0.65)))

        rows.append([date_str, region, segment, plan, accounts, mrr, expansion, churned, nps, tickets])
    return headers, rows


SAMPLES: list[dict] = [
    {
        "id": "ecommerce-tr",
        "name": "E-Ticaret Satış ve Kârlılık (2025–2026)",
        "file_name": "eticaret_satis_2025_2026.csv",
        "language": "tr",
        "description": "Bölge, kategori ve kanal kırılımlı 120 satırlık sipariş, gelir, maliyet, kâr ve memnuniyet verisi.",
        "builder": _build_ecommerce_tr,
    },
    {
        "id": "saas-metrics-en",
        "name": "B2B SaaS Revenue & Retention Analytics",
        "file_name": "b2b_saas_metrics.csv",
        "language": "en",
        "description": "100-row subscription analytics dataset with MRR, expansion revenue, churn, NPS, and support load.",
        "builder": _build_saas_en,
    },
]


def get_sample_metadata() -> list[dict]:
    out: list[dict] = []
    for item in SAMPLES:
        _, rows = item["builder"]()
        out.append(
            {
                "id": item["id"],
                "name": item["name"],
                "language": item["language"],
                "description": item["description"],
                "row_count": len(rows),
            }
        )
    return out


def get_sample_dataset(sample_id: str) -> dict | None:
    for item in SAMPLES:
        if item["id"] == sample_id:
            headers, rows = item["builder"]()
            return {
                "id": item["id"],
                "name": item["name"],
                "file_name": item["file_name"],
                "headers": headers,
                "rows": rows,
            }
    return None
