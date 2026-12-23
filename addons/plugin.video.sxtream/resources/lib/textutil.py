# -*- coding: utf-8 -*-
"""Limpeza de texto e tags de qualidade, portado do TextCleaner do sXtream."""
from __future__ import annotations

import re
from typing import List, Optional

_QUALITY_TAGS = ["4K", "UHD", "FULL HD", "FHD", "HD", "SD", "H265", "HEVC", "H264"]

_ADULT_WORDS = [
    "adult", "adulto", "xxx", "porn", "+18", "18+", "sex", "erotic", "erotico",
]


def quality_tag(name: str) -> Optional[str]:
    """Extrai a tag de qualidade de um nome de canal/categoria, se houver."""
    upper = (name or "").upper()
    for tag in _QUALITY_TAGS:
        if re.search(r"\b" + re.escape(tag) + r"\b", upper):
            return {"FHD": "FULL HD", "UHD": "4K", "HEVC": "H265"}.get(tag, tag)
    return None


def is_adult(name: str, category_name: str = "") -> bool:
    text = ("%s %s" % (name or "", category_name or "")).lower()
    return any(w in text for w in _ADULT_WORDS)


def clean_name(name: str) -> str:
    """Remove separadores redundantes e espaços duplicados."""
    s = re.sub(r"\s+", " ", (name or "").strip())
    s = s.strip(" |-_")
    return s


def base_category_name(name: str) -> str:
    """Nome de categoria sem a tag de qualidade e sem prefixo 'Canais |'.

    Ex.: 'Canais | SBT H265' -> 'SBT'; 'SBT Full HD' -> 'SBT'.
    """
    s = clean_name(name)
    # Remove prefixos comuns de agrupamento.
    s = re.sub(r"^(canais|canal|channels?)\s*[|:-]\s*", "", s, flags=re.IGNORECASE)
    # Remove a tag de qualidade do fim.
    for tag in _QUALITY_TAGS:
        s = re.sub(r"\s*\b" + re.escape(tag) + r"\b\s*$", "", s, flags=re.IGNORECASE)
    return clean_name(s) or clean_name(name)
