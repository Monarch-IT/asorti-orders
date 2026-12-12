#!/usr/bin/env python3
"""
Новогодний PDF-каталог Asorti из products.json.

Запуск:   python3 scripts/make_catalog.py
Результат: catalog/Asorti_Novogodniy_Katalog.pdf

Фото товаров (необязательно): положите файл в catalog/photos/<slug>.png|jpg
(slug печатается в catalog/photos/_expected.txt). Белый фон вырезается
автоматически, товар получает тень и новогодний колпак. Если фото нет —
рисуется векторная иллюстрация упаковки.
"""
import json, math, os, random, re, sys
from collections import OrderedDict

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from reportlab.lib.colors import HexColor, Color, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "catalog")
PHOTO_DIR = os.path.join(OUT_DIR, "photos")
OUT_PDF = os.path.join(OUT_DIR, "Asorti_Novogodniy_Katalog.pdf")
os.makedirs(PHOTO_DIR, exist_ok=True)

pdfmetrics.registerFont(TTFont("F", os.path.join(ROOT, "fonts/DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("FB", os.path.join(ROOT, "fonts/DejaVuSansCondensed-Bold.ttf")))
pdfmetrics.registerFont(TTFont("FS", os.path.join(ROOT, "fonts/DejaVuSerif-Bold.ttf")))

W, H = A4
GREEN = HexColor("#0E3B2C"); GREEN2 = HexColor("#165a43")
RED = HexColor("#B3202A"); RED2 = HexColor("#8e1520")
GOLD = HexColor("#D9B04A"); GOLD2 = HexColor("#F3DA8C")
CREAM = HexColor("#FFF8E8"); INK = HexColor("#1d2b25")

# ---------------------------------------------------------------- data
products = json.load(open(os.path.join(ROOT, "products.json"), encoding="utf-8"))
# разделы и названия — как фильтры на сайте (public/index.html, #categoryChips)
CAT_ORDER = ["СТИРАЛЬНЫЕ ПОРОШКИ", "КОНДИЦИОНЕРЫ", "ГЕЛИ ДЛЯ СТИРКИ", "КАПСУЛЫ ДЛЯ СТИРКИ",
             "ЧИСТЯЩИЕ И МОЮЩИЕ СРЕДСТВА", "УХОД ЗА СОБОЙ И КОНДИЦИОНЕРЫ"]
CAT_TITLE = {
    "СТИРАЛЬНЫЕ ПОРОШКИ": "Порошки",
    "КОНДИЦИОНЕРЫ": "Кондиционеры",
    "ГЕЛИ ДЛЯ СТИРКИ": "Гели",
    "КАПСУЛЫ ДЛЯ СТИРКИ": "Капсулы",
    "ЧИСТЯЩИЕ И МОЮЩИЕ СРЕДСТВА": "Чистящие",
    "УХОД ЗА СОБОЙ И КОНДИЦИОНЕРЫ": "Шампуни / Уход",
}
CAT_BLURB = {
    "СТИРАЛЬНЫЕ ПОРОШКИ": "Порошки и вёдра для идеальной чистоты",
    "КОНДИЦИОНЕРЫ": "Мягкость и аромат белья",
    "ГЕЛИ ДЛЯ СТИРКИ": "Жидкие средства для бережной стирки",
    "КАПСУЛЫ ДЛЯ СТИРКИ": "Удобно, чисто, без лишних движений",
    "ЧИСТЯЩИЕ И МОЮЩИЕ СРЕДСТВА": "Чистящие и моющие средства для дома",
    "УХОД ЗА СОБОЙ И КОНДИЦИОНЕРЫ": "Шампуни для всей семьи",
}
MERGE = {}
# позиции, которых нет в продаже: в приложении остаются, в каталог не попадают
EXCLUDE = {("Perwoll", "Ведро")}
# цены только для каталога (в приложении/на сайте не меняются): (бренд, тип, фасовка) -> цена
PRICE_FIX = {("Иран гель", "Гель для стирки", "2.4 л"): 100000}
for p in products:
    k = (p["brand"], p["type"], p["volume"])
    if k in PRICE_FIX: p["price"] = PRICE_FIX[k]
cats = OrderedDict((k, OrderedDict()) for k in CAT_ORDER if k not in MERGE)
for p in products:
    if (p["brand"], p["type"]) in EXCLUDE: continue
    cats.setdefault(MERGE.get(p["category"], p["category"]), OrderedDict()).setdefault((p["brand"], p["type"]), []).append(p)
# merge small «КОНДИЦИОНЕРЫ» into the care section visually: keep separate but same page flow
for k in list(cats):
    for g in cats[k].values():
        g.sort(key=lambda p: p["price"])


DESC = {}
_dp = os.path.join(OUT_DIR, "descriptions.json")
if os.path.exists(_dp):
    DESC = {k: v for k, v in json.load(open(_dp, encoding="utf-8")).items() if not k.startswith("_")}
# цвета/вкусы товаров с сайта (public/products_data.js, поле colors)
SITE_COLORS = {}
_sp = os.path.join(ROOT, "public/products_data.js")
if os.path.exists(_sp):
    _src = open(_sp, encoding="utf-8").read()
    for _p in json.loads(_src[_src.index("["):_src.rindex("]") + 1]):
        if _p.get("colors"):
            SITE_COLORS.setdefault((_p["brand"], _p["type"]), [])
            for _c in _p["colors"]:
                if _c not in SITE_COLORS[(_p["brand"], _p["type"])]: SITE_COLORS[(_p["brand"], _p["type"])].append(_c)
TYPE_FIX = {"кондиционеры": "Кондиционер для белья"}


def type_label(typ):
    return TYPE_FIX.get(typ.lower(), typ).upper()


def slug(brand, typ):
    s = f"{brand}_{typ}".lower()
    tr = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                  ["a","b","v","g","d","e","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","h","ts","ch","sh","sch","","y","","e","yu","ya"]))
    s = "".join(tr.get(ch, ch) for ch in s)
    s = s.replace("ş", "s").replace("é", "e").replace("ö", "o")
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def fmt(n):
    return f"{n:,}".replace(",", " ")


# ---------------------------------------------------------------- brand colours
BRAND = {
    "ariel": ("#1E78C8", "#ffffff"), "persil": ("#0B3C8C", "#ffffff"), "tide": ("#F26A1B", "#ffffff"),
    "mif": ("#2BA84A", "#ffffff"), "perwoll": ("#7B3FA0", "#ffffff"), "yumoş": ("#E0569A", "#ffffff"),
    "lenor": ("#2AA7C9", "#ffffff"), "domestos": ("#1E9E5A", "#ffffff"), "fairy": ("#3BB44A", "#ffffff"),
    "comet": ("#E0392B", "#ffffff"), "clear": ("#0E6BB4", "#ffffff"), "head & shoulders": ("#2A7FD0", "#ffffff"),
    "palmolive": ("#1C8E5B", "#ffffff"), "pantene pro-v": ("#E8A317", "#1d2b25"), "dove": ("#8FB8DE", "#1d2b25"),
    "garnier fructis": ("#7CB82F", "#ffffff"), "l'oréal elseve": ("#9C27B0", "#ffffff"),
    "kerasys": ("#C2185B", "#ffffff"), "grass": ("#2E9E4F", "#ffffff"), "grass azelit": ("#D84315", "#ffffff"),
    "vernel": ("#4FA3E0", "#ffffff"), "waschingo": ("#00A3A3", "#ffffff"),
}


def brand_cols(b):
    k = b.lower()
    for key, v in BRAND.items():
        if k.startswith(key):
            return HexColor(v[0]), HexColor(v[1])
    r = random.Random(b)
    pal = ["#1565C0", "#2E7D32", "#C62828", "#6A1B9A", "#00838F", "#EF6C00", "#AD1457"]
    return HexColor(r.choice(pal)), white


def kind_of(brand, typ, rows):
    t = typ.lower(); allv = " ".join(r["volume"] + " " + r["note"] for r in rows).lower()
    if "капсул" in t: return "tub"
    if "ведро" in t: return "bucket"
    if "порошок" in t and "чист" not in t: return "bag"
    if "чистящий порошок" in t or "чистящее средство" in t and "г" in allv and "мл" not in allv: return "can"
    if "гель" in t and "чист" not in t and "унитаз" not in t: return "jug"
    if "кондиционер" in t: return "jug"
    if "шампунь" in t: return "shampoo"
    if "посуд" in t: return "dish"
    return "bottle"


# ---------------------------------------------------------------- drawing helpers
def snowflake(c, x, y, r, a=0.0, lw=0.8):
    c.saveState(); c.translate(x, y); c.rotate(a); c.setLineWidth(lw)
    for i in range(6):
        c.saveState(); c.rotate(i * 60)
        c.line(0, 0, 0, r)
        for t in (0.45, 0.72):
            c.line(0, r * t, r * 0.22, r * (t + 0.18)); c.line(0, r * t, -r * 0.22, r * (t + 0.18))
        c.restoreState()
    c.restoreState()


def snow_layer(c, seed, n=70, col=white, alpha=0.8, area=(0, 0, W, H), big=True, avoid=()):
    """avoid — список прямоугольников (x0, y0, x1, y1), где снежинок быть не должно (текст)."""
    rnd = random.Random(seed); c.saveState(); c.setFillAlpha(alpha); c.setStrokeAlpha(alpha)
    c.setFillColor(col); c.setStrokeColor(col)
    x0, y0, x1, y1 = area
    for _ in range(n):
        x = rnd.uniform(x0, x1); y = rnd.uniform(y0, y1); r = rnd.choice([1, 1.3, 1.8, 2.4])
        flake = big and rnd.random() < 0.12; fr = rnd.uniform(6, 12) if flake else r; fa = rnd.uniform(0, 60)
        if any(ax0 - fr - 3 < x < ax1 + fr + 3 and ay0 - fr - 3 < y < ay1 + fr + 3 for ax0, ay0, ax1, ay1 in avoid):
            continue
        if flake:
            snowflake(c, x, y, fr, fa)
        else:
            c.circle(x, y, r, stroke=0, fill=1)
    c.restoreState()


def star(c, x, y, r, col, pts=5, inner=0.45, a=90):
    p = c.beginPath()
    for i in range(pts * 2):
        rr = r if i % 2 == 0 else r * inner
        ang = math.radians(a + i * 180 / pts)
        px, py = x + rr * math.cos(ang), y + rr * math.sin(ang)
        (p.moveTo if i == 0 else p.lineTo)(px, py)
    p.close(); c.setFillColor(col); c.drawPath(p, stroke=0, fill=1)


def lights(c, y0, amp=10, n=22, seed=3, x0=0, x1=None, drop=True):
    x1 = x1 or W
    cols = [RED, GOLD, HexColor("#2fa36b"), HexColor("#3b8ee0"), HexColor("#f08a24")]
    pts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        y = y0 - amp * math.sin(i / n * math.pi * 6) * 0.5 - (amp if i % 2 else 0) * 0.0
        pts.append((x, y - amp * abs(math.sin(i * math.pi / 1.0)) * 0.0))
    # wire (sagging arcs)
    c.saveState(); c.setStrokeColor(HexColor("#1f2d27")); c.setLineWidth(1.1)
    p = c.beginPath(); p.moveTo(x0, y0)
    seg = (x1 - x0) / 6
    for k in range(6):
        sx = x0 + k * seg
        p.curveTo(sx + seg * .25, y0 - amp * 1.6, sx + seg * .75, y0 - amp * 1.6, sx + seg, y0)
    c.drawPath(p, stroke=1, fill=0); c.restoreState()
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        k = int(min(5, (x - x0) / seg)); t = ((x - x0) - k * seg) / seg
        sag = 3 * t * (1 - t) ** 2 * 1.6 * amp * 0 + amp * 1.6 * 3 * t * (1 - t) * 0.5 * 1.33
        y = y0 - sag
        col = cols[i % len(cols)]
        c.saveState(); c.setFillColor(Color(col.red, col.green, col.blue, 0.18)); c.circle(x, y - 8, 9, stroke=0, fill=1)
        c.setFillColor(HexColor("#2a3a33")); c.rect(x - 1.8, y - 3.2, 3.6, 3.6, stroke=0, fill=1)
        c.setFillColor(col); c.ellipse(x - 4, y - 14, x + 4, y - 2.5, stroke=0, fill=1)
        c.setFillColor(Color(1, 1, 1, .55)); c.circle(x - 1.4, y - 6, 1.1, stroke=0, fill=1)
        c.restoreState()


def tree(c, cx, base, h, w, seed=1):
    rnd = random.Random(seed)
    c.setFillColor(HexColor("#5a3a22")); c.rect(cx - w * .06, base - h * .06, w * .12, h * .08, stroke=0, fill=1)
    layers = 4
    for i in range(layers):
        lw = w * (1 - i * 0.2); ly = base + h * (0.04 + i * 0.22); lh = h * 0.34
        c.setFillColor(HexColor(["#1c7a52", "#17694a", "#125a3f", "#0e4a34"][i]))
        p = c.beginPath(); p.moveTo(cx, ly + lh); p.lineTo(cx - lw / 2, ly); p.lineTo(cx + lw / 2, ly); p.close()
        c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(Color(1, 1, 1, .9))   # snow on branches
        p = c.beginPath(); p.moveTo(cx - lw / 2, ly); p.curveTo(cx - lw * .3, ly + 5, cx - lw * .15, ly - 3, cx, ly + 3)
        p.curveTo(cx + lw * .15, ly - 3, cx + lw * .3, ly + 5, cx + lw / 2, ly); p.lineTo(cx + lw / 2, ly - 3); p.lineTo(cx - lw / 2, ly - 3); p.close()
        c.drawPath(p, stroke=0, fill=1)
        for _ in range(4 + i):
            t = rnd.uniform(0.15, .85); s = rnd.uniform(-.38, .38) * (1 - t * .8)
            bx = cx + s * lw; by = ly + lh * t * .8 + 6
            c.setFillColor(rnd.choice([RED, GOLD, HexColor("#4aa3ff"), white])); c.circle(bx, by, 3.3, stroke=0, fill=1)
    star(c, cx, base + h * 0.98, w * .09, GOLD2, inner=.42)


def santa_hat(c, x, y, w, tilt=-8):
    """Колпак Деда Мороза; (x,y) — центр основания."""
    c.saveState(); c.translate(x, y); c.rotate(tilt)
    c.setFillColor(RED)
    p = c.beginPath(); p.moveTo(-w / 2, 0); p.curveTo(-w * .45, w * .55, -w * .05, w * .85, w * .35, w * .6)
    p.curveTo(w * .5, w * .45, w * .5, w * .15, w / 2, 0); p.close(); c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(RED2)
    p = c.beginPath(); p.moveTo(w * .2, w * .05); p.curveTo(w * .35, w * .3, w * .38, w * .5, w * .35, w * .6)
    p.curveTo(w * .5, w * .45, w * .5, w * .15, w / 2, 0); p.close(); c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(white); c.roundRect(-w * .56, -w * .1, w * 1.12, w * .2, w * .1, stroke=0, fill=1)
    c.setFillColor(HexColor("#e9eef2")); c.roundRect(-w * .56, -w * .1, w * 1.12, w * .07, w * .035, stroke=0, fill=1)
    c.circle(w * .37, w * .62, w * .12, stroke=0, fill=0)
    c.setFillColor(white); c.circle(w * .37, w * .62, w * .12, stroke=0, fill=1)
    c.restoreState()


def bow(c, x, y, s, col=RED):
    c.saveState(); c.translate(x, y); c.setFillColor(col)
    for sgn in (-1, 1):
        p = c.beginPath(); p.moveTo(0, 0); p.curveTo(sgn * s * 1.1, s * .9, sgn * s * 1.3, -s * .6, 0, 0); c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(RED2); c.circle(0, 0, s * .22, stroke=0, fill=1); c.restoreState()


def holly(c, x, y, s):
    c.saveState(); c.translate(x, y)
    c.setFillColor(HexColor("#1f8a4f"))
    for a in (-35, 35):
        c.saveState(); c.rotate(a); c.ellipse(0, -s * .22, s, s * .22, stroke=0, fill=1); c.restoreState()
    c.setFillColor(RED)
    for dx, dy in ((0, 0), (s * .3, -s * .2), (-s * .1, -s * .3)):
        c.circle(dx, dy, s * .17, stroke=0, fill=1)
    c.restoreState()


def label(c, x, y, w, h, brand, col, txtcol, size=None):
    c.setFillColor(col); c.roundRect(x, y, w, h, 3, stroke=0, fill=1)
    c.setFillColor(Color(1, 1, 1, .16)); c.rect(x, y + h * .5, w, h * .5, stroke=0, fill=1)
    txt = brand.split("(")[0].strip().upper()
    fs = size or min(h * .5, 15)
    while pdfmetrics.stringWidth(txt, "FB", fs) > w - 8 and fs > 5: fs -= .5
    c.setFillColor(txtcol); c.setFont("FB", fs); c.drawCentredString(x + w / 2, y + h / 2 - fs * .33, txt)


def shadow(c, cx, y, w):
    c.saveState()
    for i, a in enumerate((.05, .07, .09)):
        c.setFillColor(Color(0, 0, 0, a)); c.ellipse(cx - w / 2 + i * w * .05, y - 4 + i, cx + w / 2 - i * w * .05, y + 5 - i, stroke=0, fill=1)
    c.restoreState()


def draw_vector(c, kind, cx, y, h, brand, rows):
    """Рисуем упаковку в центре cx, от низа y, высотой h."""
    col, tcol = brand_cols(brand)
    dark = Color(col.red * .7, col.green * .7, col.blue * .7)
    shadow(c, cx, y, h * .9)
    if kind == "bag":
        w = h * .72; x = cx - w / 2
        c.setFillColor(col); c.roundRect(x, y, w, h * .92, 7, stroke=0, fill=1)
        c.setFillColor(dark); c.rect(x, y + h * .92 - 6, w, 6, stroke=0, fill=1)
        for i in range(8): c.setFillColor(Color(1, 1, 1, .5)); c.rect(x + 4 + i * (w - 8) / 8, y + h * .92 - 6, 2, 6, stroke=0, fill=1)
        c.setFillColor(Color(1, 1, 1, .12)); c.rect(x + w * .08, y + 4, w * .14, h * .8, stroke=0, fill=1)
        label(c, x + 5, y + h * .5, w - 10, h * .22, brand, white, col)
        c.setFillColor(white); c.circle(cx, y + h * .3, h * .1, stroke=0, fill=1)
        c.setFillColor(col); star(c, cx, y + h * .3, h * .07, col, 6, .5)
        return y + h * .92, cx - w * .12
    if kind == "bucket":
        w = h * .9; x = cx - w / 2; bh = h * .8
        c.setStrokeColor(HexColor("#888")); c.setLineWidth(1.6); c.setFillAlpha(0)
        c.arc(x + w * .05, y + bh - 12, x + w * .95, y + bh + h * .22, 0, 180)
        c.setFillColor(col)
        p = c.beginPath(); p.moveTo(x, y + bh); p.lineTo(x + w * .08, y); p.lineTo(x + w * .92, y); p.lineTo(x + w, y + bh); p.close()
        c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(dark); c.roundRect(x - 2, y + bh - 8, w + 4, 11, 3, stroke=0, fill=1)
        label(c, x + w * .12, y + bh * .35, w * .76, bh * .3, brand, white, col)
        return y + bh + 3, cx - w * .2
    if kind == "tub":
        w = h * .85; x = cx - w / 2; bh = h * .8
        c.setFillColor(col); c.roundRect(x, y, w, bh, 8, stroke=0, fill=1)
        c.setFillColor(white); c.roundRect(x - 2, y + bh - 2, w + 4, h * .14, 5, stroke=0, fill=1)
        c.setFillColor(Color(0, 0, 0, .06)); c.rect(x - 2, y + bh - 2, w + 4, 4, stroke=0, fill=1)
        label(c, x + 6, y + bh * .38, w - 12, bh * .28, brand, white, col)
        for i, cc in enumerate(["#ff8fb1", "#7ec8ff", "#ffe27a"]):
            c.setFillColor(HexColor(cc)); c.circle(x + w * (.28 + i * .22), y + bh * .22, 6, stroke=0, fill=1)
        return y + bh + h * .12, cx - w * .2
    if kind == "can":
        w = h * .62; x = cx - w / 2; bh = h * .85
        c.setFillColor(col); c.roundRect(x, y, w, bh, 5, stroke=0, fill=1)
        c.setFillColor(HexColor("#d8dde2")); c.roundRect(x + 2, y + bh - 2, w - 4, h * .1, 3, stroke=0, fill=1)
        c.setFillColor(white); c.circle(cx + w * .12, y + bh + h * .05, 2, stroke=0, fill=1)
        label(c, x + 3, y + bh * .38, w - 6, bh * .3, brand, white, col)
        c.setFillColor(Color(1, 1, 1, .14)); c.rect(x + 4, y + 4, w * .13, bh - 10, stroke=0, fill=1)
        return y + bh + h * .1, cx - w * .1
    # bottles
    if kind in ("jug",):
        w = h * .62; x = cx - w / 2; bh = h * .8
        c.setFillColor(col)
        p = c.beginPath(); p.moveTo(x + w * .12, y); p.lineTo(x + w * .88, y); p.curveTo(x + w * 1.02, y, x + w * 1.02, y + bh * .9, x + w * .84, y + bh)
        p.lineTo(x + w * .16, y + bh); p.curveTo(x - w * .02, y + bh * .9, x - w * .02, y, x + w * .12, y); p.close()
        c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(white); c.roundRect(cx - w * .2, y + bh, w * .4, h * .12, 3, stroke=0, fill=1)
        c.setFillColor(dark); c.roundRect(cx - w * .25, y + bh + h * .08, w * .5, h * .08, 3, stroke=0, fill=1)
        c.setStrokeColor(dark); c.setLineWidth(3); c.line(x + w * .02, y + bh * .62, x + w * .02, y + bh * .8)
        label(c, x + w * .1, y + bh * .3, w * .8, bh * .34, brand, white, col)
        c.setFillColor(Color(1, 1, 1, .15)); c.rect(x + w * .08, y + 5, w * .1, bh * .8, stroke=0, fill=1)
        return y + bh + h * .16, cx - w * .15
    if kind == "shampoo":
        w = h * .46; x = cx - w / 2; bh = h * .86
        c.setFillColor(col)
        p = c.beginPath(); p.moveTo(x, y + 6); p.curveTo(x, y - 1, x + w, y - 1, x + w, y + 6); p.lineTo(x + w, y + bh * .78)
        p.curveTo(x + w, y + bh * .9, x + w * .66, y + bh * .92, x + w * .66, y + bh); p.lineTo(x + w * .34, y + bh)
        p.curveTo(x + w * .34, y + bh * .92, x, y + bh * .9, x, y + bh * .78); p.close(); c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(white); c.roundRect(cx - w * .2, y + bh, w * .4, h * .08, 2, stroke=0, fill=1)
        c.setFillColor(dark); c.roundRect(cx - w * .26, y + bh + h * .05, w * .52, h * .07, 3, stroke=0, fill=1)
        label(c, x + 3, y + bh * .32, w - 6, bh * .34, brand, white, col, size=8)
        c.setFillColor(Color(1, 1, 1, .17)); c.rect(x + 4, y + 8, w * .12, bh * .7, stroke=0, fill=1)
        return y + bh + h * .12, cx - w * .1
    # generic spray / dish / toilet bottle
    w = h * .5; x = cx - w / 2; bh = h * .74
    c.setFillColor(col)
    p = c.beginPath(); p.moveTo(x + 3, y); p.lineTo(x + w - 3, y); p.lineTo(x + w, y + bh * .62); p.curveTo(x + w, y + bh * .85, x + w * .7, y + bh * .85, x + w * .66, y + bh)
    p.lineTo(x + w * .34, y + bh); p.curveTo(x + w * .3, y + bh * .85, x, y + bh * .85, x, y + bh * .62); p.close(); c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(white); c.roundRect(cx - w * .16, y + bh, w * .32, h * .08, 2, stroke=0, fill=1)
    c.setFillColor(dark); c.roundRect(cx - w * .2, y + bh + h * .06, w * .4, h * .1, 3, stroke=0, fill=1)
    label(c, x + 3, y + bh * .22, w - 6, bh * .34, brand, white, col, size=8)
    c.setFillColor(Color(1, 1, 1, .15)); c.rect(x + 4, y + 6, w * .12, bh * .55, stroke=0, fill=1)
    return y + bh + h * .16, cx - w * .1


# ---------------------------------------------------------------- photo pipeline (white bg -> cut-out)
def cutout(path):
    im = Image.open(path).convert("RGBA")
    if im.getextrema()[3][0] < 10:  # фон уже вырезан (есть прозрачность) — только обрезаем
        return im.crop(im.getbbox())
    px = im.load(); w, h = im.size
    mask = Image.new("L", (w, h), 0); md = mask.load()
    seen = bytearray(w * h); stack = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h or seen[y * w + x]: continue
        seen[y * w + x] = 1; r, g, b, a = px[x, y]
        if a < 10 or (r > 236 and g > 236 and b > 236):
            md[x, y] = 255; stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    mask = mask.filter(ImageFilter.GaussianBlur(1.0))
    alpha = Image.eval(mask, lambda v: 255 - v)
    im.putalpha(alpha)
    return im.crop(im.getbbox())


def find_photo(sl):
    for ext in ("png", "jpg", "jpeg", "webp"):  # png = уже вырезан/прозрачный; jpg = рисуем как есть
        p = os.path.join(PHOTO_DIR, f"{sl}.{ext}")
        if os.path.exists(p): return p
    return None


# ---------------------------------------------------------------- page chrome
page_no = [0]


def bg(c, dark=False):
    c.setFillColor(GREEN if dark else CREAM); c.rect(0, 0, W, H, stroke=0, fill=1)


def footer(c, n):
    c.saveState(); c.setFillColor(GREEN); c.rect(0, 0, W, 26, stroke=0, fill=1)
    c.setFillColor(GOLD); c.rect(0, 26, W, 1.6, stroke=0, fill=1)
    c.setFont("F", 8); c.setFillColor(GOLD2)
    c.drawString(30, 9, "ASORTI  •  Новогодний каталог 2027")
    c.drawRightString(W - 30, 9, f"{n}")
    star(c, W / 2, 13, 5, GOLD, 5, .45)
    for dx in (-18, 18): star(c, W / 2 + dx, 13, 2.6, GOLD2, 5, .45)
    c.restoreState()


def cover(c):
    bg(c, True)
    c.saveState()
    for i, r in enumerate(range(520, 60, -70)):
        c.setFillColor(Color(1, 1, 1, .025 + .004 * i)); c.circle(W / 2, H * .46, r, stroke=0, fill=1)
    c.restoreState()
    snow_layer(c, 7, 160, alpha=.85, avoid=[(60, H - 400, W - 60, H - 220), (W / 2 - 60, H - 210, W / 2 + 60, H - 90), (40, 36, W - 40, 58)])
    lights(c, H - 22, amp=12, n=24, seed=2)
    # gold frame
    c.setStrokeColor(GOLD); c.setLineWidth(2.2); c.roundRect(24, 24, W - 48, H - 48, 14, stroke=1, fill=0)
    c.setLineWidth(.8); c.roundRect(30, 30, W - 60, H - 60, 11, stroke=1, fill=0)
    logo = os.path.join(ROOT, "public/logo_transparent.png")
    c.setFillColor(white); c.circle(W / 2, H - 150, 52, stroke=0, fill=1)
    c.setStrokeColor(GOLD); c.setLineWidth(2.5); c.circle(W / 2, H - 150, 52, stroke=1, fill=0)
    c.drawImage(ImageReader(logo), W / 2 - 38, H - 150 - 38, 76, 76, mask="auto", preserveAspectRatio=True)
    c.setFillColor(GOLD2); c.setFont("FS", 14); c.drawCentredString(W / 2, H - 232, "A S O R T I")
    c.setFillColor(white); c.setFont("FS", 44); c.drawCentredString(W / 2, H - 290, "НОВОГОДНИЙ")
    c.setFillColor(GOLD); c.setFont("FS", 56); c.drawCentredString(W / 2, H - 350, "КАТАЛОГ")
    c.setFillColor(GOLD2); c.setFont("F", 13)
    c.drawCentredString(W / 2, H - 382, "Бытовая химия  •  Порошки  •  Гели  •  Шампуни")
    c.setStrokeColor(GOLD); c.setLineWidth(1); c.line(W / 2 - 110, H - 396, W / 2 + 110, H - 396)
    star(c, W / 2, H - 396, 6, GOLD, 5, .45)
    tree(c, W / 2, 120, 250, 190)
    tree(c, W / 2 - 190, 105, 150, 115, 2); tree(c, W / 2 + 190, 105, 150, 115, 3)
    # gifts
    for gx, gw, gh, col, rb in ((W / 2 - 95, 54, 40, RED, GOLD), (W / 2 + 45, 62, 46, HexColor("#2f6fb5"), GOLD2), (W / 2 - 25, 40, 30, GOLD, RED)):
        c.setFillColor(col); c.rect(gx, 62, gw, gh, stroke=0, fill=1)
        c.setFillColor(rb); c.rect(gx + gw / 2 - 4, 62, 8, gh, stroke=0, fill=1); c.rect(gx, 62 + gh / 2 - 4, gw, 8, stroke=0, fill=1)
        bow(c, gx + gw / 2, 62 + gh + 3, 9, rb)
    c.setFillColor(white); c.rect(40, 40, W - 80, 14, stroke=0, fill=1)
    c.setFillColor(Color(1, 1, 1, .95)); p = c.beginPath(); p.moveTo(40, 54)
    for i in range(0, 41): x = 40 + (W - 80) * i / 40; p.lineTo(x, 54 + 6 * math.sin(i * .9) + 3)
    p.lineTo(W - 40, 54); p.close(); c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(GREEN); c.setFont("FB", 10); c.drawCentredString(W / 2, 44, "С Новым годом! • Yangi yil bilan!")
    c.showPage()


def contents(c, entries):
    bg(c); footer(c, 2)
    c.setFillColor(GREEN); c.rect(0, H - 120, W, 120, stroke=0, fill=1)
    c.setFillColor(GOLD); c.rect(0, H - 122, W, 3, stroke=0, fill=1)
    snow_layer(c, 11, 50, area=(0, H - 120, W, H), alpha=.7)
    lights(c, H - 10, amp=8, n=26)
    c.setFillColor(white); c.setFont("FS", 30); c.drawString(40, H - 78, "Содержание")
    c.setFillColor(GOLD2); c.setFont("F", 11); c.drawString(42, H - 98, "Наш ассортимент к новогодним праздникам")
    y = H - 175
    for i, (title, blurb, pg, cnt, nvar) in enumerate(entries):
        c.setFillColor(white); c.setStrokeColor(GOLD); c.setLineWidth(1)
        c.roundRect(40, y - 50, W - 80, 62, 8, stroke=1, fill=1)
        c.setFillColor(RED if i % 2 == 0 else GREEN); c.circle(75, y - 19, 20, stroke=0, fill=1)
        c.setFillColor(white); c.setFont("FB", 17); c.drawCentredString(75, y - 25, str(i + 1))
        c.setFillColor(INK); c.setFont("FB", 14); c.drawString(108, y - 12, title)
        c.setFillColor(HexColor("#6a756f")); c.setFont("F", 9.5); c.drawString(108, y - 29, f"{blurb}")
        c.setFont("F", 8.5); c.drawString(108, y - 41, f"{cnt} брендов  •  {nvar} позиций")
        c.setFillColor(GOLD); c.setFont("FB", 16); c.drawRightString(W - 58, y - 24, f"стр. {pg}")
        y -= 80
    tree(c, W - 85, 50, 90, 60, 5); holly(c, 70, 52, 22)
    c.showPage()


def section_header(c, title, blurb, idx):
    c.setFillColor(RED); c.rect(0, H - 96, W, 96, stroke=0, fill=1)
    c.setFillColor(RED2); c.rect(0, H - 96, W, 8, stroke=0, fill=1)
    c.setFillColor(GOLD); c.rect(0, H - 99, W, 3, stroke=0, fill=1)
    snow_layer(c, 100 + idx, 40, area=(0, H - 96, W, H), alpha=.6, avoid=[(28, H - 82, W - 80, H - 36), (W - 80, H - 82, W - 20, H - 28)])
    lights(c, H - 8, amp=7, n=26, seed=idx)
    c.setFillColor(white); fs = 19
    while pdfmetrics.stringWidth(title, "FS", fs) > W - 130 and fs > 11: fs -= .5
    c.setFont("FS", fs); c.drawString(34, H - 58, title)
    c.setFillColor(GOLD2); c.setFont("F", 10.5); c.drawString(35, H - 76, blurb)
    star(c, W - 50, H - 55, 22, GOLD, 5, .45); star(c, W - 50, H - 55, 12, GOLD2, 5, .45)


def section_band(c, ytop, cat, idx):
    """Заголовок раздела: один раз в начале раздела, дальше только карточки."""
    h = 40; y = ytop - h
    c.setFillColor(RED); c.roundRect(MARGIN, y, W - 2 * MARGIN, h, 10, stroke=0, fill=1)
    c.setFillColor(GOLD); c.rect(MARGIN + 10, y, W - 2 * MARGIN - 20, 2.4, stroke=0, fill=1)
    title = CAT_TITLE.get(cat, cat)
    c.setFillColor(white); c.setFont("FS", 21); c.drawString(MARGIN + 16, y + 13, title)
    tw = pdfmetrics.stringWidth(title, "FS", 21)
    bl = CAT_BLURB.get(cat, ""); room = W - 2 * MARGIN - 30 - tw - 50
    while bl and pdfmetrics.stringWidth(bl, "F", 10) > room: bl = bl[:-2].rstrip() + "…" if len(bl) > 3 else ""
    c.setFillColor(GOLD2); c.setFont("F", 10); c.drawString(MARGIN + 30 + tw, y + 15, bl)
    star(c, W - MARGIN - 22, y + h / 2, 12, GOLD, 5, .45); star(c, W - MARGIN - 22, y + h / 2, 6, GOLD2, 5, .45)


# ---------------------------------------------------------------- cards
MARGIN = 28; GAP = 14
COL_W = (W - 2 * MARGIN - GAP) / 2
TOP = H - 46; BOTTOM = 44
ROW_H = 14; HEAD_H = 46; IMG_H = 100


DESC_FS = 7.6; DESC_LH = 10


def wrap(text, font, fs, width):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(t, font, fs) <= width or not cur: cur = t
        else: out.append(cur); cur = w
    if cur: out.append(cur)
    return out


def note_fits(r):
    note = r["note"].strip()
    if not note: return True
    nw = pdfmetrics.stringWidth(r["volume"], "FB", 9.5)
    return pdfmetrics.stringWidth(note, "F", 7.2) <= COL_W - 32 - nw - 66


def desc_lines(brand, typ, rows):
    """Строки описания под названием: цвет упаковки и длинные пометки, не влезающие в строку таблицы."""
    d = DESC.get(slug(brand, typ), {}); parts = []
    if (brand, typ) in SITE_COLORS: parts.append(("Цвета: ", ", ".join(SITE_COLORS[(brand, typ)])))
    elif d.get("color"): parts.append(("Цвет упаковки: ", d["color"]))
    if d.get("text"): parts.append(("", d["text"]))
    for r in rows:
        if not note_fits(r): parts.append((r["volume"] + ": ", r["note"].strip()))
    lines = []
    for lab, txt in parts:
        for i, ln in enumerate(wrap(lab + txt, "F", DESC_FS, COL_W - 28)):
            lines.append((lab if i == 0 else "", ln[len(lab):] if i == 0 else ln))
    return lines


def desc_h(dl):
    return len(dl) * DESC_LH + (8 if dl else 0)


def card_height(rows, brand="", typ=""):
    return IMG_H + HEAD_H + 22 + len(rows) * ROW_H + 12 + desc_h(desc_lines(brand, typ, rows))


def draw_card(c, x, ytop, brand, typ, rows, idx, h=None, desc_hh=None):
    """h — высота карточки (по ряду), desc_hh — высота под описание (по ряду), чтобы таблицы стояли на одном уровне."""
    dl = desc_lines(brand, typ, rows)
    h = h or card_height(rows, brand, typ); y = ytop - h
    desc_hh = desc_h(dl) if desc_hh is None else desc_hh
    c.saveState(); c.setFillColor(Color(0, 0, 0, .06)); c.roundRect(x + 2, y - 2.5, COL_W, h, 12, stroke=0, fill=1); c.restoreState()
    c.setFillColor(white); c.setStrokeColor(GOLD); c.setLineWidth(1.3); c.roundRect(x, y, COL_W, h, 12, stroke=1, fill=1)
    # image zone
    iy = ytop - IMG_H
    c.saveState(); p = c.beginPath(); p.roundRect(x + 4, iy, COL_W - 8, IMG_H - 4, 9); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(HexColor("#F1F7F4")); c.rect(x, iy, COL_W, IMG_H, stroke=0, fill=1)
    c.setFillColor(Color(1, 1, 1, 1)); c.circle(x + COL_W / 2, iy + IMG_H * .46, IMG_H * .46, stroke=0, fill=1)
    snow_layer(c, 500 + idx, 16, col=HexColor("#b9d4ca"), alpha=.9, area=(x, iy, x + COL_W, ytop), big=True)
    # snow drift
    c.setFillColor(white); c.setStrokeColor(HexColor("#dfe9e4")); c.setLineWidth(.5)
    p = c.beginPath(); p.moveTo(x, iy); p.lineTo(x, iy + 12)
    for i in range(0, 21): p.lineTo(x + COL_W * i / 20, iy + 11 + 3.5 * math.sin(i * .8 + idx))
    p.lineTo(x + COL_W, iy); p.close(); c.drawPath(p, stroke=0, fill=1)
    # product
    cx = x + COL_W / 2; sl = slug(brand, typ); ph = find_photo(sl)
    kind = kind_of(brand, typ, rows)
    if ph:
        raw = not ph.lower().endswith(".png")
        im = Image.open(ph).convert("RGB") if raw else cutout(ph)
        im = im.copy(); im.thumbnail((300, 300), Image.LANCZOS)   # в карточке хватает, PDF меньше
        iw, ih = im.size; sc = min((COL_W - 50) / iw, (IMG_H - 42) / ih)
        dw, dh = iw * sc, ih * sc; shadow(c, cx, iy + 14, dw * .9)
        if raw:
            c.saveState(); pp = c.beginPath(); pp.roundRect(cx - dw / 2, iy + 15, dw, dh, 4); c.clipPath(pp, stroke=0, fill=0)
            c.drawImage(ImageReader(im), cx - dw / 2, iy + 15, dw, dh); c.restoreState()
            c.setStrokeColor(HexColor("#e3e8e5")); c.setLineWidth(.6); c.roundRect(cx - dw / 2, iy + 15, dw, dh, 4, stroke=1, fill=0)
        else:
            c.drawImage(ImageReader(im), cx - dw / 2, iy + 15, dw, dh, mask="auto")
        hat_y, hat_x = iy + 15 + dh - 2, cx - dw * .12; hw = min(dw * .5, 44)
    else:
        top, hx = draw_vector(c, kind, cx, iy + 15, IMG_H - 46, brand, rows)
        hat_y, hat_x = top - 1, hx; hw = 34
    # santa_hat(c, hat_x, hat_y, hw, tilt=-10)  # колпаки отключены по просьбе
    holly(c, x + 20, iy + 18, 13); star(c, x + COL_W - 22, iy + IMG_H - 20, 7, GOLD, 5, .45)
    snowflake(c, x + 22, iy + IMG_H - 24, 8, 10); c.setStrokeColor(HexColor("#a9c9bd")); snowflake(c, x + COL_W - 40, iy + 48, 6, 20)
    c.restoreState()
    # title
    ty = iy - 6
    c.setFillColor(GREEN)
    name = brand
    fs = 15
    while pdfmetrics.stringWidth(name, "FB", fs) > COL_W - 28 and fs > 9: fs -= .5
    c.setFont("FB", fs); c.drawString(x + 14, ty - 14, name)
    c.setFillColor(RED); c.setFont("F", 9); c.drawString(x + 14, ty - 28, type_label(typ))
    # description
    dy = ty - 41
    for lab, txt in dl:
        c.setFont("FB", DESC_FS); c.setFillColor(GREEN2); c.drawString(x + 14, dy, lab)
        c.setFont("F", DESC_FS); c.setFillColor(HexColor("#4a5650")); c.drawString(x + 14 + pdfmetrics.stringWidth(lab, "FB", DESC_FS), dy, txt)
        dy -= DESC_LH
    # rows
    ry = ty - HEAD_H + 4 - desc_hh
    c.setFillColor(GREEN); c.roundRect(x + 10, ry - 4, COL_W - 20, 16, 4, stroke=0, fill=1)
    c.setFillColor(GOLD2); c.setFont("FB", 8)
    c.drawString(x + 16, ry + 1, "ВЕС / ОБЪЁМ"); c.drawRightString(x + COL_W - 16, ry + 1, "ЦЕНА, СУМ")
    yy = ry - 4
    for i, r in enumerate(rows):
        yy -= ROW_H
        if i % 2 == 0:
            c.setFillColor(HexColor("#FBF3DD")); c.rect(x + 10, yy - 3.5, COL_W - 20, ROW_H, stroke=0, fill=1)
        label_txt = r["volume"]
        note = r["note"].strip()
        c.setFillColor(INK); c.setFont("FB", 9.5); c.drawString(x + 16, yy + 1, label_txt)
        if note and note_fits(r):
            nw = pdfmetrics.stringWidth(label_txt, "FB", 9.5)
            avail = COL_W - 32 - nw - 66
            n = note
            while pdfmetrics.stringWidth(n, "F", 7.2) > avail and len(n) > 6: n = n[:-2]
            if n != note: n = n.rstrip() + "…"
            c.setFillColor(HexColor("#6a756f")); c.setFont("F", 7.2); c.drawString(x + 16 + nw + 6, yy + 1.2, n)
        c.setFillColor(RED); c.setFont("FB", 10.5); c.drawRightString(x + COL_W - 16, yy + .5, fmt(r["price"]))
    return h


# ---------------------------------------------------------------- build
def row_h(row):
    """Высота ряда карточек (с отступом) и общая высота блока описания."""
    rdh = max(desc_h(desc_lines(b, t, rows)) for b, t, rows, _ in row)
    return max(IMG_H + HEAD_H + 22 + len(rows) * ROW_H + 12 + rdh for _, _, rows, _ in row) + 12, rdh


# ---------------------------------------------------------------- атмосферные страницы
_IMG = {}


def prod_img(sl):
    """Вырезанное фото товара (только PNG с прозрачным/белым фоном) или None."""
    if sl not in _IMG:
        pth = os.path.join(PHOTO_DIR, sl + ".png")
        _IMG[sl] = cutout(pth) if os.path.exists(pth) else None
        if _IMG[sl] is not None and max(_IMG[sl].size) > 1000: _IMG[sl].thumbnail((1000, 1000), Image.LANCZOS)
    return _IMG[sl]


def put(c, sl, cx, y, h, flip=False, max_w=None):
    """Ставит товар: центр по x, низ на y, высота h. Возвращает (ширина, верх)."""
    im = prod_img(sl)
    if im is None: return 0, y
    im = im.copy(); im.thumbnail((300, 300), Image.LANCZOS)
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    w = im.width * h / im.height
    if max_w and w > max_w: h = h * max_w / w; w = max_w
    c.saveState(); c.setFillColor(Color(0, 0, 0, .18)); c.ellipse(cx - w * .45, y - 4, cx + w * .45, y + 4, stroke=0, fill=1); c.restoreState()
    c.drawImage(ImageReader(im), cx - w / 2, y, w, h, mask="auto")
    return w, y + h


def antlers(c, cx, top, s):
    c.saveState(); c.setStrokeColor(HexColor("#7a4a26")); c.setLineCap(1)
    for d in (-1, 1):
        c.setLineWidth(s * .09)
        p = c.beginPath(); bx = cx + d * s * .18; p.moveTo(bx, top - s * .05)
        p.curveTo(bx + d * s * .05, top + s * .45, bx + d * s * .35, top + s * .6, bx + d * s * .55, top + s * .95)
        c.drawPath(p, stroke=1, fill=0)
        c.setLineWidth(s * .07)
        for t, ln in ((.35, .35), (.6, .3), (.8, .22)):
            x0 = bx + d * s * (.05 + .45 * t); y0 = top + s * .7 * t
            c.line(x0, y0, x0 - d * s * .05, y0 + s * ln)
    c.restoreState()


def reindeer(c, sl, cx, y, h, nose=False):
    w, top = put(c, sl, cx, y, h)
    if not w: return None
    antlers(c, cx, top - 2, min(w, 60))
    # упряжь: красный ремень с бубенцом
    by = y + h * .38
    c.setFillColor(RED); c.roundRect(cx - w * .55, by - 4, w * 1.1, 8, 3, stroke=0, fill=1)
    c.setFillColor(GOLD); c.circle(cx, by - 7, 4.5, stroke=0, fill=1)
    c.setFillColor(HexColor("#7a5a10")); c.circle(cx, by - 8.5, 1.2, stroke=0, fill=1)
    if nose:
        c.setFillColor(Color(1, .1, .1, .25)); c.circle(cx - w * .5, top - h * .18, 11, stroke=0, fill=1)
        c.setFillColor(HexColor("#ff2a2a")); c.circle(cx - w * .5, top - h * .18, 6, stroke=0, fill=1)
        c.setFillColor(Color(1, 1, 1, .7)); c.circle(cx - w * .5 - 2, top - h * .18 + 2, 1.6, stroke=0, fill=1)
    return (cx + w * .55, by)


def sleigh(c, x, y, w):
    h = w * .42
    c.saveState()
    c.setStrokeColor(GOLD); c.setLineWidth(4); c.setLineCap(1)       # полозья
    p = c.beginPath(); p.moveTo(x - w * .12, y + h * .12); p.curveTo(x - w * .2, y - 6, x - w * .02, y - 6, x + w * .1, y)
    p.lineTo(x + w * 1.02, y); p.curveTo(x + w * 1.12, y + 2, x + w * 1.1, y + h * .18, x + w * 1.02, y + h * .2)
    c.drawPath(p, stroke=1, fill=0)
    for k in (.25, .75): c.line(x + w * k, y, x + w * k, y + h * .22)
    c.setFillColor(RED); c.setStrokeColor(RED2); c.setLineWidth(1.5)       # кузов
    p = c.beginPath(); p.moveTo(x, y + h * .22); p.lineTo(x + w, y + h * .22); p.curveTo(x + w * 1.08, y + h * .6, x + w * 1.05, y + h, x + w * .92, y + h * 1.1)
    p.lineTo(x + w * .78, y + h * .62); p.lineTo(x + w * .1, y + h * .62); p.curveTo(x - w * .04, y + h * .7, x - w * .1, y + h * .5, x, y + h * .22); p.close()
    c.drawPath(p, stroke=1, fill=1)
    c.setStrokeColor(GOLD); c.setLineWidth(2)
    p = c.beginPath(); p.moveTo(x + w * .06, y + h * .3); p.curveTo(x + w * .4, y + h * .42, x + w * .6, y + h * .26, x + w * .95, y + h * .36)
    c.drawPath(p, stroke=1, fill=0)
    c.restoreState()
    return y + h * .62


def snow_ground(c, y, col=white):
    c.setFillColor(col); p = c.beginPath(); p.moveTo(0, 0); p.lineTo(0, y)
    for i in range(0, 41): p.lineTo(W * i / 40, y + 10 * math.sin(i * .5) + 6 * math.sin(i * 1.7))
    p.lineTo(W, 0); p.close(); c.drawPath(p, stroke=0, fill=1)


def scene_title(c, title, sub, y, dark=True):
    c.setFillColor(GOLD if dark else RED); c.setFont("FS", 30); c.drawCentredString(W / 2, y, title)
    c.setFillColor(GOLD2 if dark else GREEN); c.setFont("F", 12.5); c.drawCentredString(W / 2, y - 24, sub)


def scene_sleigh(c, n):
    """Упряжка: товары-олени тащат сани, в санях «Дед Мороз» из ведра и мешок подарков."""
    c.setFillColor(HexColor("#0b2a40")); c.rect(0, 0, W, H, stroke=0, fill=1)
    for i in range(8):
        c.setFillColor(Color(.07 + i * .012, .2 + i * .02, .3 + i * .015, 1)); c.rect(0, H * (1 - (i + 1) / 8 * .6), W, H * .6 / 8 + 1, stroke=0, fill=1)
    c.setFillColor(HexColor("#fff4c9")); c.circle(W - 95, H - 245, 40, stroke=0, fill=1)
    c.setFillColor(Color(1, 1, 1, .08)); c.circle(W - 95, H - 245, 62, stroke=0, fill=1)
    rnd = random.Random(5)
    for _ in range(70): star(c, rnd.uniform(20, W - 20), rnd.uniform(H * .45, H - 20), rnd.uniform(1, 3), Color(1, 1, .9, rnd.uniform(.5, 1)), 4, .4)
    snow_layer(c, 61, 60, alpha=.7, avoid=[(60, H - 150, W - 60, H - 60)])
    lights(c, H - 6, amp=6, n=26, seed=4)
    scene_title(c, "Новогодняя упряжка", "Чистота мчится к вам на праздники!", H - 95)
    # холмы, ёлки, земля
    c.setFillColor(HexColor("#d9e9f2")); p = c.beginPath(); p.moveTo(0, 300); p.curveTo(W * .3, 380, W * .6, 300, W, 360); p.lineTo(W, 0); p.lineTo(0, 0); p.close(); c.drawPath(p, stroke=0, fill=1)
    for tx, th in ((40, 120), (90, 90), (W - 60, 130), (W - 120, 95)): tree(c, tx, 330 if tx < W / 2 else 345, th, th * .72, int(tx))
    snow_ground(c, 250)
    # сани с Дедом Морозом-ведром
    sx, sw, gy = 318, 215, 165
    seat = sleigh(c, sx, gy, sw)
    put(c, "ariel_poroshok", sx + sw * .8, seat - 12, 82, max_w=70)   # подарки сзади
    bw, btop = put(c, "tide_vedro", sx + sw * .4, seat - 14, 100)       # «Дед Мороз»
    if bw:
        santa_hat(c, sx + sw * .4 - 4, btop - 8, bw * .9, tilt=-12)
    sleigh(c, sx, gy, sw)   # передний борт поверх
    for gx, gw2, col in ((sx + sw * .58, 26, GOLD), (sx + sw * .12, 22, HexColor("#2f6fb5"))):
        c.setFillColor(col); c.rect(gx, seat - 6, gw2, gw2 * .8, stroke=0, fill=1); bow(c, gx + gw2 / 2, seat - 6 + gw2 * .8 + 2, 6, RED)
    # олени-товары
    deer = [("fairy_sredstvo_dlya_mytya_posudy", 48, True), ("domestos_chistyaschiy_gel", 135, False), ("ariel_gel", 228, False)]
    pts = []
    for i, (sl, dx, nose) in enumerate(deer):
        r = reindeer(c, sl, dx + 20, gy + 8 + (i % 2) * 6, 125, nose)
        if r: pts.append(r)
    c.setStrokeColor(GOLD); c.setLineWidth(1.6)
    for (hx, hy) in pts: c.line(hx, hy, sx - 4, gy + 40)
    # подпись
    c.setFillColor(GREEN); c.setFont("FB", 12.5)
    c.drawCentredString(W / 2, 85, "Fairy, Domestos и Ariel уже везут подарки — а Tide за главного!")
    c.setFillColor(INK); c.setFont("F", 10.5)
    c.drawCentredString(W / 2, 66, "Всё для праздничной уборки — в одном каталоге Asorti")
    footer(c, n); c.showPage()


def scene_tree(c, n):
    """Ёлка, собранная из шампуней, подарки-порошки под ней."""
    bg(c); snow_layer(c, 77, 50, col=HexColor("#cfe0d8"), alpha=.9, avoid=[(60, H - 140, W - 60, H - 50)])
    lights(c, H - 6, amp=6, n=26, seed=6)
    scene_title(c, "Ёлка чистоты", "Собрали из любимых шампуней — а под ней подарки для всей семьи", H - 90, dark=False)
    rows = [["head_shoulders_shampun", "palmolive_shampun", "clear_shampun", "garnier_fructis_shampun", "pantene_pro_v_shampun"],
            ["dove_shampun", "l_oreal_elseve_shampun", "waschingo_shampun", "kerasys_shampun"],
            ["vernel_konditsionery", "palmolive_shampun", "garnier_fructis_shampun"],
            ["clear_shampun", "dove_shampun"],
            ["pantene_pro_v_shampun"]]
    base = 250; bh = 90; step = 82; slot = 72
    tops = []
    for ri, row in enumerate(rows):
        y = base + ri * step; x0 = W / 2 - (len(row) - 1) * slot / 2
        for k, sl in enumerate(row):
            _, t = put(c, sl, x0 + k * slot, y, bh - ri * 4, max_w=slot - 6); tops.append(t)
        # гирлянда по ряду
        c.setStrokeColor(GOLD); c.setLineWidth(1.4)
        p = c.beginPath(); xa = x0 - slot * .45; xb = x0 + (len(row) - 1) * slot + slot * .45; p.moveTo(xa, y + 40)
        p.curveTo(xa + (xb - xa) * .3, y + 22, xa + (xb - xa) * .7, y + 22, xb, y + 40); c.drawPath(p, stroke=1, fill=0)
        for j in range(len(row) * 2 + 1):
            t = j / (len(row) * 2); bx = xa + (xb - xa) * t; byy = y + 40 - 18 * 4 * t * (1 - t) * .75
            c.setFillColor([RED, GOLD, HexColor("#3b8ee0"), HexColor("#2fa36b")][j % 4]); c.circle(bx, byy - 3, 3.4, stroke=0, fill=1)
    top = max(tops)
    star(c, W / 2, top + 26, 26, GOLD, 5, .45); star(c, W / 2, top + 26, 13, GOLD2, 5, .45)
    # подарки — порошки и вёдра
    c.setFillColor(white); c.ellipse(60, 120, W - 60, 230, stroke=0, fill=1)
    gifts = [("ariel_vedro", 120, 78), ("persil_poroshok", 205, 92), ("lenor_poroshok", W - 205, 92), ("yumos_poroshok", W - 120, 78)]
    for sl, gx, gh in gifts:
        put(c, sl, gx, 140, gh, max_w=90)
    for gx, gw2, col, rb in ((W / 2 - 60, 40, RED, GOLD), (W / 2 + 22, 46, HexColor("#2f6fb5"), GOLD2)):
        c.setFillColor(col); c.rect(gx, 140, gw2, gw2 * .8, stroke=0, fill=1)
        c.setFillColor(rb); c.rect(gx + gw2 / 2 - 3, 140, 6, gw2 * .8, stroke=0, fill=1); c.rect(gx, 140 + gw2 * .4 - 3, gw2, 6, stroke=0, fill=1)
        bow(c, gx + gw2 / 2, 140 + gw2 * .8 + 2, 7, rb)
    c.setFillColor(GREEN); c.setFont("FB", 12.5); c.drawCentredString(W / 2, 95, "Подарите близким чистоту и уют в новом году!")
    c.setFillColor(INK); c.setFont("F", 10.5); c.drawCentredString(W / 2, 76, "Шампуни, порошки и кондиционеры — заказывайте у менеджера Asorti")
    footer(c, n); c.showPage()


# ---------------------------------------------------------------- фото-сцены (фоны сгенерированы, товары — настоящие фото)
SCENE_DIR = os.path.join(OUT_DIR, "scenes")
PW = 1152; PH = int(PW * H / W)   # пиксели страницы


def _prod(sl):
    im = prod_img(sl)
    return None if im is None else im.copy()


def compose(bgname, y0, items, tint=None):
    """Фон + товары с тенями и отражениями. items: (slug, cx, base_y, height, reflect)."""
    bgim = Image.open(os.path.join(SCENE_DIR, bgname)).convert("RGB")
    bgim = bgim.crop((0, y0, PW, y0 + PH)).convert("RGBA")
    for sl, cx, base, hh, refl in items:
        im = _prod(sl)
        if im is None: continue
        ww = int(im.width * hh / im.height); im = im.resize((ww, hh), Image.LANCZOS)
        if tint:
            a = im.getchannel("A")
            im = Image.composite(Image.blend(im, Image.new("RGBA", im.size, tint + (255,)), .07), im, a)
        x = int(cx - ww / 2); y = int(base - hh)
        # мягкая падающая тень
        sh = Image.new("RGBA", (ww + 80, hh + 80), (0, 0, 0, 0))
        a = im.getchannel("A").point(lambda v: int(v * .45))
        sh.paste((0, 0, 0, 255), (40, 40), a); sh = sh.filter(ImageFilter.GaussianBlur(16))
        bgim.alpha_composite(sh, (x - 40 + 14, y - 40 + 10))
        # контактная тень
        ct = Image.new("RGBA", (int(ww * 1.3), 60), (0, 0, 0, 0)); d = ImageDraw.Draw(ct)
        d.ellipse((ww * .12, 18, ww * 1.18, 42), fill=(0, 0, 0, 150)); ct = ct.filter(ImageFilter.GaussianBlur(9))
        bgim.alpha_composite(ct, (int(cx - ww * .65), int(base - 30)))
        if refl:   # отражение на глянцевой поверхности
            rf = im.transpose(Image.FLIP_TOP_BOTTOM); rh = max(1, int(hh * .35))
            grad = Image.new("L", (ww, hh), 0); gd = ImageDraw.Draw(grad)
            for yy in range(rh): gd.line((0, yy, ww, yy), fill=int(75 * (1 - yy / rh)))
            rf.putalpha(ImageChops.darker(rf.getchannel("A"), grad))
            bgim.alpha_composite(rf.filter(ImageFilter.GaussianBlur(1.2)), (x, int(base) - 2))
        bgim.alpha_composite(im, (x, y))
    return bgim.convert("RGB")


def full_bleed(c, im):
    import io
    buf = io.BytesIO(); im.convert("RGB").save(buf, "JPEG", quality=86, optimize=True); buf.seek(0)
    c.drawImage(ImageReader(buf), 0, 0, W, H)


def shadow_text(c, txt, x, y, font, fs, col, centred=True, sh=.55, off=1.6):
    c.setFont(font, fs)
    c.saveState(); c.setFillColor(Color(0, 0, 0, sh)); (c.drawCentredString if centred else c.drawString)(x + off, y - off, txt); c.restoreState()
    c.setFont(font, fs); c.setFillColor(col); (c.drawCentredString if centred else c.drawString)(x, y, txt)


def top_shade(c, h, alpha=.55):
    c.saveState()
    for i in range(30):
        c.setFillColor(Color(0, 0, 0, alpha * (1 - i / 30) / 6)); c.rect(0, H - h * (i + 1) / 30, W, h * (i + 1) / 30, stroke=0, fill=1)
    c.restoreState()


def photo_cover(c):
    im = compose("bg_cover.jpg", 419, [
        ("domestos_chistyaschiy_gel", 455, 990, 400, True), ("ariel_gel", 700, 990, 430, True),
        ("fairy_sredstvo_dlya_mytya_posudy", 290, 1030, 380, True), ("vernel_konditsionery", 585, 1040, 370, True),
        ("lenor_poroshok", 870, 1035, 340, True)])
    full_bleed(c, im)
    top_shade(c, 330, .5)
    logo = os.path.join(ROOT, "public/logo_transparent.png")
    c.saveState(); c.setFillColor(Color(1, 1, 1, .92)); c.circle(W / 2, H - 92, 40, stroke=0, fill=1); c.restoreState()
    c.setStrokeColor(GOLD); c.setLineWidth(2); c.circle(W / 2, H - 92, 40, stroke=1, fill=0)
    c.drawImage(ImageReader(logo), W / 2 - 30, H - 122, 60, 60, mask="auto", preserveAspectRatio=True)
    shadow_text(c, "A S O R T I", W / 2, H - 152, "FS", 13, GOLD2)
    shadow_text(c, "НОВОГОДНИЙ", W / 2, H - 205, "FS", 42, white, off=2.2)
    shadow_text(c, "КАТАЛОГ", W / 2, H - 262, "FS", 58, GOLD, off=2.6)
    c.setStrokeColor(GOLD); c.setLineWidth(1); c.line(W / 2 - 120, H - 282, W / 2 + 120, H - 282)
    star(c, W / 2, H - 282, 6, GOLD, 5, .45)
    shadow_text(c, "Бытовая химия  •  Порошки  •  Гели  •  Шампуни", W / 2, H - 304, "F", 12.5, GOLD2)
    # нижняя плашка
    c.setFillColor(Color(0.03, .12, .08, .78)); c.rect(0, 0, W, 46, stroke=0, fill=1)
    c.setFillColor(GOLD); c.rect(0, 46, W, 1.6, stroke=0, fill=1)
    c.setFillColor(GOLD2); c.setFont("FB", 11); c.drawCentredString(W / 2, 18, "С Новым 2027 годом!  •  Yangi yil bilan!")
    c.showPage()


def photo_scene(c, n, bgname, y0, items, title, sub, text_top=True, tint=None, dark_text=False):
    im = compose(bgname, y0, items, tint)
    full_bleed(c, im)
    if text_top:
        top_shade(c, 170, .6)
        shadow_text(c, title, W / 2, H - 70, "FS", 32, GOLD2, off=2)
        shadow_text(c, sub, W / 2, H - 96, "F", 12.5, white)
    else:
        col = GREEN if dark_text else white
        c.setFillColor(col); c.setFont("FS", 30); c.drawCentredString(W / 2, 112, title)
        c.setFillColor(RED if dark_text else GOLD2); c.setFont("F", 12.5); c.drawCentredString(W / 2, 88, sub)
    footer(c, n); c.showPage()


def photo_back(c):
    im = compose("bg_back.jpg", 300, [])
    full_bleed(c, im)
    shadow_text(c, "С Новым годом!", W / 2, H - 230, "FS", 44, GOLD, off=2.4)
    shadow_text(c, "Благодарим, что вы с нами. Пусть новый год принесёт", W / 2, H - 270, "F", 13, white)
    shadow_text(c, "здоровье, тепло и чистоту в каждый дом!", W / 2, H - 289, "F", 13, white)
    shadow_text(c, "Цены указаны в сумах. Актуальность цен уточняйте у менеджера.", W / 2, H - 330, "FB", 10.5, GOLD2)
    logo = os.path.join(ROOT, "public/logo_transparent.png")
    c.saveState(); c.setFillColor(Color(1, 1, 1, .92)); c.circle(W / 2, H - 120, 36, stroke=0, fill=1); c.restoreState()
    c.setStrokeColor(GOLD); c.setLineWidth(2); c.circle(W / 2, H - 120, 36, stroke=1, fill=0)
    c.drawImage(ImageReader(logo), W / 2 - 27, H - 147, 54, 54, mask="auto", preserveAspectRatio=True)
    shadow_text(c, "ASORTI", W / 2, H - 178, "FS", 16, GOLD2)
    c.showPage()


def build():
    c = canvas.Canvas(OUT_PDF, pagesize=A4)
    c.setTitle("Asorti — Новогодний каталог"); c.setAuthor("Asorti"); c.setSubject("Бытовая химия — каталог товаров")
    # раскладка: разделы идут потоком; новый раздел может начаться на той же странице
    # под цветной плашкой, если под ней помещается хотя бы одна карточка
    BAND_H = 52; avail = TOP - BOTTOM
    pages = []   # [{"cat": первый раздел страницы, "cont": продолжение?, "items": [...]}]
    page = None; colh = [0, 0]

    def new_page(cat, cont):
        nonlocal page, colh
        page = {"cat": cat, "cont": cont, "items": []}; pages.append(page); colh = [0, 0]
        if not cont:   # заголовок раздела — только один раз, в начале раздела
            page["items"].append(("band", 0, cat)); colh = [BAND_H] * 2

    for cat, groups in cats.items():
        if not groups: continue
        cards = [(b, t, rows, card_height(rows, b, t) + 12) for (b, t), rows in groups.items()]
        if page is None:
            new_page(cat, False)
        else:
            lvl = max(colh)
            if lvl + BAND_H + row_h(cards[:2])[0] <= avail:
                page["items"].append(("band", lvl, cat)); colh = [lvl + BAND_H] * 2
            else:
                new_page(cat, False)
        # карточки идут рядами по две: в ряду одинаковая высота и таблицы на одном уровне
        for i in range(0, len(cards), 2):
            row = cards[i:i + 2]
            rh, rdh = row_h(row)
            if colh[0] + rh > avail:
                new_page(cat, True)
            for col, (b, t, rows, _) in enumerate(row):
                page["items"].append(("card", col, colh[0], b, t, rows, rh - 12, rdh))
            colh = [colh[0] + rh] * 2
    photo_cover(c)
    photo_scene(c, 2, "bg_fireplace.jpg", 380, [
        ("head_shoulders_shampun", 200, 1230, 360, False), ("palmolive_shampun", 355, 1250, 340, False),
        ("dove_shampun", 500, 1225, 370, False), ("garnier_fructis_shampun", 650, 1250, 350, False),
        ("pantene_pro_v_shampun", 800, 1225, 365, False), ("kerasys_shampun", 955, 1255, 330, False)],
        "Уют в каждом доме", "Шампуни для всей семьи — тепло праздника рядом", tint=(255, 170, 80))
    photo_scene(c, 3, "bg_forest.jpg", 200, [
        ("ariel_vedro", 230, 1330, 300, False), ("persil_poroshok", 420, 1360, 380, False),
        ("tide_poroshok", 640, 1380, 330, False), ("yumos_poroshok", 870, 1400, 300, False)],
        "Зимняя сказка чистоты", "Порошки и вёдра — запас на все праздники", tint=(150, 180, 255))
    photo_scene(c, 4, "bg_laundry.jpg", 300, [
        ("ariel_gel", 240, 1190, 360, True), ("vernel_konditsionery", 420, 1200, 330, True),
        ("perwoll_gel_dlya_stirki", 640, 1200, 300, True), ("ariel_kapsuly_dlya_stirki", 850, 1210, 300, True)],
        "Праздничная стирка", "Гели и капсулы — свежесть к Новому году", text_top=False, dark_text=True)
    n = 5; idx = 0
    titles = list(cats.keys())
    for pg in pages:
        cat = pg["cat"]; si = titles.index(cat)
        bg(c); footer(c, n)
        snow_layer(c, 40 + n, 28, col=HexColor("#cfe0d8"), alpha=.9, area=(0, 30, W, TOP), big=True)
        lights(c, H - 6, amp=6, n=26, seed=si)
        for it in pg["items"]:
            if it[0] == "band":
                section_band(c, TOP - it[1] - 6, it[2], titles.index(it[2]))
                continue
            _, col, off, b, t, rows, rh, rdh = it
            x = MARGIN + col * (COL_W + GAP); ytop = TOP - off - 6
            draw_card(c, x, ytop, b, t, rows, idx, rh, rdh); idx += 1
        c.showPage(); n += 1
    scene_sleigh(c, n); n += 1
    scene_tree(c, n); n += 1
    photo_back(c)
    c.save()
    # expected photo names
    with open(os.path.join(PHOTO_DIR, "_expected.txt"), "w", encoding="utf-8") as f:
        f.write("# Положите фото (белый фон) под этими именами: <имя>.png / .jpg\n")
        for cat, groups in cats.items():
            for (b, t) in groups: f.write(f"{slug(b, t)}\t{b} — {t}\n")
    print("OK", OUT_PDF, "pages:", n)


if __name__ == "__main__":
    build()
