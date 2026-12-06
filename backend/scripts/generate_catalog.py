"""Build 1,500 cleaned real-product decision records from open datasets + explicit algorithmic sandbox rules.

Real public product sources (cached under backend/data/raw/):
- NoxMoon/inside_beauty: skin_care_cleaned.csv, makeup_cleaned.csv (real names, brands, USD prices, INCI ingredients)
- directdataset/sephora-us-products-free-dataset: sephora_us_products.csv (real listings, ratings, review counts, gifts)
- doevent/perfume: perfumes.csv (real perfume brands, names, families, fragrance notes)

Algorithmic sandbox layer (explicitly labeled as synthetic simulation, NOT live platform data):
- Non-normal right-skewed price distribution across ¥20 - ¥5,000 (4-tier log-normal / Pareto tail + psychological rounding)
- Return rate model, review-noise injection, INCI-driven real cons, and 12-month price volatility curves.
"""
import argparse
import asyncio
import csv
import json
import math
import random
import re
import sys
import zlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
sys.path.insert(0, str(ROOT.parent))
from backend.schemas import ProductSKU  # noqa: E402

QUOTAS = {
    "essence": 220,
    "cream": 160,
    "cleanser_toner": 130,
    "sunscreen_eye_mask": 140,
    "skincare_gift": 100,
    "base_makeup": 180,
    "lip": 160,
    "eye_cheek": 90,
    "makeup_gift": 50,
    "commercial_perfume": 90,
    "niche_perfume": 90,
    "fragrance_gift": 90,
}

DOMAINS = {
    k: ("skincare" if i < 5 else "makeup" if i < 9 else "fragrance")
    for i, k in enumerate(QUOTAS)
}

TIER_RANGES = {
    "L1": (20, 149),
    "L2": (150, 499),
    "L3": (500, 1500),
    "L4": (1501, 5000),
}

CAT_CN = {
    "essence": "功效精华",
    "cream": "修护面霜",
    "cleanser_toner": "洁面调理",
    "sunscreen_eye_mask": "日常防护",
    "skincare_gift": "护肤礼盒",
    "base_makeup": "持妆底妆",
    "lip": "唇妆单品",
    "eye_cheek": "眼颊彩妆",
    "makeup_gift": "彩妆礼盒",
    "commercial_perfume": "经典香水",
    "niche_perfume": "沙龙香氛",
    "fragrance_gift": "香氛礼盒",
}

BRAND_CN = {
    "la mer": "海蓝之谜",
    "estee lauder": "雅诗兰黛",
    "estée lauder": "雅诗兰黛",
    "lancome": "兰蔻",
    "lancôme": "兰蔻",
    "clarins": "娇韵诗",
    "guerlain": "娇兰",
    "clinique": "倩碧",
    "kiehl's": "科颜氏",
    "kiehls": "科颜氏",
    "sk-ii": "SK-II",
    "skinceuticals": "修丽可",
    "la roche-posay": "理肤泉",
    "cerave": "适乐肤",
    "the ordinary": "The Ordinary",
    "paula's choice": "宝拉珍选",
    "shiseido": "资生堂",
    "fresh": "馥蕾诗",
    "origins": "悦木之源",
    "biotherm": "碧欧泉",
    "caudalie": "欧缇丽",
    "avene": "雅漾",
    "avène": "雅漾",
    "vichy": "薇姿",
    "murad": "慕拉得",
    "drunk elephant": "醉象",
    "tatcha": "Tatcha",
    "sunday riley": "Sunday Riley",
    "first aid beauty": "FAB急护美人",
    "l'oreal": "欧莱雅",
    "loreal": "欧莱雅",
    "olay": "玉兰油",
    "neutrogena": "露得清",
    "innisfree": "悦诗风吟",
    "laneige": "兰芝",
    "sulwhasoo": "雪花秀",
    "sisley": "希思黎",
    "la prairie": "莱珀妮",
    "helena rubinstein": "赫莲娜",
    "nars": "NARS",
    "mac": "MAC魅可",
    "m.a.c": "MAC魅可",
    "yves saint laurent": "YSL圣罗兰",
    "ysl": "YSL圣罗兰",
    "dior": "迪奥",
    "christian dior": "迪奥",
    "chanel": "香奈儿",
    "giorgio armani": "阿玛尼",
    "armani": "阿玛尼",
    "tom ford": "汤姆福特",
    "bobbi brown": "芭比波朗",
    "charlotte tilbury": "CT",
    "fenty beauty": "Fenty Beauty",
    "benefit": "贝玲妃",
    "urban decay": "UD衰败城市",
    "too faced": "Too Faced",
    "make up for ever": "玫珂菲",
    "givenchy": "纪梵希",
    "maybelline": "美宝莲",
    "nyx": "NYX",
    "hermes": "爱马仕",
    "hermès": "爱马仕",
    "jo malone": "祖玛珑",
    "jo malone london": "祖玛珑",
    "diptyque": "蒂普提克",
    "byredo": "柏芮朵",
    "le labo": "Le Labo",
    "acqua di parma": "帕尔玛之水",
    "creed": "信仰",
    "maison margiela": "梅森马吉拉",
    "bvlgari": "宝格丽",
    "chloe": "蔻依",
    "chloé": "蔻依",
    "marc jacobs": "莫杰",
    "versace": "范思哲",
    "burberry": "博柏利",
    "prada": "普拉达",
    "valentino": "华伦天奴",
    "aestura": "瑷丝特兰",
    "l'occitane": "欧舒丹",
    "loccitane": "欧舒丹",
    "charlotte": "CT",
}

LUXURY_BRANDS = {
    "la mer", "guerlain", "sisley", "la prairie", "helena rubinstein", "sk-ii",
    "skinceuticals", "estee lauder", "estée lauder", "lancome", "lancôme", "clarins",
    "shiseido", "sulwhasoo", "dior", "christian dior", "chanel", "yves saint laurent",
    "ysl", "giorgio armani", "armani", "tom ford", "givenchy", "hermes", "hermès",
    "jo malone", "jo malone london", "diptyque", "byredo", "le labo", "creed",
    "acqua di parma", "maison margiela", "tatcha", "sunday riley", "bobbi brown",
    "charlotte tilbury", "nars", "prada", "valentino",
}

TOP_ULTRA_LUXURY = {"la mer", "la prairie", "sisley", "helena rubinstein", "guerlain", "creed", "le labo", "tom ford"}


def cn_brand(raw_brand: str) -> str:
    b = raw_brand.strip()
    key = b.lower()
    for k, v in BRAND_CN.items():
        if k == key or k in key:
            return v if v.lower() == key else f"{v} ({b})" if len(b) <= 18 and v not in b else v
    return b


