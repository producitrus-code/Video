"""Brand feed post (4:5) around a tweet screenshot: cream background, headline, tweet card, CTA, wordmark.

Usage: python3 tweet_post.py --image output/tweet_noiva.jpg --box 81,467,1087,895 \
         --title "toda noiva *já sentiu* isso" --label "papo de noiva" \
         --cta "marca a amiga que tá casando" --out output/post_tweet_noiva.jpg
"""
from __future__ import annotations

import argparse

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from render import Style, draw_tracked, hex_rgb, sans, serif, text_width, tokenize_rich, wrap

PW, PH = 1080, 1350
BROWN, TERRACOTTA = hex_rgb("#4E2C22"), hex_rgb("#C8665E")
BG_TOP, BG_BOTTOM = hex_rgb("#F7F2EC"), hex_rgb("#EDE5DC")
BLUSH = hex_rgb("#F2D8D0")


def background() -> Image.Image:
    t = np.linspace(0, 1, PH, dtype=np.float32)[:, None, None]
    top, bot = np.array(BG_TOP, np.float32), np.array(BG_BOTTOM, np.float32)
    bg = Image.fromarray(np.broadcast_to(top + (bot - top) * t, (PH, PW, 3)).astype(np.uint8)).convert("RGBA")
    # two soft blush blobs for depth
    mask = Image.new("L", (PW, PH), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((-300, 300, 420, 1020), fill=170)
    d.ellipse((680, 720, 1360, 1400), fill=140)
    blobs = Image.new("RGBA", (PW, PH), (*BLUSH, 0))
    blobs.putalpha(mask.filter(ImageFilter.GaussianBlur(110)))
    return Image.alpha_composite(bg, blobs)


def rounded_card(path: str, box: tuple[int, int, int, int], width: int, radius: int) -> Image.Image:
    src = Image.open(path).convert("RGB").crop(box)
    arr = np.array(src)
    arr[arr.min(2) > 232] = 255  # flatten JPEG noise on the white card (hides retouch seams)
    src = Image.fromarray(arr)
    h = round(width * src.height / src.width)
    src = src.resize((width, h), Image.LANCZOS)
    s = 4  # supersampled mask for smooth corners
    mask = Image.new("L", (width * s, h * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width * s - 1, h * s - 1), radius * s, fill=255)
    card = src.convert("RGBA")
    card.putalpha(mask.resize((width, h), Image.LANCZOS))
    return card


def drop_shadow(card: Image.Image, pad: int = 80) -> Image.Image:
    a = Image.new("L", (card.width + 2 * pad, card.height + 2 * pad), 0)
    a.paste(card.getchannel("A"), (pad, pad))
    a = a.filter(ImageFilter.GaussianBlur(28)).point(lambda v: int(v * 0.28))
    sh = Image.new("RGBA", a.size, (*BROWN, 0))
    sh.putalpha(a)
    return sh


def centered(d: ImageDraw.ImageDraw, y: float, text: str, st: Style):
    draw_tracked(d, ((PW - text_width(text, st)) / 2, y), text, st)


def headline(d: ImageDraw.ImageDraw, title: str, size: int, top: float, max_w: int) -> float:
    plain = Style(sans(size), BROWN, -0.055)
    accent = Style(serif(int(size * 1.2)), TERRACOTTA, -0.01)
    space, line_h = size * 0.22, size * 1.02
    lines = [ln for part in title.split("|") for ln in wrap(tokenize_rich(part.strip(), plain, accent), max_w, space)]
    y = top + size * 0.8
    for line in lines:
        x = (PW - (sum(tk.width for tk in line) + space * (len(line) - 1))) / 2
        for tk in line:
            draw_tracked(d, (x, y), tk.text, tk.style)
            x += tk.width + space
        y += line_h
    return y - line_h + size * 0.25


def pill(img: Image.Image, text: str, cy: int):
    st = Style(sans(26, 700), TERRACOTTA, 0.12)
    text = text.upper()
    w = text_width(text, st) + 56
    x0 = (PW - w) / 2
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0, cy - 26, x0 + w, cy + 26), 26, outline=(*TERRACOTTA, 255), width=2)
    centered(d, cy + 9, text, st)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--box", required=True, help="tweet card crop x0,y0,x1,y1 in the source image")
    ap.add_argument("--title", default="", help="wrap accent words in *asterisks*")
    ap.add_argument("--label", default="")
    ap.add_argument("--cta", default="")
    ap.add_argument("--brand", default="Noiva em Curso")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    img = background()
    d = ImageDraw.Draw(img)

    card = rounded_card(a.image, tuple(int(v) for v in a.box.split(",")), 940, 34)
    n_lines = a.title.count("|") + 1 if a.title else 0
    head = (92 if a.label else 0) + (n_lines * 94 + 70 if a.title else 0)
    block = head + card.height + (130 if a.cta else 0)
    top = max(90, (PH - block) // 2)
    if a.label:
        pill(img, a.label, top + 26)
    bottom = headline(d, a.title, 92, top + (92 if a.label else 0), PW - 2 * 90) + 70 if a.title else top
    cx, cy = (PW - card.width) // 2, int(bottom)
    sh = drop_shadow(card)
    img.alpha_composite(sh, (cx - 80, cy - 80 + 14))
    img.alpha_composite(card, (cx, cy))

    y = cy + card.height
    if a.cta:
        st, arrow = Style(serif(54), TERRACOTTA, -0.01), Style(sans(40, 500), TERRACOTTA)
        tw, aw = text_width(a.cta, st), text_width("↓", arrow)
        x0 = (PW - tw - 16 - aw) / 2
        draw_tracked(d, (x0, y + 100), a.cta, st)
        draw_tracked(d, (x0 + tw + 16, y + 98), "↓", arrow)

    # footer: hairlines + wordmark
    fy = PH - 70
    brand_st = Style(sans(26, 800), BROWN, 0.14)
    brand = a.brand.upper()
    bw = text_width(brand, brand_st)
    gap, line = 24, 120
    d.line(((PW - bw) / 2 - gap - line, fy - 9, (PW - bw) / 2 - gap, fy - 9), fill=(*TERRACOTTA, 255), width=2)
    d.line(((PW + bw) / 2 + gap, fy - 9, (PW + bw) / 2 + gap + line, fy - 9), fill=(*TERRACOTTA, 255), width=2)
    centered(d, fy, brand, brand_st)

    img.convert("RGB").save(a.out, quality=95)


if __name__ == "__main__":
    main()
