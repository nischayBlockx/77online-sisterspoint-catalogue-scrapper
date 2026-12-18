"""Extract product data from Bestseller API responses into catalogue format."""
from __future__ import annotations

import re
from typing import Any

from sp_scraper.models import Product, Variant

BASE = "https://more.bestseller.com"


def extract_product_from_api(item: dict, category: str = "") -> Product | None:
    """Convert a Bestseller favourite list line item to a Product.

    Handles the actual API format: each line has id, styleNumber, name, brand,
    pricingDetails, primaryColour, masters (colour variants), etc.
    """
    if not item:
        return None

    style_code = item.get("styleNumber") or item.get("id", "").replace("F_", "") or ""
    style_name = item.get("name") or ""
    brand = item.get("brand") or ""

    pricing = item.get("pricingDetails") or {}
    wholesale_price = pricing.get("price") or pricing.get("originalPrice")
    retail_price = pricing.get("recommendedRetailPrice")

    primary_colour = item.get("primaryColour") or {}
    color = primary_colour.get("name") or ""

    cat_obj = item.get("category") or {}
    cat = category or cat_obj.get("name") or ""

    images = _extract_images_from_line(item)

    url = item.get("url") or ""
    if url and not url.startswith("http"):
        url = f"{BASE}{url}"

    p = Product(
        url=url,
        category=cat,
        brand=brand,
        style_code=style_code,
        style_name=style_name,
        description="",
        composition="",
        care="",
        origin="",
        tariff="",
        weight="",
        weight_unit="",
        season="",
        gender="",
        color=color,
        wholesale_price=wholesale_price,
        retail_price=retail_price,
        images=images,
    )

    variants = _extract_variants_from_masters(item, p)
    if variants:
        p.variants = variants
    else:
        p.variants = [Variant(
            color=color,
            size="one size",
            ean="",
            sku=style_code,
            stock=None,
            wholesale_price=wholesale_price,
            retail_price=retail_price,
        )]

    return p


def _extract_images_from_line(item: dict) -> list[str]:
    images = []
    primary = item.get("primaryImage") or {}
    for key in ("size1800", "size450", "jpegSize450"):
        url = primary.get(key)
        if url and url not in images:
            images.append(url)
            break

    for master in item.get("masters") or []:
        for img_obj in master.get("images") or []:
            url = img_obj.get("size1800") or img_obj.get("size450") or ""
            if url and url not in images:
                images.append(url)
    return images


def _extract_variants_from_masters(item: dict, p: Product) -> list[Variant]:
    """Each master is a colour variant."""
    variants = []
    masters = item.get("masters") or []
    if not masters:
        return variants

    pricing = item.get("pricingDetails") or {}
    wp = pricing.get("price") or pricing.get("originalPrice")
    rp = pricing.get("recommendedRetailPrice")

    for master in masters:
        mid = master.get("id", "").replace("M_", "")
        colour_obj = master.get("colour") or {}
        colour = colour_obj.get("name") or p.color

        master_images = []
        for img_obj in master.get("images") or []:
            url = img_obj.get("size1800") or img_obj.get("size450") or ""
            if url and url not in master_images:
                master_images.append(url)

        variants.append(Variant(
            color=colour,
            size="one size",
            ean="",
            sku=f"{p.style_code}-{mid}" if mid else p.style_code,
            stock=None,
            wholesale_price=wp,
            retail_price=rp,
            images=master_images,
        ))

    return variants


# Bestseller category -> catalogue category (name keywords refine ambiguous ones)
CATEGORY_MAP = {
    "Knit": "Knitwear",
    "T-Shirts & Tops": "Tops", "Shirts": "Tops", "Sweatshirts": "Tops",
    "Jeans": "Bottoms", "Trousers": "Bottoms", "Skirts": "Bottoms", "Shorts": "Bottoms", "Tailoring": "Outerwear",
    "Outerwear": "Outerwear", "Dresses": "Dresses",
    "Socks": "Accessories", "Accessories": "Accessories", "Footwear": "Footwear",
}


def map_category(cat: str, name: str) -> str:
    up = (name or "").upper()
    if cat == "Tailoring" and any(w in up for w in ("PANT", "TROUSER", "SHORT", "SKIRT")):
        return "Bottoms"
    return CATEGORY_MAP.get(cat, cat)


