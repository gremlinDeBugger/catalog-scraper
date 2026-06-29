"""
main.py — Facebook / Meta Ads Report Builder (end-to-end)

Takes a Meta Ads Manager CSV export and produces a polished HTML dashboard
and a PDF report ready to hand a client.

Usage:
    python main.py                              # uses sample data
    python main.py export.csv "Client Name"     # your data + brand name

Output lands in ./output/  (report.html and report.pdf)

Roadmap: swap load_report's CSV source for a live Meta Marketing API call
(ads_read / read_insights) and the same dashboard/PDF build from live data.

Author: Jared Jowett
"""
from __future__ import annotations
import os, sys

from analytics import load_report
from report import write_html

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    csv_path = argv[0] if len(argv) > 0 else "sample_fb_export.csv"
    brand    = argv[1] if len(argv) > 1 else "Northwind Outfitters"

    if not os.path.exists(csv_path):
        print(f"CSV not found: {csv_path}")
        return 1

    os.makedirs("output", exist_ok=True)
    report = load_report(csv_path)

    html_path = write_html(report, "output/report.html", brand=brand)
    print(f"  dashboard -> {html_path}")

    # PDF is optional (needs playwright + chromium); degrade gracefully
    try:
        from make_pdf import html_to_pdf
        pdf_path = os.path.abspath("output/report.pdf")
        html_to_pdf(os.path.abspath(html_path), pdf_path)
        print(f"  pdf       -> output/report.pdf")
    except Exception as e:
        print(f"  (PDF skipped — install playwright to enable: {e})")

    o = report.overall
    print("\n" + "="*50)
    print(f"  {brand} — Meta Ads Report")
    print(f"  {report.date_range[0]} to {report.date_range[1]}  ·  {len(report.by_campaign)} campaigns")
    print(f"  Spend ${o.spend:,.0f}  ·  ROAS {o.roas:.2f}x  ·  {o.conversions:,} conversions")
    print("="*50)
    return 0

if __name__ == "__main__":
    sys.exit(main())
