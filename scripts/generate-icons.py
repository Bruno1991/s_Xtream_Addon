# -*- coding: utf-8 -*-
"""Gera icon.png (512x512) e fanart.jpg (1280x720) dos addons.

Uso: python scripts/generate-icons.py
Requer Pillow. Sem dependência de rede nem de marcas de terceiros.
"""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = os.path.join(ROOT, "addons")

# Paleta sXtream (tema escuro, acento ciano/roxo).
BG_TOP = (18, 18, 28)
BG_BOTTOM = (34, 20, 48)
ACCENT = (86, 204, 242)
ACCENT2 = (155, 110, 243)
FG = (245, 245, 250)


def _load_font(size):
    for name in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _vertical_gradient(w, h, top, bottom):
    base = Image.new("RGB", (w, h), top)
    draw = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return base


def make_icon(path, size=512):
    img = _vertical_gradient(size, size, BG_TOP, BG_BOTTOM).convert("RGBA")
    draw = ImageDraw.Draw(img)
    cx = cy = size // 2

    # Anel de acento.
    pad = int(size * 0.12)
    draw.ellipse([pad, pad, size - pad, size - pad], outline=ACCENT, width=int(size * 0.025))

    # Triângulo "play" + barra de stream.
    tri = int(size * 0.17)
    draw.polygon([
        (cx - tri + int(size * 0.02), cy - tri),
        (cx - tri + int(size * 0.02), cy + tri),
        (cx + tri, cy),
    ], fill=ACCENT2)

    # Texto "sX".
    font = _load_font(int(size * 0.16))
    label = "sX"
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw / 2 - bbox[0], int(size * 0.70) - th / 2 - bbox[1]),
              label, font=font, fill=FG)

    img.convert("RGB").save(path, "PNG")
    print("icon:", path)


def make_fanart(path, w=1280, h=720):
    img = _vertical_gradient(w, h, BG_TOP, BG_BOTTOM).convert("RGBA")
    draw = ImageDraw.Draw(img)
    # Faixas diagonais sutis de acento.
    for i, color in enumerate((ACCENT, ACCENT2)):
        off = i * 90
        draw.line([(w * 0.6 + off, 0), (w * 0.95 + off, h)], fill=color + (60,), width=40)
    font = _load_font(140)
    draw.text((80, h // 2 - 90), "sXtream", font=font, fill=FG)
    font2 = _load_font(46)
    draw.text((86, h // 2 + 70), "Xtream Codes para o Kodi", font=font2, fill=ACCENT)
    img.convert("RGB").save(path, "JPEG", quality=88)
    print("fanart:", path)


def main():
    plugin = os.path.join(ADDONS, "plugin.video.sxtream")
    make_icon(os.path.join(plugin, "icon.png"))
    make_fanart(os.path.join(plugin, "fanart.jpg"))

    repo = os.path.join(ADDONS, "repository.sxtream")
    if os.path.isdir(repo):
        make_icon(os.path.join(repo, "icon.png"))


if __name__ == "__main__":
    main()