def _quality_fields(text: str) -> dict:
    out = {}
    for line in (text or "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _tidy(text: str) -> str:
    return re.sub(r"\s*\n\s*-\s*", "; ", re.sub(r"[\r\t]+", " ", (text or "").strip())).replace("\n", " ").strip()


def _imgs(objs) -> list[str]:
    if isinstance(objs, dict):
        objs = [objs]
    urls = [(i.get("size1800") or i.get("size450")) for i in objs or [] if isinstance(i, dict)]
    return [u for u in urls if u]


def line_first(srcs: list[dict], line: dict) -> list[dict]:
    """Master dicts from the favourite-list line first (they carry the colour's price), then the rest."""
    ids = {id(m) for m in line.get("masters") or []}
    return sorted(srcs, key=lambda m: 0 if id(m) in ids else 1)


def _ai_flag(srcs: list[dict]) -> bool | None:
    """True when the colour's main photo is marked AI generated (the tile badge on the portal)."""
    vals = []
    for m in srcs:
        pi = m.get("primaryImage") or {}
        if isinstance(pi, dict) and pi.get("isAiGenerated") is not None:
            vals.append(bool(pi["isAiGenerated"]))
        imgs = m.get("images") or []
        if imgs and isinstance(imgs[0], dict) and imgs[0].get("isAiGenerated") is not None:
            vals.append(bool(imgs[0]["isAiGenerated"]))
    return any(vals) if vals else None


def build_product(line: dict, detail: dict | None, sizes: dict | None, category: str = "") -> Product | None:
    """Full product: descriptions from the detail call, sizes/EANs/stock from the sizes call."""
    if detail and detail.get("pricingDetails") and not line.get("pricingDetails"):
        # the favourite-list lines no longer carry prices; the product detail call does
        line = {**line, "pricingDetails": detail["pricingDetails"]}
    p = extract_product_from_api(line, category=category)
    if not p:
        return None
    pricing = line.get("pricingDetails") or {}
    if pricing.get("originalPrice") and pricing.get("discount"):
        p.attributes["original_price"] = str(pricing["originalPrice"])
        p.attributes["discount_percent"] = str(pricing["discount"])
    detail = detail or {}
    q = _quality_fields(detail.get("qualityDescription", ""))
    p.composition = q.get("composition", "")
    gender = q.get("gender", "").lower()
    p.gender = {"female": "female", "male": "male"}.get(gender, gender)
    desc = _tidy(detail.get("salesDescription", ""))
    sust = _tidy(detail.get("sustainabilityDescription", ""))
    p.description = " ".join(x for x in (desc, f"Sustainability: {sust}" if sust else "") if x)
    splashes = {s.get("type") for m in line.get("masters") or [] for s in m.get("splashes") or []} | \
               {s.get("type") for s in detail.get("splashes") or []}
    p.season = "NOS" if any(t and "NeverOutOfStock" in t for t in splashes) else ""
    if q.get("manufacture"):
        p.attributes["manufacture"] = q["manufacture"]
    if detail.get("images"):
        p.images = _imgs(detail["images"]) or p.images

    if not sizes:
        return p
    lookups = sizes.get("lookups", {})
    masters = lookups.get("masters", {})
    avail = lookups.get("availabilities", {}).get("availabilities", {})
    by_id: dict[str, list[dict]] = {}
    for src in (detail.get("masters") or [], line.get("masters") or []):
        for m in src:
            by_id.setdefault("M_" + str(m.get("id", "")).replace("M_", ""), []).append(m)
    variants: list[Variant] = []
    for mid, m in masters.items():
        srcs = by_id.get(mid, [])
        mid_num = mid.replace("M_", "")
        colour = next((x.get("name") for x in srcs if x.get("name") and x.get("name") != mid_num), "") \
            or (m.get("colour") or {}).get("name") or p.color
        imgs = next((_imgs(x.get("images")) for x in srcs if _imgs(x.get("images"))), [])
        # per-colour price and AI-photo flag (the list line has them per colour; fall back to the style level)
        pr = next((x.get("pricingDetails") for x in srcs if x.get("pricingDetails")), None) or {}
        w_price = pr.get("price") if pr.get("price") is not None else p.wholesale_price
        r_price = pr.get("recommendedRetailPrice") if pr.get("recommendedRetailPrice") is not None else p.retail_price
        o_price = pr.get("originalPrice") if pr.get("discount") else None
        ai = _ai_flag(srcs)
        order = list(m.get("sizes") or [])
        for grp in m.get("variantsGroupedByLength") or []:
            length = re.sub(r"[^0-9A-Za-z.]", "", grp.get("length") or "")
            by_size = grp.get("variantsBySize") or {}
            for size in order + [x for x in by_size if x not in order]:
                for ean in by_size.get(size, []):
                    # sizes missing from the availability list have no stock at all
                    stock = (avail.get(str(ean)) or {}).get("totalAmount", 0)
                    variants.append(Variant(
                        color=colour, size=f"{size}/{length}" if length else size, ean=str(ean),
                        sku=f"{p.style_code}-{mid.replace('M_', '')}-{size}{('-' + length) if length else ''}",
                        stock=int(stock) if isinstance(stock, (int, float)) else None,
                        wholesale_price=w_price, retail_price=r_price, images=imgs,
                        original_price=o_price, ai_generated=ai))
    # colours of the style that have no orderable sizes: keep a record instead of exporting size-less rows
    with_sizes = {v.sku.split("-")[1] for v in variants}
    no_sizes = []
    for mid in masters:
        num = mid.replace("M_", "")
        if num not in with_sizes:
            srcs = by_id.get(mid, [])
            nm = next((x.get("name") for x in srcs if x.get("name") and x.get("name") != num), "") \
                or (masters[mid].get("colour") or {}).get("name") or ""
            no_sizes.append(f"{nm} ({num})")
    if no_sizes:
        p.attributes["colours_without_sizes"] = "; ".join(no_sizes)
    # same colour name on different masters: make the name unique within the style
    seen: dict[str, set[str]] = {}
    for v in variants:
        seen.setdefault(v.color, set()).add(v.sku.split("-")[1])
    for v in variants:
        if len(seen[v.color]) > 1:
            v.color = f"{v.color} ({v.sku.split('-')[1]})"
    if variants:
        # the colour shown on the portal tile (primary image) goes first, so style-level tags follow the tile
        prim = ((line.get("primaryImage") or {}).get("size1800") or (line.get("primaryImage") or {}).get("size450") or "")
        prim_mid = ""
        for m in line.get("masters") or []:
            pi = m.get("primaryImage") or {}
            if prim and prim in (pi.get("size1800"), pi.get("size450")):
                prim_mid = str(m.get("id", "")).replace("M_", ""); break
        if prim_mid:
            variants.sort(key=lambda v: 0 if v.sku.split("-")[1] == prim_mid else 1)
        p.variants = variants
        p.color = variants[0].color
    return p
