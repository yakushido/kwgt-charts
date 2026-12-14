# -*- coding: utf-8 -*-
"""日経平均 日足チャート(終値+5日線+25日線)を和紙風デザインで生成する。
GitHub Actions上で朝・昼・夕に実行され、nikkei.png を更新する。"""
import json, math, random, urllib.request
from datetime import datetime, timezone, timedelta

import numpy as np
from PIL import Image, ImageDraw, ImageFont

JST = timezone(timedelta(hours=9))

def fetch_closes():
    """日経平均の日足終値を返す。

    主ソースは Yahoo Finance。ただし Yahoo は翌朝になっても直近営業日の
    close が None のままのことがある（2026-12-15朝に 12/14 分で確認）。
    None を捨てるだけだと前営業日の終値を最新として描いてしまうため、
    日付単位で突き合わせ、欠けた日は日経公式CSV（indexes.nikkei.co.jp、
    終値は第2列）→ Yahoo別ホストの順で補う。既にある Yahoo の値は上書きしない。"""
    import csv, io, time
    from datetime import datetime as _dt

    def yahoo(host):
        url = f"https://{host}/v8/finance/chart/%5EN225?range=6mo&interval=1d"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = json.load(urllib.request.urlopen(req, timeout=30))
        result = data["chart"]["result"][0]
        stamps = result["timestamp"]
        closes = result["indicators"]["quote"][0]["close"]
        out = {}
        for t, c in zip(stamps, closes):
            if c:
                out[_dt.fromtimestamp(t, JST).date()] = c
        return out

    def nikkei_official():
        # 日経公式の日次CSV（Shift_JIS）。列は 日付,終値,始値,高値,安値。
        # 末尾に注記の行があるので、パースできない行は読み飛ばす。
        url = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_jp.csv"
        last_err = None
        for _ in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                text = urllib.request.urlopen(req, timeout=30).read().decode("shift_jis", errors="replace")
                out = {}
                for row in csv.reader(io.StringIO(text)):
                    if len(row) < 2:
                        continue
                    try:
                        out[_dt.strptime(row[0].strip(), "%Y/%m/%d").date()] = float(row[1])
                    except (TypeError, ValueError):
                        continue
                if out:
                    return out
            except Exception as e:  # noqa: BLE001
                last_err = e
                time.sleep(3)
        raise last_err if last_err else RuntimeError("nikkei official empty")

    by_date = yahoo("query1.finance.yahoo.com")
    first_date = min(by_date) if by_date else None
    for filler in (nikkei_official, lambda: yahoo("query2.finance.yahoo.com")):
        try:
            extra = filler()
        except Exception as e:  # noqa: BLE001
            print("fetch_closes fallback failed:", e)
            continue
        added = [d for d in extra if d not in by_date and (first_date is None or d >= first_date)]
        for d in added:
            by_date[d] = extra[d]
        if added:
            print("fetch_closes: filled", [str(d) for d in sorted(added)], "from fallback")
    return [by_date[d] for d in sorted(by_date)]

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




def sketch_w(d, pts, color, w0, seed):
    random.seed(seed)
    for col, off, wmul in [((*color, 110), (2, 1), 1.25), ((*color, 255), (0, 0), 1.0)]:
        jp = [(x + off[0] + random.uniform(-1.6, 1.6), y + off[1] + random.uniform(-1.6, 1.6)) for x, y in pts]
        for i in range(len(jp) - 1):
            w = w0 * wmul * random.uniform(0.85, 1.1)
            d.line([jp[i], jp[i + 1]], fill=col, width=int(w))
            d.ellipse([jp[i][0] - w / 2, jp[i][1] - w / 2, jp[i][0] + w / 2, jp[i][1] + w / 2], fill=col)

# ---------- weather (Kanoya) ----------
LAT, LON, CITY = 31.3783, 130.8517, "鹿屋市"
WMO = {0: "晴れ", 1: "晴れ", 2: "晴れ時々曇り", 3: "曇り", 45: "霧", 48: "霧",
       51: "霧雨", 53: "霧雨", 55: "霧雨", 56: "霧雨", 57: "霧雨",
       61: "雨", 63: "雨", 65: "雨", 66: "雨", 67: "雨",
       71: "雪", 73: "雪", 75: "雪", 77: "雪",
       80: "にわか雨", 81: "にわか雨", 82: "にわか雨", 85: "雪", 86: "雪",
       95: "雷雨", 96: "雷雨", 99: "雷雨"}

