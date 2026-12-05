# -*- coding: utf-8 -*-
"""日経平均 日足チャート(終値+5日線+25日線)を和紙風デザインで生成する。
GitHub Actions上で朝・昼・夕に実行され、nikkei.png を更新する。"""
import json, math, random, urllib.request
from datetime import datetime, timezone, timedelta

import numpy as np
from PIL import Image, ImageDraw, ImageFont

JST = timezone(timedelta(hours=9))

def fetch_closes():
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%5EN225?range=6mo&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    closes = data["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    return [c for c in closes if c]

def ma(data, n):
    return [sum(data[i - n + 1:i + 1]) / n if i >= n - 1 else None for i in range(len(data))]

def main():
    all_closes = fetch_closes()
    all_ma5, all_ma25 = ma(all_closes, 5), ma(all_closes, 25)
    closes, ma5, ma25 = all_closes[-40:], all_ma5[-40:], all_ma25[-40:]

    W, H = 1240, 720
    random.seed(3)
    base = np.zeros((H, W, 3), dtype=float)
    base[:] = (198, 186, 165)
    noise = np.random.normal(0, 7, (H, W, 1))
    low = np.array(Image.fromarray((np.random.rand(24, 40) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=float)
    low = (low - 127) / 127 * 13
    base += noise + low[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(260):
        x, y = random.uniform(0, W), random.uniform(0, H)
        ln = random.uniform(4, 22)
        col = (120, 104, 80, random.randint(18, 44)) if random.random() < 0.6 else (240, 234, 220, random.randint(20, 46))
        d.line([x, y, x + ln, y + random.uniform(-2, 2)], fill=col, width=1)

    FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    BROWN = (92, 60, 42)
    RUST = (172, 78, 44)
    INDIGO = (66, 88, 122)
    vals = closes + [v for v in ma25 if v]
    lo, hi = min(vals) * 0.995, max(vals) * 1.005
    L, R, T, B = 30, 170, 56, 650
    def X(i): return L + (W - L - R) * i / (len(closes) - 1)
    def Y(v): return B - (B - T) * (v - lo) / (hi - lo)

    def sketch(pts, color, w0, seed):
        random.seed(seed)
        for col, off, wmul in [((*color, 110), (2, 1), 1.25), ((*color, 255), (0, 0), 1.0)]:
            jp = [(x + off[0] + random.uniform(-1.6, 1.6), y + off[1] + random.uniform(-1.6, 1.6)) for x, y in pts]
            for i in range(len(jp) - 1):
                w = w0 * wmul * random.uniform(0.85, 1.1)
                d.line([jp[i], jp[i + 1]], fill=col, width=int(w))
                d.ellipse([jp[i][0] - w / 2, jp[i][1] - w / 2, jp[i][0] + w / 2, jp[i][1] + w / 2], fill=col)

    for gv in range(int(lo // 2000 * 2000), int(hi) + 1, 2000):
        yy = Y(gv)
        for x in range(L, W - R, 26):
            d.line([x, yy, x + 14, yy], fill=(120, 102, 78, 120), width=2)
        d.text((W - R + 12, yy - 13), f"{gv:,}", font=ImageFont.truetype(FR, 24), fill=(110, 88, 64))

    def series(data, color, wdt, seed):
        sketch([(X(i), Y(v)) for i, v in enumerate(data) if v is not None], color, wdt, seed)
    series(ma25, INDIGO, 4, 31)
    series(ma5, RUST, 4, 32)
    series(closes, BROWN, 5, 33)
    ex, ey = X(len(closes) - 1), Y(closes[-1])
    d.ellipse([ex - 8, ey - 8, ex + 8, ey + 8], outline=BROWN, width=4)

    now = datetime.now(JST)
    d.text((30, 10), "日経平均 日足", font=ImageFont.truetype(FB, 32), fill=BROWN)
    d.text((340, 13), "― 終値", font=ImageFont.truetype(FR, 25), fill=BROWN)
    d.text((490, 13), "― 5日線", font=ImageFont.truetype(FR, 25), fill=RUST)
    d.text((650, 13), "― 25日線", font=ImageFont.truetype(FR, 25), fill=INDIGO)
    d.text((880, 8), f"{closes[-1]:,.0f}", font=ImageFont.truetype(FB, 34), fill=BROWN)
    d.text((30, H - 42), f"{now:%m/%d %H:%M} 更新", font=ImageFont.truetype(FR, 24), fill=(110, 88, 64))
    img.save("nikkei.png")
    print("saved nikkei.png", closes[-1])

if __name__ == "__main__":
    main()
