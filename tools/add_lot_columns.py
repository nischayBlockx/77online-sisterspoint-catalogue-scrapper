"""Add structured lot (parcel) columns to a hl_scraper catalogue xlsx, parsed from ProductText.

Usage: python tools/add_lot_columns.py output/zabaione/za_catalogue_all.xlsx
Writes <name>_with_lots.xlsx next to it.
"""
import re, sys, collections
from pathlib import Path
import openpyxl
from openpyxl.styles import Font

NEW = ["Sell_Mode", "Lot_Qty_This_Size", "Lot_Pieces_Total", "Lot_Breakdown", "Lots_In_Stock",
       "Lot_Price_EUR", "Sizes_Not_In_Lot", "Min_Order_Note"]

def parse_offers(text):
    parts = re.split(r"Offer \d+:\s*", text or "")
    parts = [p for p in parts if p.strip()]
    lot = single = None
    for p in parts:
        m = re.search(r"sold as lot of (\d+) pcs \((.*?)\)", p)
        if m and lot is None:
            packs = {}
            for piece in m.group(2).split(", "):
                mm = re.match(r"(.*) x(\d+)$", piece)
                if mm: packs[mm.group(1)] = int(mm.group(2))
            ls = re.search(r"(\d+) lots in stock", p); mo = re.search(r"more than (\d+) lots", p)
            lp = re.search(r"lot price ([\d.,]+) EUR", p)
            ab = re.search(r"sizes NOT in this lot \((.*?)\)", p)
            absent = [x.strip() for x in ab.group(1).split(", ")] if ab else []
            lot = dict(total=int(m.group(1)), packs=packs, absent=absent,
                       lots=int(ls.group(1)) if ls else (int(mo.group(1)) if mo else None),
                       atleast=bool(mo), price=lp.group(1) if lp else "")
        if "single items" in p: single = True
    return lot, single

def main(path):
    wb = openpyxl.load_workbook(path); ws = wb.active
    hdr = [c.value for c in ws[1]]
    ix = {h: i for i, h in enumerate(hdr)}
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    style_sizes = collections.defaultdict(list)
    for r in rows:
        s = r[ix["Size"]]
        if s not in style_sizes[r[ix["StyleCode"]]]: style_sizes[r[ix["StyleCode"]]].append(s)
    for i, h in enumerate(NEW): 
        c = ws.cell(row=1, column=len(hdr) + 1 + i, value=h); c.font = Font(bold=True)
    stats = collections.Counter()
    for n, r in enumerate(rows, 2):
        lot, single = parse_offers(r[ix["ProductText"]])
        color, size = r[ix["Color"]] or "", r[ix["Size"]] or ""
        if lot and single: mode = "Lot or single"
        elif lot: mode = "Lot only"
        elif single: mode = "Single only"
        else: mode = "Not orderable / unknown"
        stats[mode] += 1
        vals = [mode, "", "", "", "", "", "", ""]
        if lot:
            label = f"{color} {size}".strip()
            q = 0 if label in lot["absent"] else lot["packs"].get(label)
            if q is None:  # label may lack colour prefix
                q = next((v for k, v in lot["packs"].items() if k == size or k.endswith(" " + size)), 0)
            bd = " ".join(f"{k.replace(color, '', 1).strip() or k}x{v}" for k, v in lot["packs"].items())
            absent = [a.replace(color, "", 1).strip() for a in lot["absent"] if a.startswith(color + " ") or a == color]
            vals = [mode, q, lot["total"], bd, lot["lots"] if lot["lots"] is not None else "",
                    lot["price"], ", ".join(absent),
                    ("Sold in full lots only. " if mode == "Lot only" else "") +
                    ("This size is NOT in the lot. " if q == 0 else "") +
                    ("More than %s lots in stock (exact number not shown)" % lot["lots"] if lot["atleast"] else "")]
        for i, v in enumerate(vals): ws.cell(row=n, column=len(hdr) + 1 + i, value=v)
    out = Path(path).with_name(Path(path).stem + "_with_lots.xlsx")
    wb.save(out); print(out, dict(stats))

main(sys.argv[1])
