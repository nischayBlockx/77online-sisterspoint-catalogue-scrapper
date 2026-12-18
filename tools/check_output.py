"""Fail the run when a scrape looks wrong (expired cookie, empty site, duplicates).

Usage: python tools/check_output.py <catalogue.xlsx> <min_products> <min_rows>
"""
import sys
import openpyxl

path, min_products, min_rows = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ws = openpyxl.load_workbook(path, read_only=True).active
rows = list(ws.iter_rows(values_only=True))
hdr, rows = rows[0], rows[1:]
ix = {h: i for i, h in enumerate(hdr)}
styles = {r[ix["StyleCode"]] for r in rows}
codes = {r[ix["ItemCode"]] for r in rows}
problems = []
if len(styles) < min_products: problems.append(f"only {len(styles)} styles (< {min_products}), cookie/login probably expired")
if len(rows) < min_rows: problems.append(f"only {len(rows)} rows (< {min_rows})")
if len(codes) != len(rows): problems.append(f"{len(rows) - len(codes)} duplicate ItemCodes")
no_price = sum(1 for r in rows if not r[ix["Wholesale_Price_Euro"]])
if no_price: problems.append(f"{no_price} rows without wholesale price")
print(f"{path}: {len(rows)} rows, {len(styles)} styles, {len(codes)} distinct ItemCodes")
if problems:
    print("CHECK FAILED: " + "; ".join(problems)); sys.exit(1)
print("check ok")
