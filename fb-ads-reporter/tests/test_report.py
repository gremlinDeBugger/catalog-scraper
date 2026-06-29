"""
Tests for report.py — HTML generation layer.

Covers:
  1. HTML escaping — user-supplied strings must not inject markup
  2. Reach formatting — adaptive K/M/plain display
"""
import csv
import pytest

from analytics import load_report
from report import build_html, _fmt_reach


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
STD_HEADERS = ["Day", "Campaign name", "Objective", "Impressions",
               "Reach", "Link clicks", "Amount spent (USD)",
               "Results", "Conversion value (USD)"]


def _make_report(tmp_path, rows, headers=STD_HEADERS):
    p = tmp_path / "data.csv"
    with open(p, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    return load_report(str(p))


# --------------------------------------------------------------------------- #
# 1. HTML escaping
# --------------------------------------------------------------------------- #
class TestHtmlEscaping:
    def test_campaign_name_escaped(self, tmp_path):
        r = _make_report(tmp_path, [
            ["2026-06-01", "<script>alert(1)</script>", "Sales",
             "10000", "8000", "100", "500", "5", "1000"],
        ])
        html = build_html(r, brand="Test")
        assert "<script>alert(1)</script>" not in html
        assert "&lt;script&gt;" in html

    def test_brand_escaped(self, tmp_path):
        r = _make_report(tmp_path, [
            ["2026-06-01", "Camp A", "Sales", "10000", "8000", "100", "500", "5", "1000"],
        ])
        html = build_html(r, brand='<img src=x onerror="alert(1)">')
        assert '<img src=x' not in html
        assert "&lt;img" in html

    def test_objective_escaped(self, tmp_path):
        r = _make_report(tmp_path, [
            ["2026-06-01", "Camp A", "<b>Bold</b>", "10000", "8000", "100", "500", "5", "1000"],
        ])
        html = build_html(r, brand="Test")
        assert "<b>Bold</b>" not in html
        assert "&lt;b&gt;" in html

    def test_safe_strings_pass_through(self, tmp_path):
        r = _make_report(tmp_path, [
            ["2026-06-01", "Summer Sale", "Conversions", "10000", "8000", "100", "500", "5", "1000"],
        ])
        html = build_html(r, brand="Acme Co")
        assert "Summer Sale" in html
        assert "Acme Co" in html


# --------------------------------------------------------------------------- #
# 2. Reach formatting
# --------------------------------------------------------------------------- #
class TestReachFormatting:
    def test_millions(self):
        assert _fmt_reach(2_500_000) == "2.50M"

    def test_exactly_one_million(self):
        assert _fmt_reach(1_000_000) == "1.00M"

    def test_thousands(self):
        assert _fmt_reach(500_000) == "500.0K"

    def test_exactly_one_thousand(self):
        assert _fmt_reach(1_000) == "1.0K"

    def test_small(self):
        assert _fmt_reach(999) == "999"

    def test_zero(self):
        assert _fmt_reach(0) == "0"

    def test_reach_kpi_uses_fmt(self, tmp_path):
        # 500 reach — should show as "500" not "0.00M"
        r = _make_report(tmp_path, [
            ["2026-06-01", "Small Camp", "Sales", "1000", "500", "20", "100", "2", "200"],
        ])
        html = build_html(r, brand="Test")
        assert "0.00M" not in html
        assert "500" in html
