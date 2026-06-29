"""Generate a realistic Meta Ads Manager CSV export for the demo."""
import csv, random
from datetime import date, timedelta

random.seed(42)

campaigns = [
    ("Summer Sale - Conversions", "Conversions"),
    ("Brand Awareness - Reach", "Awareness"),
    ("Retargeting - Cart Abandoners", "Conversions"),
    ("New Product Launch - Traffic", "Traffic"),
    ("Lookalike Prospecting", "Conversions"),
    ("Holiday Promo - Catalog Sales", "Sales"),
]

rows = []
start = date(2026, 5, 28)
for day in range(30):
    d = start + timedelta(days=day)
    for camp, obj in campaigns:
        impressions = random.randint(8000, 60000)
        reach = int(impressions * random.uniform(0.55, 0.8))
        clicks = int(impressions * random.uniform(0.008, 0.035))
        spend = round(impressions * random.uniform(0.004, 0.012), 2)
        # conversions depend loosely on objective
        if obj in ("Conversions", "Sales"):
            conversions = int(clicks * random.uniform(0.04, 0.14))
            conv_value = round(conversions * random.uniform(35, 120), 2)
        else:
            conversions = int(clicks * random.uniform(0.0, 0.03))
            conv_value = round(conversions * random.uniform(20, 60), 2)
        rows.append({
            "Day": d.isoformat(),
            "Campaign name": camp,
            "Objective": obj,
            "Impressions": impressions,
            "Reach": reach,
            "Link clicks": clicks,
            "Amount spent (USD)": f"{spend:.2f}",
            "Results": conversions,
            "Conversion value (USD)": f"{conv_value:.2f}",
        })

with open("sample_fb_export.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

print(f"wrote {len(rows)} rows to sample_fb_export.csv")
