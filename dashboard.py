# -*- coding: utf-8 -*-
"""トレード手法スペースのダッシュボードを1枚の画像(dashboard.png)に描く。
データは dashboard_data.json(Muse 側の定期ジョブがスペースのアクションから集計して push)を読む。
GitHub Actions 上で chart.py から呼ばれ、平日 6:00 / 12:05 / 17:30 に再生成される。
背景は透明(天気ウィジェットと同じ扱い)。色は日本式: 上昇=赤 / 下落=緑。"""
import json, os
from datetime import datetime, timezone, timedelta

from PIL import Image, ImageDraw, ImageFont

JST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))

FB = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BROWN = (92, 60, 42, 255)
GRAY = (110, 88, 64, 255)
UP = (192, 57, 43, 255)      # 日本式: 上昇は赤
DOWN = (34, 128, 72, 255)    # 日本式: 下落は緑
PANEL = (255, 252, 244, 165)  # 和紙壁紙の上で読める半透明パネル
BARBG = (120, 102, 78, 70)

W, H = 1240, 700


def font(path, size):
    return ImageFont.truetype(path, size)


def meter(d, x, y, w, pct, color):
    """0-100% の横メーター。"""
    h = 26
    d.rounded_rectangle([x, y, x + w, y + h], radius=13, fill=BARBG)
    fw = max(26, int(w * max(0.0, min(100.0, pct)) / 100.0))
    d.rounded_rectangle([x, y, x + fw, y + h], radius=13, fill=color)


