# -*- coding: utf-8 -*-
"""Gera icon.png (512x512) e fanart.jpg (1280x720) dos addons.

Usa as artes oficiais do app irmão sXtream (s_Xtream_App) quando disponíveis:
- icon: composição do ícone adaptativo (ic_launcher_bg + ic_launcher_fg);
- fanart: o banner 16:9 oficial.
Se as artes do app não forem encontradas, cai para uma arte desenhada simples.

Uso:
  python scripts/generate-icons.py
  SXTREAM_APP=/caminho/para/s_Xtream_App python scripts/generate-icons.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = os.path.join(ROOT, "addons")

# Onde procurar o app sXtream (irmão no mesmo workspace).
APP_CANDIDATES = [
    os.environ.get("SXTREAM_APP", ""),
    os.path.join(os.path.dirname(ROOT), "s_Xtream_App"),
]


def _app_res():
    for base in APP_CANDIDATES:
        if not base:
            continue
        res = os.path.join(base, "apps", "android", "src", "main", "res")
        if os.path.isdir(res):
            return res
    return None


def icon_from_app(res, size=512):
    bg = Image.open(os.path.join(res, "drawable-nodpi", "ic_launcher_bg.png")).convert("RGBA")
    fg = Image.open(os.path.join(res, "drawable-nodpi", "ic_launcher_fg.png")).convert("RGBA")
    if fg.size != bg.size:
        fg = fg.resize(bg.size, Image.LANCZOS)
    return Image.alpha_composite(bg, fg).resize((size, size), Image.LANCZOS).convert("RGB")


def fanart_from_app(res, w=1280, h=720):
    for rel in (
        "drawable-xxxhdpi/banner.png",
        "drawable-xxhdpi/banner.png",
        "drawable-xhdpi/banner.png",
    ):
        path = os.path.join(res, *rel.split("/"))
        if os.path.exists(path):
            return Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS)
    return None


# ----- fallback desenhado (sem as artes do app) -----------------------------


def _grad(w, h, top=(18, 18, 28), bottom=(34, 20, 48)):
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line(
            [(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        )
    return img


def _font(size):
    for n in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def icon_fallback(size=512):
    img = _grad(size, size)
    d = ImageDraw.Draw(img)
    f = _font(int(size * 0.3))
    label = "sX"
    b = d.textbbox((0, 0), label, font=f)
    d.text(
        ((size - (b[2] - b[0])) / 2 - b[0], (size - (b[3] - b[1])) / 2 - b[1]),
        label,
        font=f,
        fill=(245, 245, 250),
    )
    return img


def fanart_fallback(w=1280, h=720):
    img = _grad(w, h)
    d = ImageDraw.Draw(img)
    f = _font(140)
    d.text((80, h // 2 - 90), "sXtream", font=f, fill=(245, 245, 250))
    return img


def main():
    res = _app_res()
    if res:
        print("artes do app sXtream:", res)
        icon = icon_from_app(res)
        fan = fanart_from_app(res) or fanart_fallback()
    else:
        print("app sXtream não encontrado; usando arte desenhada (fallback)")
        icon = icon_fallback()
        fan = fanart_fallback()

    plugin = os.path.join(ADDONS, "plugin.video.sxtream")
    icon.save(os.path.join(plugin, "icon.png"), "PNG")
    fan.save(os.path.join(plugin, "fanart.jpg"), "JPEG", quality=90)
    print("icon.png / fanart.jpg gerados")

    repo = os.path.join(ADDONS, "repository.sxtream")
    if os.path.isdir(repo):
        icon.save(os.path.join(repo, "icon.png"), "PNG")
        print("repository icon.png gerado")


if __name__ == "__main__":
    main()
