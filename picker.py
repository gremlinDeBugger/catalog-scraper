"""
picker.py — Catalog Picker & Spreadsheet Builder

Takes a customer "pick list" (part names or keywords + quantities), matches it
against a scraped catalog, and builds a clean, formatted Excel workbook:

  • Pick List  — matched parts, quantities, unit price, line totals, stock flag
  • Not Found  — anything on the request that had no catalog match
  • Full Catalog — everything that was scraped, for reference

This is the deliverable a buyer or purchasing team actually wants: hand it a
list, get back a priced, organized sheet.

Author: Jared Jowett (GremlinHunter)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from scraper import Part

log = logging.getLogger("picker")

# ---- styling constants ---------------------------------------------------- #
HEADER_FILL = PatternFill("solid", fgColor="1B2A41")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(bold=True, size=14, color="1B2A41")
MONEY_FMT = '"$"#,##0.00'
IN_STOCK_FILL = PatternFill("solid", fgColor="E8F5E9")
OUT_FILL = PatternFill("solid", fgColor="FDECEA")
TOTAL_FONT = Font(bold=True, size=11)
THIN = Side(style="thin", color="D0D0D0")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


@dataclass
class PickRequest:
    """One line a customer asked for."""
    query: str          # name or keyword to match
    quantity: int = 1


@dataclass
class PickLine:
    """A matched line: request + the catalog part it resolved to."""
    request: PickRequest
    part: Part

    @property
    def line_total(self) -> float:
        return round(self.part.price * self.request.quantity, 2)


# --------------------------------------------------------------------------- #
# Matching
# --------------------------------------------------------------------------- #
def match_part(query: str, catalog: list[Part]) -> Part | None:
    """
    Resolve a query string to a catalog Part.
    1) exact SKU match  2) exact name match  3) first keyword-in-name match.
    """
    q = query.strip().lower()
    by_sku = {p.sku.lower(): p for p in catalog}
    if q in by_sku:
        return by_sku[q]
    for p in catalog:
        if p.name.lower() == q:
            return p
    for p in catalog:
        if q in p.name.lower() or q in p.description.lower():
            return p
    return None


def build_pick_list(requests: list[PickRequest], catalog: list[Part]):
    """Split requests into matched PickLines and unmatched queries."""
    matched: list[PickLine] = []
    not_found: list[PickRequest] = []
    for req in requests:
        part = match_part(req.query, catalog)
        if part:
            matched.append(PickLine(req, part))
        else:
            not_found.append(req)
    log.info("matched %s / %s requests", len(matched), len(requests))
    return matched, not_found


# --------------------------------------------------------------------------- #
# Excel building
# --------------------------------------------------------------------------- #
def _style_header(ws, headers: list[str], row: int = 1):
    for col, text in enumerate(headers, start=1):
        c = ws.cell(row=row, column=col, value=text)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = BORDER


def _autosize(ws, max_width: int = 55):
    for col_cells in ws.columns:
        length = max((len(str(c.value)) for c in col_cells if c.value is not None), default=10)
        letter = get_column_letter(col_cells[0].column)
        ws.column_dimensions[letter].width = min(length + 3, max_width)


def _sheet_pick_list(wb: Workbook, lines: list[PickLine]):
    ws = wb.active
    ws.title = "Pick List"

    ws["A1"] = "Catalog Pick List"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:G1")

    headers = ["SKU", "Part", "Qty", "Unit Price", "Line Total", "Stock", "Product URL"]
    _style_header(ws, headers, row=3)

    r = 4
    grand_total = 0.0
    for line in lines:
        p = line.part
        ws.cell(row=r, column=1, value=p.sku).border = BORDER
        ws.cell(row=r, column=2, value=p.name).border = BORDER
        ws.cell(row=r, column=3, value=line.request.quantity).border = BORDER
        up = ws.cell(row=r, column=4, value=p.price); up.number_format = MONEY_FMT; up.border = BORDER
        lt = ws.cell(row=r, column=5, value=line.line_total); lt.number_format = MONEY_FMT; lt.border = BORDER
        stock_cell = ws.cell(row=r, column=6, value="In Stock" if p.in_stock else "Out")
        stock_cell.fill = IN_STOCK_FILL if p.in_stock else OUT_FILL
        stock_cell.alignment = Alignment(horizontal="center")
        stock_cell.border = BORDER
        url_cell = ws.cell(row=r, column=7, value=p.url)
        url_cell.hyperlink = p.url
        url_cell.font = Font(color="1155CC", underline="single")
        url_cell.border = BORDER
        grand_total += line.line_total
        r += 1

    # totals row
    ws.cell(row=r + 1, column=4, value="TOTAL").font = TOTAL_FONT
    tot = ws.cell(row=r + 1, column=5, value=round(grand_total, 2))
    tot.number_format = MONEY_FMT
    tot.font = TOTAL_FONT

    in_stock_n = sum(1 for l in lines if l.part.in_stock)
    ws.cell(row=r + 3, column=1,
            value=f"{len(lines)} lines  |  {in_stock_n} in stock  |  "
                  f"{len(lines) - in_stock_n} out").font = Font(italic=True, color="555555")

    _autosize(ws)
    ws.freeze_panes = "A4"


def _sheet_not_found(wb: Workbook, not_found):
    ws = wb.create_sheet("Not Found")
    _style_header(ws, ["Requested", "Qty", "Note"], row=1)
    for i, req in enumerate(not_found, start=2):
        ws.cell(row=i, column=1, value=req.query).border = BORDER
        ws.cell(row=i, column=2, value=req.quantity).border = BORDER
        ws.cell(row=i, column=3, value="No catalog match").border = BORDER
    if not not_found:
        ws.cell(row=2, column=1, value="Everything matched \u2713").font = Font(italic=True, color="2E7D32")
    _autosize(ws)


def _sheet_catalog(wb: Workbook, catalog: list[Part]):
    ws = wb.create_sheet("Full Catalog")
    headers = ["SKU", "Part", "Price", "Rating", "Reviews", "Stock", "Description", "URL"]
    _style_header(ws, headers, row=1)
    for i, p in enumerate(catalog, start=2):
        ws.cell(row=i, column=1, value=p.sku).border = BORDER
        ws.cell(row=i, column=2, value=p.name).border = BORDER
        pr = ws.cell(row=i, column=3, value=p.price); pr.number_format = MONEY_FMT; pr.border = BORDER
        ws.cell(row=i, column=4, value=p.rating).border = BORDER
        ws.cell(row=i, column=5, value=p.reviews).border = BORDER
        sc = ws.cell(row=i, column=6, value="In Stock" if p.in_stock else "Out")
        sc.fill = IN_STOCK_FILL if p.in_stock else OUT_FILL
        sc.alignment = Alignment(horizontal="center"); sc.border = BORDER
        ws.cell(row=i, column=7, value=p.description).border = BORDER
        uc = ws.cell(row=i, column=8, value=p.url)
        uc.hyperlink = p.url; uc.font = Font(color="1155CC", underline="single"); uc.border = BORDER
    _autosize(ws)
    ws.freeze_panes = "A2"


def build_workbook(lines, not_found, catalog, path: str = "pick_list.xlsx") -> str:
    wb = Workbook()
    _sheet_pick_list(wb, lines)
    _sheet_not_found(wb, not_found)
    _sheet_catalog(wb, catalog)
    wb.save(path)
    log.info("workbook saved -> %s", path)
    return path