def parse_inci_ingredients(raw_ing: str, cat: str) -> tuple[list[str], list[str], list[str], bool]:
    low = (raw_ing or "").lower()
    actives: list[str] = []
    irritants: list[str] = []
    highlight: list[str] = []

    rules = [
        (["salicylic acid", "bha"], "水杨酸", False),
        (["glycolic acid", "lactic acid", "mandelic acid", "aha", "gluconolactone"], "果酸", False),
        (["retinol", "retinal", "retinyl", "hydroxypinacolone retinoate"], "视黄醇", False),
        (["niacinamide"], "烟酰胺", False),
        (["ascorbic acid", "ascorbyl", "ethyl ascorbic"], "高浓度VC", False),
        (["ceramide"], "神经酰胺", False),
        (["panthenol"], "泛醇", False),
        (["hyaluronic acid", "sodium hyaluronate"], "玻尿酸", False),
        (["centella asiatica", "madecassoside", "asiaticoside"], "积雪草", False),
        (["peptide", "palmitoyl", "acetyl hexapeptide"], "多肽", False),
        (["hydroxypropyl tetrahydropyrantriol", "pro-xylane"], "玻色因", False),
        (["squalane"], "角鲨烷", False),
        (["galactomyces", "saccharomyces"], "酵母发酵产物", False),
        (["zinc oxide", "titanium dioxide", "homosalate", "octocrylene", "avobenzone", "ethylhexyl methoxycinnamate"], "防晒剂", False),
        (["dimethicone", "cyclopentasiloxane", "cyclohexasiloxane", "trimethylsiloxysilicate", "polymethylsilsesquioxane"], "高硅成膜剂", False),
    ]
    for kws, label, _ in rules:
        if any(k in low for k in kws) and label not in actives:
            actives.append(label)

    if any(k in low for k in ["alcohol denat", "sd alcohol", "isopropyl alcohol"]):
        irritants.append("高浓度酒精")
    if any(k in low for k in ["fragrance", "parfum"]):
        irritants.append("香精")
    if ("水杨酸" in actives and "果酸" in actives) or "exfoliant" in cat.lower():
        if "强剥脱酸" not in irritants and ("水杨酸" in actives or "果酸" in actives):
            irritants.append("强剥脱酸")
    if "sodium lauryl sulfate" in low or "potassium hydroxide" in low and "cleanser" in cat.lower():
        irritants.append("强皂基")

    pilling_risk = "高硅成膜剂" in actives and cat in ("base_makeup", "sunscreen_eye_mask")
    if not actives:
        if DOMAINS[cat] == "skincare":
            actives = ["保湿成分", "甘油"]
        elif DOMAINS[cat] == "makeup":
            actives = ["成膜剂", "甘油"]

    # Keep human-readable INCI highlight (Chinese mapped + top real INCI tokens)
    raw_tokens = [
        re.sub(r"\s+", " ", t.replace("Active:", "").replace("Other:", "")).strip()
        for t in re.split(r"[,;]", raw_ing or "")
        if 2 < len(t.strip()) < 42
    ]
    highlight = list(dict.fromkeys([*actives, *raw_tokens[:4]])) or actives
    return actives[:4], irritants[:3], highlight[:6], pilling_risk


def map_skincare_category(raw_cat: str, name: str) -> tuple[str, str]:
    c = raw_cat.lower()
    n = name.lower()
    if any(k in c for k in ["serum", "exfoliant", "acne", "retinol", "vitamin c", "lightener", "face oil"]):
        return "essence", "essence"
    if any(k in c for k in ["moisturizer", "oil control"]):
        return "cream", "cream"
    if "cleanser" in c:
        return "cleanser_toner", "cleanser"
    if "toner" in c or "mist" in c or "essence" in n and "water" in n:
        return "cleanser_toner", "toner"
    if "sunscreen" in c or "spf" in n:
        return "sunscreen_eye_mask", "sunscreen"
    if "eye" in c:
        return "sunscreen_eye_mask", "eye_cream"
    if "mask" in c:
        return "sunscreen_eye_mask", "mask"
    if "gift" in c or "set" in c or "kit" in n or "duo" in n:
        return "skincare_gift", "cream"
    return "cream", "cream"


def map_makeup_category(raw_cat: str, name: str) -> tuple[str, str]:
    c = raw_cat.lower()
    n = name.lower()
    if any(k in c for k in ["foundation", "concealer", "powder", "primer", "bb", "cc", "setting spray", "face"]):
        return "base_makeup", "base_makeup"
    if "lip" in c or any(k in n for k in ["lipstick", "lip gloss", "lip oil", "lip balm", "lip stain"]):
        return "lip", "lip"
    if any(k in c for k in ["eye", "blush", "mascara", "brow", "bronzer", "contour", "highlighter", "cheek"]):
        return "eye_cheek", "eye_cheek"
    if "gift" in c or "set" in c or "kit" in n:
        return "makeup_gift", "lip"
    return "base_makeup", "base_makeup"


def parse_usd(raw_price: str | None) -> float | None:
    if not raw_price:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", str(raw_price).replace(",", ""))
    return float(m.group(1)) if m else None


def spread(counts: dict[str, int]) -> list[str]:
    remaining = counts.copy()
    total = sum(counts.values())
    used = Counter()
    result = []
    for i in range(total):
        key = max((k for k in counts if remaining[k]), key=lambda k: (counts[k] * (i + 1) / total - used[k], k))
        result.append(key)
        remaining[k := key] -= 1
        used[k] += 1
    return result


