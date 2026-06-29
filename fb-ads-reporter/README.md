# Meta Ads Report Builder

Turns raw Meta (Facebook & Instagram) Ads data into a polished, client-ready performance report — an interactive **HTML dashboard** and a **PDF** you can hand straight to a client.

Marketers and agencies spend hours every week exporting CSVs, building pivot tables, and recalculating ROAS by hand. This tool does it in seconds: drop in a Meta Ads Manager export, get back a professional report with the metrics that matter — spend, ROAS, CPA, CTR, CPC, CPM, reach, and a daily trend — broken down by campaign, with top and underperforming campaigns called out automatically.

> Built by **Jared Jowett** — Python automation, web scraping & debugging.

---

## What it produces

- **HTML dashboard** — headline KPIs, a spend & ROAS trend chart, performance highlights, and a full campaign breakdown table. Clean, branded, client-facing.
- **PDF report** — the same report rendered to a print-ready PDF for sending to clients or stakeholders.

Both are generated from one analytics engine, so the numbers always match.

## Metrics computed

Spend · Impressions · Reach · Frequency · Link clicks · CTR · CPC · CPM · Conversions (results) · CPA · Conversion value · ROAS — overall, per campaign, and as a daily time series.

---

## Quick start

```bash
# 1. install dependencies
pip install -r requirements.txt
python -m playwright install chromium      # for PDF output

# 2. build a report from the included sample data
python main.py

# 3. or run it on your own Meta Ads Manager export
python main.py your_export.csv "Client Name"
```

Output lands in `output/` — `report.html` and `report.pdf`. A sample of both is in `sample_output/`.

## Input format

A standard Meta Ads Manager CSV export with columns:
`Day, Campaign name, Objective, Impressions, Reach, Link clicks, Amount spent (USD), Results, Conversion value (USD)`.
The included `sample_fb_export.csv` shows the exact format.

---

## Architecture

```
fb-ads-reporter/
├── analytics.py   # core engine: parses data, computes all metrics (the reusable heart)
├── report.py      # builds the HTML dashboard from the analytics Report
├── make_pdf.py    # renders the dashboard to PDF (headless Chromium)
├── main.py        # end-to-end runner
├── sample_fb_export.csv
└── sample_output/ # example dashboard + PDF
```

The design separates **data** (`analytics.py`) from **presentation** (`report.py` / `make_pdf.py`). The analytics engine doesn't care where the data came from.

## Roadmap

This is built CSV-first so it works today with the export every advertiser already has. The same engine is designed to plug into the **live Meta Marketing API** (`ads_read` / `read_insights` — read-only, the lighter-weight permission set) so reports refresh automatically from connected ad accounts. From there: scheduled reports, multi-client dashboards, and white-labeling.

## License

MIT — free to use and adapt.

## Tests

```bash
pip install pytest
python -m pytest
```

35 tests cover column matching, value normalization, input validation, and metric math — including a regression guard on the bundled sample so you'll know immediately if a change breaks the numbers.