def main():
    with open(os.path.join(HERE, "dashboard_data.json"), encoding="utf-8") as f:
        data = json.load(f)

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    # ---- タイトル ----
    d.text((36, 16), "ダッシュボード", font=font(FB, 46), fill=BROWN)
    pd = data.get("pickDate", "")
    if pd:
        try:
            m, dd = int(pd[5:7]), int(pd[8:10])
            d.text((420, 30), f"{m}/{dd} 対象", font=font(FR, 32), fill=GRAY)
        except Exception:
            pass

    # ---- KPI 4枚 ----
    kpi = data.get("kpi", {})
    cards = [("おすすめ", kpi.get("picks")), ("あと一歩", kpi.get("almost")),
             ("前提条件そろい", kpi.get("ready")), ("上値が軽い", kpi.get("light"))]
    cw, gap, cy = 282, 24, 84
    for i, (label, val) in enumerate(cards):
        x = 36 + i * (cw + gap)
        d.rounded_rectangle([x, cy, x + cw, cy + 118], radius=18, fill=PANEL)
        d.text((x + cw / 2, cy + 10), label, font=font(FR, 30), fill=GRAY, anchor="ma")
        txt = "—" if val is None else f"{val}"
        d.text((x + cw / 2, cy + 46), txt, font=font(FB, 62), fill=BROWN, anchor="ma")

    # ---- ゲージ相当: 2メーター ----
    gy = 228
    rrg = data.get("rrg", {})
    lead, total = rrg.get("leading"), rrg.get("total")
    lead_pct = (lead * 100 / total) if (lead is not None and total) else None
    br = data.get("breadth", {})
    up, btotal = br.get("up"), br.get("total")
    up_pct = (up * 100 / btotal) if (up is not None and btotal) else None
    gauges = [
        ("主役セクター", lead_pct, f"{lead}/{total}" if lead is not None else "—", UP),
        ("上昇銘柄", up_pct, f"{up}/{btotal}" if up is not None else "—", UP),
    ]
    for i, (label, pct, frac, color) in enumerate(gauges):
        x = 36 + i * 604
        d.text((x, gy), label, font=font(FR, 32), fill=BROWN)
        pv = "—" if pct is None else f"{pct:.0f}%"
        d.text((x + 300, gy - 6), pv, font=font(FB, 44), fill=BROWN)
        d.text((x + 470, gy + 8), frac, font=font(FR, 28), fill=GRAY)
        if pct is not None:
            meter(d, x, gy + 52, 560, pct, color)
        else:
            meter(d, x, gy + 52, 560, 0, color)

    # ---- RRG象限 (1行チップ) ----
    q = rrg.get("quadrants", {})
    ry = 306
    d.text((36, ry), "RRG象限", font=font(FB, 30), fill=BROWN)
    chips = [("主役", q.get("主役"), UP), ("復活の兆し", q.get("復活の兆し"), BROWN),
             ("失速中", q.get("失速中"), GRAY), ("置いてけぼり", q.get("置いてけぼり"), DOWN)]
    x = 216
    f_chip = font(FR, 30)
    f_chipv = font(FB, 34)
    for label, val, color in chips:
        d.text((x, ry + 2), label, font=f_chip, fill=BROWN)
        x += d.textlength(label, font=f_chip) + 10
        txt = "—" if val is None else f"{val}"
        d.text((x, ry - 2), txt, font=f_chipv, fill=color)
        x += d.textlength(txt, font=f_chipv) + 44

    # ---- セクター強弱 (2列・全幅) ----
    sy = 362
    d.text((36, sy), "セクター強弱", font=font(FB, 32), fill=BROWN)
    sec = data.get("sectors", {})
    allsec = sec.get("strong", [])[:5] + sec.get("weak", [])[:5]
    maxabs = max([abs(s["pct"]) for s in allsec] + [1.0])
    strong = sec.get("strong", [])[:5]
    weak = sec.get("weak", [])[:5]
    f_sec = font(FR, 30)
    f_secv = font(FB, 30)
    for j in range(5):
        y = sy + 44 + j * 42
        if j < len(strong):
            s = strong[j]
            d.text((36, y), s["name"], font=f_sec, fill=BROWN)
            bw = int(130 * abs(s["pct"]) / maxabs)
            d.rectangle([356, y + 7, 356 + bw, y + 25], fill=UP)
            d.text((502, y), f"+{s['pct']:.1f}%", font=f_secv, fill=UP)
        if j < len(weak):
            s = weak[j]
            d.text((648, y), s["name"], font=f_sec, fill=BROWN)
            bw = int(130 * abs(s["pct"]) / maxabs)
            d.rectangle([968, y + 7, 968 + bw, y + 25], fill=DOWN)
            d.text((1112, y), f"{s['pct']:.1f}%", font=f_secv, fill=DOWN)

    # ---- おすすめ / あと一歩 ----
    py = 622
    picks = data.get("picks", [])
    if picks:
        p = picks[0]
        gp = p.get("gapPct")
        gp_txt = "—" if gp is None else f"中心比 {'+' if gp >= 0 else ''}{gp:.1f}%"
        gp_col = UP if (gp is not None and gp >= 0) else DOWN
        line = f"おすすめ: {p['name']}  ゾーン {p['center']:,}±{p['width']}  終値 {p['close']:,}"
        d.text((36, py), line, font=font(FB, 33), fill=BROWN)
        d.text((36 + d.textlength(line, font=font(FB, 33)) + 16, py + 2), gp_txt, font=font(FB, 33), fill=gp_col)
        if len(picks) > 1:
            extra = " 他" + "・".join(x["name"] for x in picks[1:])
            d.text((36, py + 44), extra, font=font(FR, 28), fill=BROWN)
    almost = data.get("almost", [])
    if almost:
        names = "・".join(a["name"] for a in almost)
        txt = f"あと一歩: {names}"
        d.text((1204, py + 46), txt, font=font(FR, 25), fill=GRAY, anchor="ra")

    now = datetime.now(JST)
    d.text((1204, 30), f"{now:%m/%d %H:%M} 更新", font=font(FR, 26), fill=GRAY, anchor="ra")

    out = os.path.join(HERE, "dashboard.png")
    img.save(out)
    print("saved dashboard.png")


if __name__ == "__main__":
    main()
