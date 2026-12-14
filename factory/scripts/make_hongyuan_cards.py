"""生成鸿源便利店图卡（抖音封面/小红书图文/朋友圈方图与九宫格）。

纯排版渲染，文字精准，不依赖生成模型。照片位留空，实拍图由门店自己补。
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(r"D:\guli\projects\guli-factory\docs\deliverables\鸿源便利店图卡")
OUT.mkdir(parents=True, exist_ok=True)

BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
REG = r"C:\Windows\Fonts\msyh.ttc"

DEEP = (23, 51, 31)
CREAM = (247, 241, 228)
APPLE = (198, 64, 47)
PUMPKIN = (224, 138, 60)
ONION = (110, 74, 96)
SWEET = (150, 96, 60)
GOLD = (198, 164, 96)
INK = (28, 28, 26)
WHITE = (252, 250, 245)
SUB = (222, 213, 195)


def font(path, size):
    return ImageFont.truetype(path, size, index=0)


def fit(path, lines, max_w, start, min_size=40):
    """按最宽一行自动缩字号。"""
    size = start
    probe = Image.new("RGB", (10, 10))
    d = ImageDraw.Draw(probe)
    while size > min_size:
        f = font(path, size)
        widest = max(d.textlength(ln, font=f) for ln in lines)
        if widest <= max_w:
            return f
        size -= 4
    return font(path, min_size)


def canvas(w, h, bg):
    img = Image.new("RGB", (w, h), bg)
    return img, ImageDraw.Draw(img)


def stack(d, w, items, top=None, bottom_pad=None, height=None):
    """顺序垂直居中排布：items = [(text, font, color, gap_before)]，文本可含 \\n。"""
    heights = []
    for text, f, _c, _g in items:
        n = text.count("\n") + 1
        heights.append(int(f.size * 1.32) * n)
    total = sum(heights) + sum(it[3] for it in items)
    if top is None:
        top = (height - total) / 2
    y = top
    for (text, f, color, gap), hh in zip(items, heights):
        y += gap
        for i, ln in enumerate(text.split("\n")):
            d.text((w / 2, y + int(f.size * 1.32) * i), ln, font=f, fill=color, anchor="ma")
        y += hh
    return y


def rule(d, w, y, color, ratio=0.2, thick=6):
    half = int(w * ratio) // 2
    d.rectangle([w / 2 - half, y, w / 2 + half, y + thick], fill=color)


def save(img, name):
    img.save(OUT / name, "PNG", optimize=True)
    print(name)


# ---------- 抖音封面 9:16 ----------
w, h = 1080, 1920
img, d = canvas(w, h, DEEP)
stack(d, w, [
    ("昌乐 · 本地农产品", font(REG, 52), GOLD, 0),
    ("", font(REG, 30), GOLD, 34),
    ("买菜\n看这里", fit(BOLD, ["买菜", "看这里"], int(w * 0.84), 260), WHITE, 46),
    ("", font(REG, 30), GOLD, 56),
    ("方山苹果 · 惠和南瓜\n洋葱 · 蜜薯", font(REG, 78), SUB, 44),
    ("昌乐县鸿源便利店", font(BOLD, 70), WHITE, 210),
    ("百盛小区南 80 米路西", font(REG, 52), GOLD, 26),
], top=250)
save(img, "01_抖音封面_9x16.png")

# ---------- 小红书封面 3:4 ----------
w, h = 1080, 1440
img, d = canvas(w, h, CREAM)
d.rectangle([0, 0, w, 24], fill=APPLE)
stack(d, w, [
    ("昌乐买菜", font(REG, 54), APPLE, 0),
    ("", font(REG, 26), APPLE, 44),
    ("这几样\n到了", fit(BOLD, ["这几样", "到了"], int(w * 0.8), 240), INK, 40),
    ("", font(REG, 26), APPLE, 56),
    ("方山苹果 / 惠和南瓜\n洋葱 / 蜜薯", font(REG, 54), (88, 78, 64), 34),
], top=110)
d.text((w / 2, h - 130), "昌乐县鸿源便利店", font=font(BOLD, 56), fill=APPLE, anchor="ma")
save(img, "02_小红书封面_3x4.png")

# 内页：商品
w, h = 1080, 1440
img, d = canvas(w, h, DEEP)
stack(d, w, [
    ("店里现在有", font(REG, 50), GOLD, 0),
], top=170)
items = [("方山苹果", APPLE), ("惠和南瓜", PUMPKIN), ("洋葱", ONION), ("蜜薯", SWEET)]
for i, (it, c) in enumerate(items):
    y = 400 + i * 232
    d.ellipse([148, y - 24, 196, y + 24], fill=c)
    d.text((246, y), it, font=font(BOLD, 108), fill=WHITE, anchor="lm")
d.text((w / 2, 1330), "价格到店问", font=font(REG, 54), fill=SUB, anchor="ma")
save(img, "03_内页_商品_3x4.png")

# 内页：地址
img, d = canvas(w, h, CREAM)
d.rectangle([0, 0, w, 24], fill=PUMPKIN)
stack(d, w, [
    ("店在哪", font(REG, 52), PUMPKIN, 0),
    ("", font(REG, 26), PUMPKIN, 40),
    ("百盛小区\n南 80 米路西", fit(BOLD, ["百盛小区", "南 80 米路西"], int(w * 0.84), 200), INK, 40),
    ("", font(REG, 26), PUMPKIN, 60),
    ("昌乐县鸿源便利店", font(REG, 60), (88, 78, 64), 30),
    ("顺路来店里看看", font(BOLD, 60), PUMPKIN, 150),
], top=170)
save(img, "04_内页_地址_3x4.png")

# 内页：电话
img, d = canvas(w, h, DEEP)
stack(d, w, [
    ("想先问一声", font(REG, 50), GOLD, 0),
    ("打个电话", fit(BOLD, ["打个电话"], int(w * 0.8), 190), WHITE, 90),
    ("13081446617", fit(BOLD, ["13081446617"], int(w * 0.9), 130), GOLD, 50),
    ("问清哪样、什么价\n再来店里拿", font(REG, 58), SUB, 120),
    ("昌乐县鸿源便利店", font(REG, 54), GOLD, 150),
], top=200)
save(img, "05_内页_电话_3x4.png")

# 内页：怎么买
img, d = canvas(w, h, CREAM)
d.rectangle([0, 0, w, 24], fill=APPLE)
stack(d, w, [
    ("来了怎么买", font(REG, 52), APPLE, 0),
    ("", font(REG, 26), APPLE, 60),
    ("到店问价", fit(BOLD, ["到店问价"], int(w * 0.82), 220), INK, 40),
    ("", font(REG, 26), APPLE, 80),
    ("按斤还是按个\n以店里标价为准", font(REG, 60), (88, 78, 64), 30),
    ("昌乐县鸿源便利店", font(BOLD, 58), APPLE, 170),
], top=170)
save(img, "06_内页_怎么买_3x4.png")

# ---------- 朋友圈方图 1:1 ----------
w, h = 1080, 1080
img, d = canvas(w, h, DEEP)
stack(d, w, [
    ("昌乐买菜", font(REG, 46), GOLD, 0),
    ("看这里", fit(BOLD, ["看这里"], int(w * 0.8), 250), WHITE, 30),
    ("方山苹果 · 惠和南瓜\n洋葱 · 蜜薯", font(REG, 58), SUB, 34),
    ("鸿源便利店｜百盛小区南 80 米路西", font(REG, 42), GOLD, 120),
], top=130)
save(img, "07_朋友圈方图_1x1.png")

# ---------- 九宫格 1:1 ----------
grid = [
    ("昌乐县\n鸿源便利店", "本地农产品", DEEP, WHITE, GOLD),
    ("方山苹果", "", APPLE, WHITE, WHITE),
    ("惠和南瓜", "", PUMPKIN, WHITE, WHITE),
    ("洋葱", "", ONION, WHITE, WHITE),
    ("蜜薯", "", SWEET, WHITE, WHITE),
    ("百盛小区\n南 80 米路西", "店在这", CREAM, INK, PUMPKIN),
    ("13081446617", "先打电话问一声", DEEP, GOLD, SUB),
    ("到店问价", "按店里标价", CREAM, INK, APPLE),
    ("欢迎\n来店里看看", "顺路就行", DEEP, WHITE, GOLD),
]
for i, (main, sub, bg, fg, accent) in enumerate(grid, start=1):
    img, d = canvas(w, h, bg)
    lines = main.split("\n")
    n_max = max(len(x) for x in lines)
    size = 220 if n_max <= 2 else (170 if n_max <= 3 else (130 if n_max <= 5 else 96))
    size = min(size, int(w * 0.86 / n_max * 0.95)) if n_max else size
    f = fit(BOLD, lines, int(w * 0.86), size, 40)
    stack(d, w, [
        (main, f, fg, 0),
        ("", font(REG, 26), fg, 40 if sub else 0),
    ] + ([("", font(REG, 26), fg, 40),
          (sub, font(REG, 48), accent, 20)] if sub else []), top=None, height=h)
    save(img, f"08_九宫格_{i}.png")

print("done ->", OUT)