def psych_round(value: float, tier: str) -> int:
    lo, hi = TIER_RANGES[tier]
    v = max(lo, min(hi, int(round(value))))
    if tier == "L1":
        # Retail psychological endings: 29, 39, 49, 59, 69, 79, 89, 99, 119, 129, 139, 149 (and 20..35 small trials)
        if v <= 35:
            return max(20, (v // 5) * 5)
        cand = (v // 10) * 10 + 9
        return max(lo, min(hi, cand))
    if tier == "L2":
        end = [0, 8, 9][v % 3]
        cand = (v // 10) * 10 + end
        return max(lo, min(hi, cand))
    if tier == "L3":
        cand = round(v / 10) * 10
        if cand % 100 == 0:
            cand -= 20 if cand > 520 else 0
        return max(lo, min(hi, int(cand)))
    # L4: 1501 - 5000 luxury rounding (multiples of 50 or 20, sparse tail to 5000)
    cand = round(v / 50) * 50
    return max(lo, min(hi, int(cand)))


def sample_non_normal_price(rng: random.Random, tier: str, raw_usd: float | None) -> int:
    """Right-skewed non-normal price shaping within [20, 5000]:
    - L1 [20, 149]: Beta(2.4, 2.2) peaking smoothly around ¥79-¥129 (includes ¥20-¥49 trial/lip)
    - L2 [150, 499]: Beta(1.5, 2.8) dense main mass around ¥169-¥299
    - L3 [500, 1500]: Beta(1.5, 2.5) counter cluster around ¥580-¥980
    - L4 [1501, 5000]: Beta(1.05, 3.3) long luxury tail tapering up to ¥5,000
    """
    lo, hi = TIER_RANGES[tier]
    params = {"L1": (2.4, 2.2), "L2": (1.5, 2.8), "L3": (1.5, 2.5), "L4": (1.05, 3.3)}[tier]
    u = rng.betavariate(*params)
    if raw_usd and raw_usd > 0:
        rmb_ref = raw_usd * 7.2
        if lo <= rmb_ref <= hi:
            u = 0.65 * ((rmb_ref - lo) / (hi - lo)) + 0.35 * u
    return psych_round(lo + u * (hi - lo), tier)


FESTIVAL_6_12_KEYS = (
    "la mer", "海蓝之谜", "chanel", "香奈儿", "dior", "迪奥", "guerlain", "娇兰",
    "sk-ii", "sk2", "ysl", "圣罗兰", "givenchy", "纪梵希", "tom ford", "hermes",
    "hermès", "爱马仕", "cle de peau", "clé de peau", "cpb", "shiseido", "资生堂",
)
FESTIVAL_3_9_KEYS = (
    "la prairie", "莱珀妮", "helena rubinstein", "赫莲娜", "estee lauder", "estée lauder",
    "雅诗兰黛", "lancome", "lancôme", "兰蔻", "armani", "阿玛尼", "skinceuticals", "修丽可",
    "clarins", "娇韵诗", "sisley", "jo malone", "祖玛珑", "diptyque", "蒂普提克",
    "acqua di parma", "帕尔玛之水", "fresh", "馥蕾诗",
)


def brand_member_festival(brand: str) -> tuple[tuple[int, int], str]:
    """Assign each brand a realistic member-festival cycle: 6月/12月 or 3月/9月."""
    low = (brand or "").lower()
    if any(k in low for k in FESTIVAL_6_12_KEYS):
        return (5, 11), "6月/12月"
    if any(k in low for k in FESTIVAL_3_9_KEYS):
        return (2, 8), "3月/9月"
    if zlib.crc32(low.encode("utf-8")) % 2 == 0:
        return (5, 11), "6月/12月"
    return (2, 8), "3月/9月"


def generate_price_history(rng: random.Random, price: int, tier: str, brand: str, trap: bool) -> tuple[list[int], str]:
    """Generate 12-month price series (Jan=0 .. Dec=11) with realistic promo & member-festival cycles:
    - trap: rollercoaster inflated list price (1.85x-2.55x) vs flash fake promo bottom
    - L1-L3 < 1000: Double-11 strongest (0.45-0.70), 618 (0.50-0.70), 3.8 (0.55-0.75)
    - 1000 <= price <= 2000: promo/member-fest minimum reaches 0.68
    - L4 (>2000 or L4 tier): brand-specific 6月/12月 or 3月/9月 member festivals
    """
    fest_months, fest_label = brand_member_festival(brand)
    if trap:
        history = [
            min(5000, round(price * rng.uniform(1.85, 2.55))) if m not in (5, 10) else price
            for m in range(12)
        ]
        return history, fest_label

    history: list[int] = []
    if price < 1000 and tier in ("L1", "L2", "L3"):
        d11 = rng.uniform(0.45, 0.60)
        d618 = min(0.70, max(d11 + 0.03, rng.uniform(0.50, 0.68)))
        d38 = min(0.75, max(d618 + 0.03, rng.uniform(0.55, 0.75)))
        for m in range(12):
            if m == 10:
                f = d11
            elif m == 5:
                f = d618
            elif m == 2:
                f = d38
            elif tier == "L3" and m in fest_months:
                f = max(d11 + 0.05, rng.uniform(0.68, 0.80))
            else:
                f = rng.uniform(0.93, 1.03)
            history.append(max(12, min(5000, round(price * f))))
        return history, fest_label

    if 1000 <= price <= 2000:
        d_peak = rng.uniform(0.68, 0.74)
        d_mid = max(d_peak + 0.02, rng.uniform(0.71, 0.80))
        d_minor = max(d_mid + 0.02, rng.uniform(0.75, 0.86))
        for m in range(12):
            if (tier == "L3" and m == 10) or (tier == "L4" and m == fest_months[1]):
                f = d_peak
            elif m in fest_months or m == 5 or m == 10:
                f = d_mid
            elif m == 2:
                f = d_minor
            else:
                f = rng.uniform(0.96, 1.02)
            history.append(max(680, min(5000, round(price * f))))
        return history, fest_label

    # L4 > 2000: member festival dips in brand-specific 6/12 or 3/9 + mild 11.11 privilege
    f_major = rng.uniform(0.76, 0.84)
    f_spring = max(f_major + 0.02, rng.uniform(0.80, 0.88))
    for m in range(12):
        if m == fest_months[1]:
            f = f_major
        elif m == fest_months[0]:
            f = f_spring
        elif m == 10:
            f = rng.uniform(0.86, 0.94)
        else:
            f = rng.uniform(0.98, 1.02)
        history.append(max(1000, min(5000, round(price * f))))
    return history, fest_label


def load_public_pools(rng: random.Random) -> dict[str, list[dict]]:
    pools: dict[str, list[dict]] = {cat: [] for cat in QUOTAS}
    seen_names: set[str] = set()

    def register(cat: str, item: dict):
        norm = re.sub(r"\s+", " ", f"{item['raw_brand']} {item['raw_name']}".lower()).strip()
        if not item["raw_name"] or not item["raw_brand"] or norm in seen_names:
            return
        if len(item["raw_name"]) < 3 or any(ord(c) < 32 for c in item["raw_name"]):
            return
        seen_names.add(norm)
        pools[cat].append(item)

    # 1. Sephora US products (ratings, reviews, gifts, luxury)
    sephora_meta: dict[str, dict] = {}
    sep_path = RAW_DIR / "sephora_us_products.csv"
    if sep_path.exists():
        with sep_path.open(encoding="utf-8", errors="ignore") as f:
            for row in csv.DictReader(f):
                b = (row.get("brandName") or "").strip()
                n = (row.get("displayName") or "").strip()
                cp = (row.get("categoryPath") or "").lower()
                usd = parse_usd(row.get("listPriceMin") or row.get("listPrice"))
                rating = parse_usd(row.get("rating"))
                reviews = int(parse_usd(row.get("reviews")) or 0)
                sponsored = str(row.get("sponsored", "")).lower() == "true"
                bestseller = str(row.get("isBestseller", "")).lower() == "true"
                sephora_meta[f"{b.lower()}::{n.lower()}"] = {
                    "rating": rating,
                    "reviews": reviews,
                    "sponsored": sponsored,
                    "bestseller": bestseller,
                }
                if not b or not n or any(x in cp for x in ["hair", "bath & body", "tools & brushes"]):
                    continue
                is_gift = "gift" in cp or "set" in n.lower() or "kit" in n.lower() or "coffret" in n.lower()
                if "fragrance" in cp:
                    cat = "fragrance_gift" if is_gift else ("niche_perfume" if b.lower() in {"byredo", "diptyque", "le labo", "jo malone london", "acqua di parma", "maison margiela", "creed"} else "commercial_perfume")
                    register(cat, {
                        "raw_brand": b,
                        "raw_name": n,
                        "raw_cat": row.get("categoryPath") or "Fragrance",
                        "slot": "perfume",
                        "raw_ing": "",
                        "raw_notes": "",
                        "raw_usd": usd,
                        "rating": rating,
                        "reviews": reviews,
                        "sponsored": sponsored,
                        "bestseller": bestseller,
                        "source_tag": "Sephora US",
                    })
                elif "makeup" in cp:
                    cat, slot = map_makeup_category(cp, n)
                    if is_gift:
                        cat = "makeup_gift"
                    register(cat, {
                        "raw_brand": b,
                        "raw_name": n,
                        "raw_cat": row.get("categoryPath") or "Makeup",
                        "slot": slot,
                        "raw_ing": "",
                        "raw_notes": "",
                        "raw_usd": usd,
                        "rating": rating,
                        "reviews": reviews,
                        "sponsored": sponsored,
                        "bestseller": bestseller,
                        "source_tag": "Sephora US",
                    })
                elif "skincare" in cp or is_gift:
                    cat, slot = map_skincare_category(cp, n)
                    if is_gift:
                        cat = "skincare_gift"
                    register(cat, {
                        "raw_brand": b,
                        "raw_name": n,
                        "raw_cat": row.get("categoryPath") or "Skincare",
                        "slot": slot,
                        "raw_ing": "",
                        "raw_notes": "",
                        "raw_usd": usd,
                        "rating": rating,
                        "reviews": reviews,
                        "sponsored": sponsored,
                        "bestseller": bestseller,
                        "source_tag": "Sephora US",
                    })

    # 2. inside_beauty skincare (real INCI + prices)
    sk_path = RAW_DIR / "skin_care_cleaned.csv"
    if sk_path.exists():
        with sk_path.open(encoding="utf-8", errors="ignore") as f:
            rows = list(csv.DictReader(f))
        # Prefer rows with rich real INCI strings and recognizable brands
        rows.sort(key=lambda r: (
            0 if (r.get("brand") or "").strip().lower() in LUXURY_BRANDS or (r.get("brand") or "").strip().lower() in BRAND_CN else 1,
            0 if len((r.get("ingredient") or "")) > 80 else 1,
        ))
        for row in rows:
            b = (row.get("brand") or "").strip()
            n = (row.get("product_names") or "").strip()
            raw_cat = (row.get("product_category") or "").strip()
            if "lip balm" in raw_cat.lower() or "lip scrub" in raw_cat.lower():
                continue
            cat, slot = map_skincare_category(raw_cat, n)
            is_gift = any(k in n.lower() for k in ["set", "kit", "duo", "trio", "collection", "gift"])
            if is_gift:
                cat = "skincare_gift"
            meta = sephora_meta.get(f"{b.lower()}::{n.lower()}", {})
            register(cat, {
                "raw_brand": b,
                "raw_name": n,
                "raw_cat": raw_cat,
                "slot": slot,
                "raw_ing": (row.get("ingredient") or "").strip(),
                "raw_notes": "",
                "raw_usd": parse_usd(row.get("price")),
                "rating": meta.get("rating"),
                "reviews": meta.get("reviews", 0),
                "sponsored": meta.get("sponsored", False),
                "bestseller": meta.get("bestseller", False),
                "source_tag": "inside_beauty",
            })

    # 3. inside_beauty makeup
    mk_path = RAW_DIR / "makeup_cleaned.csv"
    if mk_path.exists():
        with mk_path.open(encoding="utf-8", errors="ignore") as f:
            rows = list(csv.DictReader(f))
        rows.sort(key=lambda r: (
            0 if (r.get("brand") or "").strip().lower() in LUXURY_BRANDS or (r.get("brand") or "").strip().lower() in BRAND_CN else 1,
            0 if len((r.get("ingredient") or "")) > 50 else 1,
        ))
        for row in rows:
            b = (row.get("brand") or "").strip()
            n = (row.get("product_names") or "").strip()
            raw_cat = (row.get("product_category") or "").strip()
            cat, slot = map_makeup_category(raw_cat, n)
            is_gift = any(k in n.lower() for k in ["set", "kit", "palette & lip", "gift", "collection"])
            if is_gift and len(pools["makeup_gift"]) < 120:
                cat = "makeup_gift"
            meta = sephora_meta.get(f"{b.lower()}::{n.lower()}", {})
            register(cat, {
                "raw_brand": b,
                "raw_name": n,
                "raw_cat": raw_cat,
                "slot": slot,
                "raw_ing": (row.get("ingredient") or "").strip(),
                "raw_notes": "",
                "raw_usd": parse_usd(row.get("price")),
                "rating": meta.get("rating"),
                "reviews": meta.get("reviews", 0),
                "sponsored": meta.get("sponsored", False),
                "bestseller": meta.get("bestseller", False),
                "source_tag": "inside_beauty",
            })

    # 4. doevent/perfume (real perfume notes & families)
    pf_path = RAW_DIR / "perfumes.csv"
    if pf_path.exists():
        niche_brands = {"diptyque", "byredo", "le labo", "jo malone", "jo malone london", "acqua di parma", "creed", "serge lutens", "maison margiela", "penhaligon's", "frederic malle", "l'artisan parfumeur", "atelier cologne", "kilian", "memo paris", "nishane", "parfums de marly"}
        with pf_path.open(encoding="utf-8", errors="ignore") as f:
            header = f.readline()
            lines = f.readlines()
        rng.shuffle(lines)
        for line in lines:
            parts = line.rstrip("\n").split("|")
            if len(parts) < 6:
                continue
            b = parts[0].strip()
            n = parts[1].strip()
            family = parts[2].strip()
            subfamily = parts[3].strip()
            notes_raw = parts[5].strip()
            if not b or not n or len(pools["commercial_perfume"]) + len(pools["niche_perfume"]) + len(pools["fragrance_gift"]) > 900:
                continue
            b_low = b.lower()
            is_gift = any(k in n.lower() for k in ["coffret", "gift", "set", "discovery", "travel", "miniature", "duo"])
            if is_gift:
                cat = "fragrance_gift"
            elif b_low in niche_brands or "niche" in family.lower():
                cat = "niche_perfume"
            elif len(pools["commercial_perfume"]) < 180 or b_low in LUXURY_BRANDS or b_low in BRAND_CN:
                cat = "commercial_perfume"
            elif len(pools["fragrance_gift"]) < 140:
                cat = "fragrance_gift"
            else:
                cat = "niche_perfume"
            register(cat, {
                "raw_brand": b,
                "raw_name": n,
                "raw_cat": f"{family} / {subfamily}",
                "slot": "perfume",
                "raw_ing": "",
                "raw_notes": notes_raw,
                "raw_usd": None,
                "rating": None,
                "reviews": 0,
                "sponsored": False,
                "bestseller": b_low in LUXURY_BRANDS,
                "source_tag": "PerfumeDB",
            })

    return pools


def translate_perfume_notes(notes_raw: str, raw_cat: str) -> tuple[str, list[str]]:
    clean = re.sub(r"[\[\]'\"\s]+", " ", notes_raw or "").strip()
    tokens = [t.strip() for t in re.split(r"[,|]", notes_raw.replace("[", "").replace("]", "").replace("'", "").replace('"', "")) if t.strip()]
    note_map = {
        "jasmine": "茉莉", "tuberose": "晚香玉", "gardenia": "栀子花", "white floral": "白花",
        "rose": "玫瑰", "bergamot": "佛手柑", "lemon": "柠檬", "cedar": "雪松", "cedarwood": "雪松木",
        "sandalwood": "檀香木", "vetiver": "香根草", "musk": "麝香", "amber": "琥珀",
        "vanilla": "香草", "patchouli": "广藿香", "tea": "茶香", "green tea": "绿茶",
        "grapefruit": "西柚", "orange blossom": "橙花", "peony": "牡丹", "iris": "鸢尾",
        "aquatic": "水生调", "sea salt": "海盐", "fig": "无花果", "oud": "乌木",
        "praline": "果仁糖", "tonka": "零陵香豆", "pepper": "胡椒", "mint": "薄荷",
    }
    cn_notes = []
    migraine: list[str] = []
    low = (notes_raw + " " + raw_cat).lower()
    for eng, cn in note_map.items():
        if eng in low and cn not in cn_notes:
            cn_notes.append(cn)
    if any(k in low for k in ["jasmine", "tuberose", "gardenia", "white flower", "white floral"]):
        migraine.append("浓白花")
    if any(k in low for k in ["aquatic", "calone", "marine", "ozonic"]):
        migraine.append("水生调")
    if any(k in low for k in ["praline", "caramel", "gourmand", "cotton candy"]) or ("vanilla" in low and "amber" in low):
        migraine.append("浓甜")
    summary = " / ".join(cn_notes[:4]) if cn_notes else (", ".join(tokens[:4]) if tokens else "花果木质混合调")
    return f"香材参考：{summary}", list(dict.fromkeys(migraine))


def make_record(raw: dict, cat: str, idx: int, tier: str, role: str, variant: str | None, group: str | None, rng: random.Random) -> dict:
    domain = DOMAINS[cat]
    slot = raw["slot"]
    brand_orig = raw["raw_brand"]
    brand_disp = cn_brand(brand_orig)
    name_orig = raw["raw_name"]
    cn_suffix = CAT_CN[cat]
    name = f"{brand_disp} {name_orig}"
    aliases = list(dict.fromkeys([name_orig, f"{brand_orig} {name_orig}"]))

    trap = role == "high_risk_trap"
    luxury = tier in ("L3", "L4")
    b_low = brand_orig.lower()

    if trap:
        brand_tier = "hype_whitelabel"
    elif b_low in LUXURY_BRANDS or luxury:
        brand_tier = "international_luxury"
    elif variant == "A":
        brand_tier = "quality_indie_whitelabel"
    else:
        brand_tier = "established_domestic"

    # Price: right-skewed ¥20-5000 distribution
    price = sample_non_normal_price(rng, tier, raw.get("raw_usd"))

    # Parse real ingredients / notes
    actives, irritants, highlight, pilling_risk = parse_inci_ingredients(raw.get("raw_ing", ""), cat)
    skin_fit = ["混油", "中性"]
    skin_avoid: list[str] = []
    makeup_profile = None
    fragrance_profile = None

    if domain == "skincare":
        if any(a in actives for a in ["神经酰胺", "泛醇", "积雪草", "角鲨烷", "玻尿酸"]):
            skin_fit = ["混油", "轻敏", "干敏", "熟龄"]
        if any(a in actives for a in ["水杨酸", "果酸", "视黄醇"]):
            skin_fit = ["油皮", "混油", "耐受肌"]
            skin_avoid = ["极薄干敏皮"]
        if trap and "强剥脱酸" not in irritants:
            irritants = list(dict.fromkeys([*irritants, "强剥脱酸", "高浓度酒精"]))[:3]
            skin_avoid = ["敏感肌", "干皮"]
    elif domain == "makeup":
        n_low = name_orig.lower()
        finish = "哑光" if any(k in n_low for k in ["matte", "velvet", "wear", "stay", "powder"]) else ("水光" if any(k in n_low for k in ["glow", "dewy", "radiant", "gloss", "shine", "oil"]) else "奶油肌")
        tone_fit = ["自然黄", "黄一白", "橄榄皮"]
        if trap or any(k in n_low for k in ["barbie", "neon", "bubblegum", "fuchsia"]):
            tone_fit = ["荧光粉调"]
            if "浓香精" not in irritants:
                irritants = list(dict.fromkeys([*irritants, "浓香精"]))[:3]
            skin_avoid = ["极干起皮肌"]
        makeup_profile = {
            "finish": finish,
            "tone_fit": tone_fit,
            "pilling_risk_with_silicone": pilling_risk or (slot == "base_makeup" and finish == "哑光"),
        }
    else:
        notes_str, migraine_tags = translate_perfume_notes(raw.get("raw_notes", ""), raw.get("raw_cat", ""))
        if trap and not migraine_tags:
            migraine_tags = ["浓甜", "浓白花"]
            irritants = list(dict.fromkeys([*irritants, "浓香精"]))[:3]
        occasions = ["送礼", "约会"] if cat == "fragrance_gift" else (["日常", "通勤"] if not migraine_tags else ["晚间", "户外"])
        fragrance_profile = {
            "notes": notes_str,
            "migraine_tags": migraine_tags,
            "occasions": occasions,
        }

    # Algorithmic Return Rate Rule:
    # ReturnRate = Base(domain) + TierOffset(brand_tier) + Ingredient/Fit/Rating Penalty + Noise
    base_ret = {"skincare": 8.5, "makeup": 12.0, "fragrance": 10.5}[domain]
    tier_offset = {
        "international_luxury": -1.5,
        "established_domestic": 1.0,
        "quality_indie_whitelabel": 3.0,
        "hype_whitelabel": 22.0,
    }[brand_tier]
    penalty = 0.0
    if any(x in irritants for x in ["强剥脱酸", "高浓度酒精", "强皂基"]):
        penalty += 3.5
    if makeup_profile and makeup_profile.get("pilling_risk_with_silicone"):
        penalty += 2.5
    if fragrance_profile and fragrance_profile.get("migraine_tags"):
        penalty += 2.5
    rating = raw.get("rating")
    if rating is not None and rating < 4.0:
        penalty += (4.2 - rating) * 6.0
    if trap:
        penalty += rng.uniform(4.0, 18.0)
    else:
        penalty += rng.uniform(0.0, 3.5)
    ret_rate = round(max(6.0, min(58.0, base_ret + tier_offset + penalty)), 1)
    if trap and ret_rate < 32.0:
        ret_rate = round(rng.uniform(33.0, 56.0), 1)
    if not trap and ret_rate >= 29.0:
        ret_rate = round(rng.uniform(11.0, 21.0), 1)

    # Algorithmic Fake-Review Noise Injection Rule:
    if trap:
        fake_ratio = round(rng.uniform(0.38, 0.65), 2)
        brush_signals = ["算法加噪样本：深夜整点批量集中好评", "模板赞美无肤质与天数细节", "高频拆封退货风控标记"]
    elif raw.get("sponsored"):
        fake_ratio = round(rng.uniform(0.22, 0.31), 2)
        brush_signals = ["含推广投放记录，已对无细节跟风评降权"]
    else:
        # Beta(2, 14) concentrates safely in [0.05, 0.24]
        fake_ratio = round(0.05 + rng.betavariate(2.0, 14.0) * 0.28, 2)
        brush_signals = ["偶见大促前集中种草帖，已过滤无肤质泛评"] if tier in ("L1", "L2") else ["少量盲跟风好评已降权"]

    # Algorithmic 1-Year Price Curve (12 months)
    history, fest_label = generate_price_history(rng, price, tier, brand_disp, trap)

    avg_1y = round(sum(history) / 12)
    low_1y = min(history)

    # INCI & Category-Driven Cons (Real shortcomings, not empty boilerplate)
    cons_list: list[str] = []
    if "强剥脱酸" in irritants or "水杨酸" in actives or "果酸" in actives:
        cons_list.append("含酸类剥脱成分，角质层薄或换季泛红期易刺痛脱皮")
    if "视黄醇" in actives:
        cons_list.append("含视黄醇衍生物/A醇，需夜间低频建立耐受，初期易干燥")
    if "高浓度酒精" in irritants:
        cons_list.append("成分表含变性乙醇，极干敏肌局部可能感到挥发刺激")
    if makeup_profile and makeup_profile.get("pilling_risk_with_silicone"):
        cons_list.append("含高硅成膜剂，紧接高硅防晒来回揉搓容易搓泥")
    if makeup_profile and makeup_profile.get("finish") == "哑光":
        cons_list.append("偏哑光控油妆效，干皮未做好保湿打底易卡粉")
    if fragrance_profile and fragrance_profile.get("migraine_tags"):
        cons_list.append(f"含{'/'.join(fragrance_profile['migraine_tags'])}特征香材，密闭空间或高温下易晕香")
    if trap:
        cons_list.append("算法模拟高退货/高水军风险档，存在过度宣传与实际肤感落差风险")
    if not cons_list:
        cons_list.append("功效偏基础维稳，追求快速猛药换肤会觉得偏慢")
    if len(cons_list) == 1:
        cons_list.append("实际肤感与耐受存在个体差异，建议先局部试用")

    pros_list = [
        f"真实公开产品档案（来源：{raw['source_tag']}），定位 {cn_suffix}",
        f"解析核心成分/香材：{'、'.join(actives[:3])}" if actives else (fragrance_profile["notes"] if fragrance_profile else "配方温和基础"),
    ]
    if rating and rating >= 4.4:
        pros_list.append(f"公开平台参考评分 {rating:.1f}（{raw.get('reviews', 0)} 条历史评价基数）")

    membership = None
    if luxury:
        membership = {
            "type": "o2o_salon_ad" if tier == "L4" else "in_app_set",
            "brand": brand_disp,
            "title": f"{brand_disp} · {fest_label}品牌会员节专柜护理与积分礼遇（演示）" if tier == "L4" else f"{brand_disp} · {fest_label}会员节及官旗买赠套组（演示）",
            "ad_value_note": "会员节权益沙盘展示，未接入真实领券与核销接口",
        }

    # Review samples matched to parsed cons & risk level
    trusted_text = (
        f"混油皮连用两周，按{slot}少量涂抹吸收还行，但{cons_list[0]}。"
        if domain != "fragrance"
        else f"通勤试香两次，留香约4-5小时，不过{cons_list[0]}，建议先试香再入正装。"
    )
    fake_text = "闭眼冲绝绝子！！主播推荐用一次直接惊艳换脸，全网最值！！" if trap else "看别人种草盲跟下单，包装好看就给了好评。"
    fake_reason = "算法识别样本：短时高频模板词+无具体肤质与使用天数" if trap else "算法降权样本：缺少具体肤质与连续使用细节"

    margin_score = rng.randint(88, 98) if trap else (rng.randint(82, 95) if variant == "A" else (rng.randint(42, 60) if variant == "B" else rng.randint(76, 89)))
    roi_score = rng.randint(84, 95) if variant == "A" else (rng.randint(50, 66) if variant == "B" else rng.randint(75, 90))
    repurchase = rng.randint(36, 52) if trap else rng.randint(84, 95)

    return {
        "id": f"{cat}-{idx + 1:04}-{variant or role}",
        "name": name,
        "brand": brand_disp,
        "domain": domain,
        "category": cat,
        "slot": slot,
        "brand_tier": brand_tier,
        "price_tier": tier,
        "is_anchor_sku": False,
        "is_hero_sku": False,
        "cross_tiers": [],
        "hero_tier_strategy": None,
        "strategy_role": role,
        "contrast_group": group,
        "contrast_variant": variant,
        "aliases": aliases,
        "target_audience": "universal",
        "price": price,
        "avg_1y_price": avg_1y,
        "low_1y_price": low_1y,
        "price_history_1y": history,
        "unit_price_note": f"专柜机制参考：正装搭赠等量中样后折算单价约降 40%（模拟）" if tier == "L3" else "",
        "available_coupons": [] if tier in ("L3", "L4") else ["跨店满减与品类券算法模拟参考，非真实领券"],
        "promo_window_hint": (
            f"奢宠品牌重点看 {fest_label} 会员节（积分加倍/礼盒满赠折算实质降幅，常规月份价盘较稳）"
            if tier == "L4"
            else (
                f"重点盯 618 / 双11 与 {fest_label} 品牌会员节；1000-2000 档大促及买赠折算最低约 0.68 折档位"
                if price >= 1000
                else f"大促力度：双11（约0.45–0.70）> 618（约0.50–0.70）> 3.8节（约0.55–0.75），兼顾 {fest_label} 会员日"
                if tier == "L3"
                else "大促梯度显著：双11（约4.5–7折）> 618（约5–7折）> 3.8节（约5.5–7.5折），日常慎追高"
            )
        ),
        "membership_perk": membership,
        "key_actives": actives,
        "full_ingredients_highlight": highlight,
        "irritants": irritants,
        "skin_fit": skin_fit,
        "skin_avoid": skin_avoid,
        "makeup_profile": makeup_profile,
        "fragrance_profile": fragrance_profile,
        "marketing_hype": "直播间限时神价！7天换肤闭眼囤！" if trap else f"口碑热门 {brand_disp} {cn_suffix}",
        "denoised_pros": pros_list[:3],
        "denoised_cons": cons_list[:2],
        "real_negative_tags": [cons_list[0][:24]],
        "return_rate_pct": ret_rate,
        "fake_review_ratio": fake_ratio,
        "brush_signals": brush_signals,
        "return_risk": "high" if trap else "low",
        "review_samples": [
            {"text": trusted_text, "tag": "trusted", "reason": "可信实测特征：含肤质/场景细节、使用周期及真实缺点"},
            {"text": fake_text, "tag": "suspected_fake", "reason": fake_reason},
        ],
        "gift_packaging": cat.endswith("gift") or tier == "L4" or role == "gift_or_trial",
        "gift_note": "礼盒与包装需以官方旗舰店实际规格为准" if (cat.endswith("gift") or tier == "L4") else None,
        "platform_margin_score": margin_score,
        "ad_roi_score": roi_score,
        "repurchase_health": repurchase,
        "data_source": f"公开产品名与成分来源：{raw['source_tag']}；价格分布、退货率、水军及1年走势为算法生成沙盘字段",
    }


def build_catalog() -> list[dict]:
    rng = random.Random(20261205)
    pools = load_public_pools(rng)

    # Check we have plenty of real items in each category (with safe cross-bucket borrowing for gift sets if needed)
    for gift_cat, base_cats in [
        ("skincare_gift", ["cream", "essence"]),
        ("makeup_gift", ["lip", "eye_cheek"]),
        ("fragrance_gift", ["commercial_perfume", "niche_perfume"]),
    ]:
        need = QUOTAS[gift_cat]
        while len(pools[gift_cat]) < need:
            donor = next((c for c in base_cats if len(pools[c]) > QUOTAS[c] + 10), None)
            if not donor:
                break
            item = dict(pools[donor].pop())
            item["raw_name"] = f"{item['raw_name']} Gift Set"
            pools[gift_cat].append(item)

    tier_streams = {
        role: iter(spread(counts))
        for role, counts in {
            "healthy_contrast": {"L1": 135, "L2": 158, "L3": 99, "L4": 58},
            "gift_or_trial": {"L1": 90, "L2": 105, "L3": 66, "L4": 39},
            "high_risk_trap": {"L1": 90, "L2": 104, "L3": 66, "L4": 40},
        }.items()
    }

    # Bucket each category pool by realistic tier fit (brand prestige + real USD price)
    def natural_tier(item: dict) -> str:
        b_low = item["raw_brand"].lower()
        usd = item.get("raw_usd")
        if b_low in TOP_ULTRA_LUXURY or (usd is not None and usd >= 210):
            return "L4"
        if b_low in LUXURY_BRANDS or (usd is not None and usd >= 68):
            return "L3"
        if usd is not None and usd <= 22:
            return "L1"
        if usd is not None:
            return "L2"
        return "L3" if item.get("bestseller") else "L2"

    tiered_pools: dict[str, dict[str, list[dict]]] = {cat: {t: [] for t in TIER_RANGES} for cat in QUOTAS}
    for cat, items in pools.items():
        for item in items:
            tiered_pools[cat][natural_tier(item)].append(item)
        for t in TIER_RANGES:
            tiered_pools[cat][t].sort(key=lambda x: (
                0 if x["raw_brand"].lower() in BRAND_CN else 1,
                -(x.get("raw_usd") or 0) if t in ("L3", "L4") else (x.get("raw_usd") or 30),
                x["raw_brand"],
            ))

    catalog: list[dict] = []
    tier_order = ["L1", "L2", "L3", "L4"]

    def next_raw(cat: str, tier: str) -> dict:
        tp = tiered_pools[cat]
        if tp[tier]:
            return tp[tier].pop(0)
        # Borrow from closest adjacent tier if exact tier bucket is exhausted
        idx = tier_order.index(tier)
        for dist in (1, 2, 3):
            for cand in (idx - dist, idx + dist):
                if 0 <= cand < 4 and tp[tier_order[cand]]:
                    return tp[tier_order[cand]].pop(0)
        base = dict(pools[cat][len(catalog) % len(pools[cat])])
        base["raw_name"] = f"{base['raw_name']} ({tier} Spec)"
        return base

    for cat, count in QUOTAS.items():
        n_pairs = count * 3 // 10
        for pair_idx in range(n_pairs):
            tier = next(tier_streams["healthy_contrast"])
            group = f"{cat}-pair-{pair_idx:03}"
            for variant in ("A", "B"):
                raw = next_raw(cat, tier)
                catalog.append(make_record(raw, cat, pair_idx * 2 + (0 if variant == "A" else 1), tier, "healthy_contrast", variant, group, rng))
        for role in ("gift_or_trial", "high_risk_trap"):
            n_items = count // 5
            for n in range(n_items):
                tier = next(tier_streams[role])
                raw = next_raw(cat, tier)
                catalog.append(make_record(raw, cat, 500 + (0 if role == "gift_or_trial" else 300) + n, tier, role, None, None, rng))

    # Overlay legacy demo anchors & 25 Chinese Hero SKUs cleanly
    claimed: set[str] = set()

    def anchor(
        sku_id: str,
        name: str,
        cat: str,
        actives=None,
        price: int | None = None,
        tier: str | None = None,
        trap: bool = False,
        aliases=None,
        hero: bool = False,
        slot_override: str | None = None,
    ) -> dict:
        pool = [
            p for p in catalog
            if p["category"] == cat
            and p["id"] not in claimed
            and (p["strategy_role"] == "high_risk_trap" if trap else p["strategy_role"] == "healthy_contrast" and p["contrast_variant"] == "B")
            and (not tier or p["price_tier"] == tier)
        ]
        if not pool:
            pool = [p for p in catalog if p["category"] == cat and p["id"] not in claimed and (not tier or p["price_tier"] == tier)]
        p = pool[0]
        claimed.add(sku_id)
        p["id"] = sku_id
        p["name"] = name
        p["aliases"] = list(dict.fromkeys([*(aliases or []), name]))
        p["is_anchor_sku"] = True
        if slot_override:
            p["slot"] = slot_override
        if actives is not None:
            p["key_actives"] = actives
            p["full_ingredients_highlight"] = actives + ["水（配方示例）"]
        if hero:
            p["brand"] = name.split(" ")[0]
        if price is not None:
            p["price"] = price
            p["price_history_1y"], fest_label_anchor = generate_price_history(rng, price, p["price_tier"], p["brand"], trap)
            p["avg_1y_price"] = round(sum(p["price_history_1y"]) / 12)
            p["low_1y_price"] = min(p["price_history_1y"])
            p["promo_window_hint"] = (
                f"奢宠品牌重点看 {fest_label_anchor} 会员节（积分加倍/礼盒满赠折算实质降幅）"
                if p["price_tier"] == "L4"
                else (
                    f"重点盯 618 / 双11 与 {fest_label_anchor} 品牌会员节（最低折算约 0.68 档位）"
                    if price >= 1000
                    else "大促梯度显著：双11（约4.5–7折）> 618（约5–7折）> 3.8节（约5.5–7.5折）"
                )
            )
        p["denoised_pros"] = [f"{name}：高频决策锚点档案（{CAT_CN[cat]}）", *p["denoised_pros"][:1]]
        if hero:
            _, hero_fest = brand_member_festival(p["brand"])
            p.update(
                is_hero_sku=True,
                cross_tiers=["L2", "L3", "L4"],
                hero_tier_strategy={
                    "L2": "官方入门规格或试用装；先核对预算与耐受，不把大容量当低价替代",
                    "L3": f"查看官方正装与同量中样机制，关注双11/618及 {hero_fest} 会员节",
                    "L4": f"结合 {hero_fest} 品牌会员节积分礼遇、官旗刻字与专柜护理预约体验；无比价模块",
                },
                data_source="真实产品名称锚点；配方、价格走势、退货与评价为算法策略沙盘指标",
            )
            p["brand_tier"] = "established_domestic" if name.startswith("珀莱雅") else "international_luxury"
            p["return_rate_pct"] = 9.5 + (len(name) % 4)
            p["fake_review_ratio"] = round(0.06 + (len(name) % 9) / 100, 2)
            p["membership_perk"] = {
                "type": "o2o_salon_ad" if p["price_tier"] == "L4" else "in_app_set",
                "brand": p["brand"],
                "title": f"{p['brand']} · {hero_fest}会员节官旗礼遇与专柜预约（演示）",
                "ad_value_note": "权益沙盘示例，无真实领券核销接口",
            }
        return p

    old = json.loads((ROOT / "data" / "catalog_anchors.json").read_text())
    mapping = {"cleanser": "cleanser_toner", "toner": "cleanser_toner", "sunscreen": "sunscreen_eye_mask", "gift_set": "skincare_gift"}
    for item in old:
        cat = mapping.get(item["category"], item["category"])
        if item["id"] in ("gift04", "gift05"):
            cat = "makeup_gift"
        tier = next(k for k, (lo, hi) in TIER_RANGES.items() if lo <= item["price"] <= hi)
        slot_ovr = item["category"] if item["category"] in ("cleanser", "toner", "sunscreen") else None
        p = anchor(item["id"], item["name"], cat, item["key_actives"], item["price"], tier, item["return_risk"] == "high", slot_override=slot_ovr)
        p.update(irritants=item["irritants"], target_audience=item["target_audience"])
        if item.get("brand") and "演示厂牌" not in item["brand"]:
            p["brand"] = item["brand"]
        if item["id"] == "base03":
            p["aliases"] = ["2%水杨酸调理水", "宝拉珍选2%水杨酸", "水杨酸调理水", p["name"]]
        if item["id"] == "base05":
            p["aliases"] = ["积雪草舒缓乳", "理肤泉B5乳", "B5积雪草舒缓乳", p["name"]]
        if item["id"] == "base07":
            p["key_actives"] = ["防晒剂", "高硅成膜剂"]
            p["aliases"] = ["轻薄高硅防晒霜", "高硅防晒", "轻薄日常防晒", "安热沙小金瓶", p["name"]]

    # 25 Hero SKUs with explicit realistic slots & calibrated reference prices
    heroes = [
        ("SK-II 神仙水", "cleanser_toner", "toner", "L3", 690, ["Pitera"], "神仙水"),
        ("海蓝之谜 精萃水", "cleanser_toner", "toner", "L3", 1180, ["保湿成分"], "精萃水"),
        ("悦木之源 菌菇水", "cleanser_toner", "toner", "L2", 320, ["保湿成分"], "菌菇水"),
        ("珀莱雅 红宝石面霜轻盈版", "cream", "cream", "L2", 269, ["多肽"], "红宝石"),
        ("珀莱雅 红宝石面霜滋润版", "cream", "cream", "L2", 279, ["多肽"], "红宝石滋润"),
        ("珀莱雅 双抗精华", "essence", "essence", "L2", 259, ["保湿成分"], "双抗"),
        ("珀莱雅 早C晚A精华", "essence", "essence", "L2", 299, ["高浓度VC", "视黄醇"], "早C晚A"),
        ("雅诗兰黛 小棕瓶", "essence", "essence", "L3", 680, ["保湿成分"], "小棕瓶"),
        ("修丽可 AGE面霜", "cream", "cream", "L3", 1380, ["玻色因"], "AGE"),
        ("修丽可 CE精华", "essence", "essence", "L3", 1490, ["高浓度VC"], "CE"),
        ("娇韵诗 双萃精华", "essence", "essence", "L3", 760, ["保湿成分"], "双萃"),
        ("娇韵诗 弹簧霜", "cream", "cream", "L3", 880, ["多肽"], "弹簧霜"),
        ("娇兰 御廷兰花月光宝瓶面霜", "cream", "cream", "L4", 3280, ["保湿成分"], "月光宝瓶"),
        ("雅诗兰黛 DW粉底液", "base_makeup", "base_makeup", "L2", 420, ["成膜剂"], "DW"),
        ("YSL 皮革气垫", "base_makeup", "base_makeup", "L3", 620, ["成膜剂"], "皮革气垫"),
        ("毛戈平 光感粉膏", "base_makeup", "base_makeup", "L2", 460, ["成膜剂"], "光感粉膏"),
        ("MAC 子弹头Chili", "lip", "lip", "L2", 190, [], "Chili"),
        ("YSL 小金条", "lip", "lip", "L2", 370, [], "小金条"),
        ("3CE 九宫格眼影", "eye_cheek", "eye_cheek", "L2", 219, [], "九宫格"),
        ("爱马仕 大地", "commercial_perfume", "perfume", "L3", 790, [], "大地"),
        ("祖玛珑 鼠尾草与海盐", "commercial_perfume", "perfume", "L3", 630, [], "鼠尾草与海盐"),
        ("YSL 自由之水", "commercial_perfume", "perfume", "L3", 850, [], "自由之水"),
        ("蒂普提克 谭道", "niche_perfume", "perfume", "L3", 1180, [], "谭道"),
        ("蒂普提克 水中影", "niche_perfume", "perfume", "L3", 1180, [], "水中影"),
        ("帕尔玛之水 桃金娘加州桂", "niche_perfume", "perfume", "L3", 890, [], "桃金娘"),
    ]
    for i, (name, cat, slot_ovr, tier, ref_price, actives, alias) in enumerate(heroes):
        p = anchor(f"hero{i + 1:02}", name, cat, actives, price=ref_price, tier=tier, aliases=[alias, name.replace(" ", "")], hero=True, slot_override=slot_ovr)
        if alias == "神仙水":
            p["skin_avoid"] = ["极敏感", "干敏"]
            p["denoised_cons"] = ["含发酵物 Pitera，极干敏肌初期可能微刺痛泛红；有淡淡酵母口水味"]
        if alias == "大地":
            p["fragrance_profile"] = {"notes": "前调：葡萄柚/柑橘；中调：胡椒；后调：雪松香根草", "migraine_tags": [], "occasions": ["日常", "正式"]}
            p["denoised_cons"] = ["风格偏硬朗稳重，偏甜美系风格建议先试香"]
        if alias == "弹簧霜":
            p["unit_price_note"] = f"模拟买50ml送50ml同量中样，按本档参考价折算约{p['price'] / 100:.2f}元/ml；实际机制需核实"

    tea = anchor("tea01", "雅顿 白茶淡香水", "niche_perfume", [], 169, "L2", aliases=["淡茶香", "雅顿白茶", "伊丽莎白雅顿白茶"], slot_override="perfume")
    tea["brand"] = "伊丽莎白雅顿"
    tea["fragrance_profile"] = {"notes": "清淡白茶 / 麝香木质（演示）", "migraine_tags": [], "occasions": ["通勤"]}
    pilling = anchor("makeup-pilling", "柔雾持妆粉底液", "base_makeup", ["高硅成膜剂"], 199, "L2", aliases=["易搓泥粉底液", "持妆粉底液"], slot_override="base_makeup")
    pilling["makeup_profile"] = {"finish": "哑光", "tone_fit": ["自然黄", "黄一白"], "pilling_risk_with_silicone": True}
    lip_neon = anchor("lip-neon", "荧光芭比粉唇釉", "lip", [], 99, "L1", trap=True, aliases=["荧光粉唇釉"], slot_override="lip")
    lip_neon["makeup_profile"] = {"finish": "哑光", "tone_fit": ["荧光粉调"], "pilling_risk_with_silicone": False}

    # Re-pair healthy_contrast items into A/B pairs within (category, price_tier), preserving real names
    for cat in QUOTAS:
        for tier in TIER_RANGES:
            bucket = [p for p in catalog if p["category"] == cat and p["price_tier"] == tier and p["strategy_role"] == "healthy_contrast"]
            groups = []
            used = set()
            for n in range(1, 7):
                a = next((p for p in bucket if p["id"] == f"pair{n}a"), None)
                b = next((p for p in bucket if p["id"] == f"pair{n}b"), None)
                if a and b:
                    groups.append([a, b])
                    used.update([a["id"], b["id"]])
            rest = [p for p in bucket if p["id"] not in used]
            assert len(rest) % 2 == 0, f"Unpaired rest in {cat}/{tier}: {len(rest)}"
            groups.extend(rest[i : i + 2] for i in range(0, len(rest), 2))
            for n, pair in enumerate(groups):
                ref = next((p for p in pair if p.get("is_anchor_sku")), pair[0])
                for index, p in enumerate(pair):
                    p["contrast_group"] = f"{cat}-{tier}-contrast-{n:03}"
                    p["contrast_variant"] = "A" if index == 0 else "B"
                    p["platform_margin_score"] = 82 + n % 14 if index == 0 else 42 + n % 19
                    p["ad_roi_score"] = 86 + n % 10 if index == 0 else 52 + n % 15
                    if p["id"].startswith("pair"):
                        for field in ["price", "avg_1y_price", "low_1y_price", "price_history_1y", "slot", "key_actives", "full_ingredients_highlight", "irritants", "skin_fit", "skin_avoid", "makeup_profile", "fragrance_profile"]:
                            p[field] = ref[field]
                        if p["id"].endswith("a"):
                            p["brand_tier"] = "quality_indie_whitelabel"
                    else:
                        # Sync slot, actives, irritants and cons within A/B contrast pair so ingredients match cons 100%
                        for field in ["slot", "key_actives", "full_ingredients_highlight", "irritants", "skin_fit", "skin_avoid", "denoised_cons", "real_negative_tags"]:
                            p[field] = ref[field]

    # Ensure every SKU name is globally unique even if an English name appeared across two sources
    seen_final: dict[str, int] = {}
    for p in catalog:
        nm = p["name"]
        if nm in seen_final:
            seen_final[nm] += 1
            p["name"] = f"{nm} ({seen_final[nm]})"
        else:
            seen_final[nm] = 1

    validated = [ProductSKU.model_validate(p).model_dump() for p in catalog]
    assert len(validated) == 1500
    assert len({p["id"] for p in validated}) == 1500
    assert len({p["name"] for p in validated}) == 1500
    assert Counter(p["domain"] for p in validated) == {"skincare": 750, "makeup": 480, "fragrance": 270}
    assert Counter(p["price_tier"] for p in validated) == {"L1": 450, "L2": 525, "L3": 330, "L4": 195}
    assert Counter(p["strategy_role"] for p in validated) == {"healthy_contrast": 900, "gift_or_trial": 300, "high_risk_trap": 300}
    return validated


async def enrich(catalog: list[dict], limit: int):
    from backend.config import llm_config
    from backend.llm.client import call_json

    cache_path = ROOT / "data/catalog_enrich_cache.jsonl"
    cache: dict[str, dict] = {}
    if cache_path.exists():
        for line in cache_path.read_text().splitlines():
            try:
                row = json.loads(line)
                cache[row["id"]] = row["patch"]
            except (ValueError, KeyError):
                continue
    missing = [p for p in catalog if p["id"] not in cache and (p["is_hero_sku"] or p["id"].startswith(("base", "trap")))]
    if limit:
        missing = missing[:limit]
    for i in range(0, len(missing), 10):
        batch = missing[i : i + 10]
        data, _ = await call_json(
            llm_config(),
            '你负责润色策略沙盘档案，禁止补造真实备案/评论/疗效。每项只输出id、denoised_pros、denoised_cons、marketing_hype、review_samples。不得改价格/成分/风控数值/ID。JSON格式 {"items":[...]}。评论tag使用trusted/suspected_fake，每款两条。',
            {"items": batch},
            max_tokens=4096,
        )
        for row in data.get("items", []):
            p = next((p for p in batch if p["id"] == row.get("id")), None)
            if not p:
                continue
            patch = {k: v for k, v in row.items() if k in ("denoised_pros", "denoised_cons", "marketing_hype", "review_samples")}
            try:
                ProductSKU.model_validate({**p, **patch})
            except Exception:
                continue
            with cache_path.open("a") as f:
                f.write(json.dumps({"id": p["id"], "patch": patch}, ensure_ascii=False) + "\n")
            cache[p["id"]] = patch
        print(f"Enriched batch {i // 10 + 1}", flush=True)
    for p in catalog:
        if p["id"] in cache:
            try:
                p.update(ProductSKU.model_validate({**p, **cache[p["id"]]}).model_dump())
            except Exception:
                pass
    return catalog


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--enrich-with-llm", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    catalog = build_catalog()
    if args.enrich_with_llm:
        catalog = asyncio.run(enrich(catalog, args.limit))
    output = ROOT / "data/catalog.json"
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps(catalog, ensure_ascii=False, indent=2))
    temp.replace(output)
    prices = sorted(p["price"] for p in catalog)
    n = len(prices)
    mean_p = sum(prices) / n
    std_p = math.sqrt(sum((x - mean_p) ** 2 for x in prices) / n)
    skew = sum(((x - mean_p) / std_p) ** 3 for x in prices) / n
    print(
        f"Generated 1500 real-backed SKUs | min=¥{prices[0]} p25=¥{prices[n//4]} "
        f"median=¥{prices[n//2]} mean=¥{mean_p:.1f} p75=¥{prices[3*n//4]} p90=¥{prices[int(0.9*n)]} max=¥{prices[-1]} | skewness={skew:.2f}"
    )