def wkind(code):
    if code == 0: return "sun"
    if code in (1, 2): return "suncloud"
    if code in (3, 45, 48): return "cloud"
    if code in (71, 73, 75, 77, 85, 86): return "snow"
    return "rain"

def cloud_pts(cx, cy, s):
    import math as m
    circles = [(-0.30, 0.03, 0.17), (-0.02, -0.10, 0.26), (0.28, 0.04, 0.18)]
    pts = []
    x0, x1 = cx - 0.47 * s, cx + 0.46 * s
    steps = 36
    for i in range(steps + 1):
        x = x0 + (x1 - x0) * i / steps
        top = None
        for ox, oy, r in circles:
            dx = (x - cx) / s - ox
            if abs(dx) < r:
                y = cy + (oy - m.sqrt(r * r - dx * dx)) * s
                top = y if top is None else min(top, y)
        if top is not None:
            pts.append((x, top))
    pts.append((x1, cy + 0.20 * s))
    pts.append((x0, cy + 0.20 * s))
    pts.append(pts[0])
    return pts

def draw_wicon(d, cx, cy, s, kind, seed):
    GOLD = (186, 130, 44)
    def cloud(ox=0, oy=0, sc=1.0):
        sketch_w(d, cloud_pts(cx + ox, cy + oy, s * sc), (92, 60, 42), 5, seed + 7)
    def sun(ox=0, oy=0, sc=1.0):
        pts = [(cx + ox + math.cos(math.radians(a)) * 0.22 * s * sc, cy + oy + math.sin(math.radians(a)) * 0.22 * s * sc) for a in range(0, 361, 20)]
        sketch_w(d, pts, GOLD, 5, seed + 3)
        for a in range(0, 360, 45):
            r0, r1 = 0.32 * s * sc, 0.46 * s * sc
            sketch_w(d, [(cx + ox + math.cos(math.radians(a)) * r0, cy + oy + math.sin(math.radians(a)) * r0),
                         (cx + ox + math.cos(math.radians(a)) * r1, cy + oy + math.sin(math.radians(a)) * r1)], GOLD, 5, seed + a)
    if kind == "sun":
        sun()
    elif kind == "suncloud":
        sun(-0.24 * s, -0.22 * s, 0.78); cloud(0.10 * s, 0.14 * s, 0.88)
    elif kind == "cloud":
        cloud()
    elif kind == "rain":
        cloud(0, -0.16 * s, 0.95)
        for dx in (-0.30, 0.0, 0.30):
            sketch_w(d, [(cx + dx * s, cy + 0.26 * s), (cx + dx * s - 0.08 * s, cy + 0.48 * s)], (66, 88, 122), 5, seed + int(dx * 100))
    elif kind == "snow":
        cloud(0, -0.16 * s, 0.95)
        for dx in (-0.28, 0.02, 0.32):
            for a in (0, 60, 120):
                sketch_w(d, [(cx + dx * s - math.cos(math.radians(a)) * 0.07 * s, cy + 0.38 * s - math.sin(math.radians(a)) * 0.07 * s),
                             (cx + dx * s + math.cos(math.radians(a)) * 0.07 * s, cy + 0.38 * s + math.sin(math.radians(a)) * 0.07 * s)], (66, 88, 122), 4, seed + int(dx * 100) + a)

JMA_URL = "https://www.jma.go.jp/bosai/forecast/data/forecast/460100.json"
JMA_AREA = "460020"  # 大隅地方（鹿屋市）

