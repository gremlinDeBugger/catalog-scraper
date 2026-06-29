"""
Test suite for analytics.py — the data layer.

Covers the four things that matter for surviving real client data:
  1. Column matching   — flexible headers resolve correctly
  2. Normalization     — $, commas, K/M shorthand, blanks, negatives
  3. Validation        — bad input fails with clear errors, not crashes
  4. Metric math       — CTR, CPC, CPM, CPA, ROAS computed correctly

Run with:  python -m pytest  (from the project root)
"""
import csv
import logging

import pytest

from analytics import (
    load_report,
    build_column_map,
    _to_float,
    _norm_header,
    Metrics,
    ReportError,
)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def write_csv(path, headers, rows):
    """Write a CSV to a tmp path and return it as a string."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    return str(path)


STD_HEADERS = ["Day", "Campaign name", "Objective", "Impressions",
               "Reach", "Link clicks", "Amount spent (USD)",
               "Results", "Conversion value (USD)"]


# --------------------------------------------------------------------------- #
# 1. Column matching
# --------------------------------------------------------------------------- #
class TestColumnMatching:
    def test_standard_meta_headers(self):
        m = build_column_map(STD_HEADERS)
        assert m["spend"] == "Amount spent (USD)"
        assert m["campaign"] == "Campaign name"
        assert m["clicks"] == "Link clicks"

    def test_alternate_headers(self):
        # a totally different but valid export
        m = build_column_map(["Date", "Campaign", "Impressions", "Cost",
                              "Purchases", "Value"])
        assert m["day"] == "Date"
        assert m["campaign"] == "Campaign"
        assert m["spend"] == "Cost"
        assert m["conversions"] == "Purchases"

    def test_currency_tag_stripped(self):
        # "(EUR)" should still resolve to spend, not just (USD)
        m = build_column_map(["Campaign", "Impressions", "Amount spent (EUR)"])
        assert m["spend"] == "Amount spent (EUR)"

    def test_case_and_whitespace_insensitive(self):
        m = build_column_map(["  CAMPAIGN  ", "impressions", "SPEND"])
        assert m["campaign"] == "  CAMPAIGN  "
        assert m["spend"] == "SPEND"

    def test_missing_required_raises(self):
        with pytest.raises(ReportError) as e:
            build_column_map(["Date", "Campaign", "Impressions"])  # no spend
        assert "spend" in str(e.value)

    def test_norm_header(self):
        assert _norm_header("Amount spent (USD)") == "amount spent"
        assert _norm_header("  Reach  ") == "reach"
        assert _norm_header("Results") == "results"


# --------------------------------------------------------------------------- #
# 2. Value normalization
# --------------------------------------------------------------------------- #
class TestNormalization:
    def test_plain_number(self):
        assert _to_float("1500", "spend", 1) == 1500.0

    def test_dollar_and_commas(self):
        assert _to_float("$1,200.50", "spend", 1) == 1200.50

    def test_k_shorthand(self):
        assert _to_float("1.2K", "impressions", 1) == 1200.0

    def test_m_shorthand(self):
        assert _to_float("3M", "reach", 1) == 3_000_000.0

    def test_percent_stripped(self):
        assert _to_float("2.5%", "ctr", 1) == 2.5

    @pytest.mark.parametrize("blank", ["", "-", "N/A", "n/a", "null", "None", "—"])
    def test_blanks_become_zero(self, blank):
        assert _to_float(blank, "spend", 1) == 0.0

    def test_negative_clamped_to_zero(self):
        assert _to_float("-5", "clicks", 1) == 0.0

    def test_garbage_becomes_zero(self):
        assert _to_float("abc", "spend", 1) == 0.0

    def test_none_becomes_zero(self):
        assert _to_float(None, "spend", 1) == 0.0


# --------------------------------------------------------------------------- #
# 3. Validation / error handling
# --------------------------------------------------------------------------- #
class TestValidation:
    def test_missing_file(self):
        with pytest.raises(ReportError) as e:
            load_report("/tmp/definitely_not_here_12345.csv")
        assert "not found" in str(e.value).lower()

    def test_empty_file(self, tmp_path):
        p = tmp_path / "empty.csv"
        p.write_text("")
        with pytest.raises(ReportError):
            load_report(str(p))

    def test_missing_required_column(self, tmp_path):
        p = write_csv(tmp_path / "nocol.csv",
                      ["Date", "Campaign", "Impressions"],
                      [["2026-06-01", "Test", "1000"]])
        with pytest.raises(ReportError) as e:
            load_report(p)
        assert "spend" in str(e.value)

    def test_no_data_rows(self, tmp_path):
        p = write_csv(tmp_path / "headeronly.csv", STD_HEADERS, [])
        with pytest.raises(ReportError) as e:
            load_report(p)
        assert "no usable data" in str(e.value).lower()

    def test_blank_campaign_rows_skipped(self, tmp_path):
        p = write_csv(tmp_path / "blanks.csv", STD_HEADERS, [
            ["2026-06-01", "Real Campaign", "Sales", "1000", "800", "20", "50", "5", "250"],
            ["2026-06-02", "", "Sales", "5000", "4000", "10", "30", "1", "50"],  # blank name
        ])
        r = load_report(p)
        assert r.rows_read == 1
        assert r.rows_skipped == 1
        assert any("skipped" in w for w in r.warnings)


# --------------------------------------------------------------------------- #
# 4. Metric math
# --------------------------------------------------------------------------- #
class TestMetrics:
    def _m(self):
        m = Metrics()
        m.add(spend=100.0, impressions=10_000, reach=8000,
              clicks=200, conversions=10, conv_value=500.0)
        return m

    def test_ctr(self):
        assert self._m().ctr == pytest.approx(2.0)        # 200/10000

    def test_cpc(self):
        assert self._m().cpc == pytest.approx(0.5)        # 100/200

    def test_cpm(self):
        assert self._m().cpm == pytest.approx(10.0)       # 100/10000*1000

    def test_cpa(self):
        assert self._m().cpa == pytest.approx(10.0)       # 100/10

    def test_roas(self):
        assert self._m().roas == pytest.approx(5.0)       # 500/100

    def test_frequency(self):
        assert self._m().frequency == pytest.approx(1.25)  # 10000/8000

    def test_zero_division_safe(self):
        # empty metrics must not raise — all derived metrics return 0
        m = Metrics()
        assert m.ctr == 0 and m.cpc == 0 and m.cpm == 0
        assert m.cpa == 0 and m.roas == 0 and m.frequency == 0


# --------------------------------------------------------------------------- #
# 5. End-to-end on messy data (the real-world scenario)
# --------------------------------------------------------------------------- #
class TestEndToEnd:
    def test_messy_export_survives(self, tmp_path):
        p = write_csv(tmp_path / "messy.csv",
            ["Date", "Campaign", "Impressions", "Reach", "Clicks", "Cost", "Purchases", "Value"],
            [
                ["2026-06-01", "Campaign A", "12,500", "8000", "$320", "$1,200.50", "45", "$3,200"],
                ["2026-06-02", "K Shorthand", "1.2K", "900", "15", "45.00", "3", "180"],
                ["2026-06-03", "", "5000", "4000", "10", "30", "1", "50"],         # skipped
                ["2026-06-04", "Negatives", "8000", "6000", "-5", "20", "2", "100"],
            ])
        r = load_report(p)
        assert r.rows_read == 3              # blank-campaign row skipped
        assert r.rows_skipped == 1
        assert r.overall.spend == pytest.approx(1265.50)
        # negative clicks were clamped, so "Negatives" campaign has 0 clicks
        assert r.by_campaign["Negatives"].clicks == 0

    def test_clean_sample_unchanged(self):
        # regression guard: the bundled sample must always load to the same shape
        r = load_report("sample_fb_export.csv")
        assert r.rows_read == 180
        assert len(r.by_campaign) == 6
        assert r.overall.spend == pytest.approx(47985.90, abs=0.01)


# --------------------------------------------------------------------------- #
# 6. Report-level campaign highlights
# --------------------------------------------------------------------------- #
class TestCampaignHighlights:
    def _make_report(self, tmp_path, rows):
        p = write_csv(tmp_path / "h.csv", STD_HEADERS, rows)
        return load_report(p)

    def test_worst_roas_picks_zero_conv_value_campaign(self, tmp_path):
        # A campaign that spent money but returned nothing (ROAS=0) must be
        # the worst, not silently excluded because conv_value==0.
        r = self._make_report(tmp_path, [
            ["2026-06-01", "Good",  "Sales", "10000", "8000", "200", "500", "20", "2000"],
            ["2026-06-02", "Waste", "Sales", "5000",  "4000", "50",  "300", "0",  "0"],
        ])
        worst = r.worst_roas_campaign
        assert worst is not None
        assert worst[0] == "Waste"
        assert worst[1].roas == pytest.approx(0.0)

    def test_best_roas_excludes_zero_spend(self, tmp_path):
        r = self._make_report(tmp_path, [
            ["2026-06-01", "Active",  "Sales", "10000", "8000", "100", "200", "5", "800"],
            ["2026-06-02", "NoSpend", "Sales", "5000",  "4000", "50",  "0",   "0", "0"],
        ])
        best = r.best_roas_campaign
        assert best is not None
        assert best[0] == "Active"

    def test_worst_roas_none_when_no_spend(self, tmp_path):
        r = self._make_report(tmp_path, [
            ["2026-06-01", "Organic", "Awareness", "5000", "4000", "20", "0", "0", "0"],
        ])
        assert r.worst_roas_campaign is None
        assert r.best_roas_campaign is None