def fetch_jma_pops():
    """気象庁の大隅地方の降水確率を、今日の残り6時間ブロックで返す。
    戻り値: [(開始時刻, 終了時刻, 確率%)] 。取得できなければ空リスト。"""
    req = urllib.request.Request(JMA_URL, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))
    now = datetime.now(JST)
    for ts in d[0]["timeSeries"]:
        if not ts["areas"] or "pops" not in ts["areas"][0]:
            continue
        for a in ts["areas"]:
            if a["area"]["code"] != JMA_AREA:
                continue
            blocks = []
            for t, p in zip(ts["timeDefines"], a["pops"]):
                try:
                    pop = int(p)
                except (TypeError, ValueError):
                    continue
                start = datetime.fromisoformat(t)
                end = start + timedelta(hours=6)
                if start.date() == now.date() and end > now:
                    blocks.append((start, end, pop))
            return blocks
    return []

def make_weather():
    import urllib.parse
    q = urllib.parse.urlencode({
        "latitude": LAT, "longitude": LON, "timezone": "Asia/Tokyo", "forecast_days": 2,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"})
    url = "https://api.open-meteo.com/v1/forecast?" + q
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    w = json.load(urllib.request.urlopen(req, timeout=30))
    day = w["daily"]
    code = day["weather_code"][0]
    try:
        jma_blocks = fetch_jma_pops()
    except Exception as e:
        print("jma pops failed:", e)
        jma_blocks = []
    W, H = 1240, 1240
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    BROWN = (92, 60, 42); RUST = (172, 78, 44); INDIGO = (66, 88, 122)
    d.text((W / 2, 54), CITY, font=ImageFont.truetype(FB, 88), fill=BROWN, anchor="ma")
    draw_wicon(d, 330, 460, 430, wkind(code), 41)
    d.text((330, 712), WMO.get(code, ""), font=ImageFont.truetype(FB, 104), fill=BROWN, anchor="ma")
    f_t = ImageFont.truetype(FR, 92)
    d.text((880, 330), f"最高 {day['temperature_2m_max'][0]:.0f}°", font=f_t, fill=RUST, anchor="ma")
    d.text((880, 470), f"最低 {day['temperature_2m_min'][0]:.0f}°", font=f_t, fill=INDIGO, anchor="ma")
    if jma_blocks:
        d.text((W / 2, 838), "降水確率", font=ImageFont.truetype(FB, 58), fill=BROWN, anchor="ma")
        n = len(jma_blocks)
        f_h = ImageFont.truetype(FR, 48)
        f_p = ImageFont.truetype(FB, 88)
        for i, (st, en, pop) in enumerate(jma_blocks):
            cx = W * (i + 0.5) / n
            d.text((cx, 912), f"{st.hour}-{en.hour if en.hour else 24}時", font=f_h, fill=(110, 88, 64), anchor="ma")
            d.text((cx, 972), f"{pop}%", font=f_p, fill=BROWN, anchor="ma")
        d.text((W / 2, 1096), "気象庁・大隅地方", font=ImageFont.truetype(FR, 38), fill=(110, 88, 64), anchor="ma")
    else:
        pp = day["precipitation_probability_max"][0]
        d.text((W / 2, 900), f"降水確率 {pp if pp is not None else '--'}%", font=ImageFont.truetype(FR, 88), fill=BROWN, anchor="ma")
    now = datetime.now(JST)
    d.text((W / 2, H - 64), f"{now:%m/%d %H:%M} 更新", font=ImageFont.truetype(FR, 40), fill=(110, 88, 64), anchor="ma")
    img.save("weather_sq.png")
    print("saved weather_sq.png", WMO.get(code))

if __name__ == "__main__":
    main()
    try:
        make_weather()
        import os, subprocess
        if os.environ.get("GITHUB_ACTIONS"):
            subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=False)
            subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], check=False)
            subprocess.run(["git", "add", "weather_sq.png"], check=False)
            subprocess.run(["git", "commit", "-m", "Update weather"], check=False)
    except Exception as e:
        print("weather failed:", e)
    try:
        import dashboard
        dashboard.main()
        import os, subprocess
        if os.environ.get("GITHUB_ACTIONS"):
            subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=False)
            subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], check=False)
            subprocess.run(["git", "add", "dashboard.png"], check=False)
            subprocess.run(["git", "commit", "-m", "Update dashboard"], check=False)
    except Exception as e:
        print("dashboard failed:", e)
