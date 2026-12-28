"""Nomes de canais: limpeza, comparação e nome oficial para casar com o guia."""

from __future__ import annotations

import re
import unicodedata

from sxtream_epg.channel_aliases import (
    BAND_AFFILIATE_TOKENS,
    CHANNEL_ALIASES,
    GLOBO_AFFILIATE_TOKENS,
    RECORD_AFFILIATE_TOKENS,
    SBT_AFFILIATE_TOKENS,
)

COUNTRY_PREFIXES = re.compile(
    r"^(BR|PT|USA|UK|ES|LATAM|INT|EN|AR|CL|UY|CO|MX)\s*[:|\-/.]\s*"
    r"|^\[(BR|PT|USA|UK|ES|LATAM|INT)\]\s*"
    r"|^\((BR|PT|USA|UK|ES|LATAM|INT)\)\s*",
    re.IGNORECASE,
)


SUPERSCRIPTS = str.maketrans(
    {
        "¹": "1",
        "²": "2",
        "³": "3",
        "⁴": "4",
        "⁵": "5",
        "⁶": "6",
        "⁷": "7",
        "⁸": "8",
        "⁹": "9",
        "⁰": "0",
    }
)


# Única lista de marcas de qualidade: o add-on de vídeo também a usa para agrupar canais.
# O \d* cobre "HD¹" e "FHD2", a segunda fonte do mesmo canal.
QUALITY_TAGS = re.compile(
    r"\b(?:(?:4K|UHD|2160P|FULL\s*HD|FHD|1080P|HD|720P|SD|480P|360P)\d*"
    r"|HEVC|AVC|H\.?\s?26[45]|[56]0\s*FPS|HDR|RAW)\b",
    re.IGNORECASE,
)


_REDUNDANCY_TAGS = re.compile(
    r"\[(BACKUP|VIP|ALT|LEG|DUB|OPCAO\s*\d+|OPÇÃO\s*\d+|LOCAL|FAST|STREAM|PLUS)\]"
    r"|\((BACKUP|VIP|ALT|LEG|DUB|OPCAO\s*\d+|OPÇÃO\s*\d+|LOCAL|FAST|STREAM|PLUS)\)"
    r"|\b(BACKUP|ALT|VIP|FAST|STREAM|ONLINE|AO\s*VIVO)\b",
    re.IGNORECASE,
)


_EXTRA_PUNCTUATION = re.compile(r"[\[\](){}_\|#*~^`´'\"«»!?:;]")


_ACRONYMS = frozenset(
    {
        "SP",
        "RJ",
        "MG",
        "RS",
        "PR",
        "SC",
        "BA",
        "PE",
        "CE",
        "DF",
        "GO",
        "ES",
        "MT",
        "MS",
        "PA",
        "AM",
        "HBO",
        "ESPN",
        "CNN",
        "TNT",
        "AXN",
        "GNT",
        "BIS",
        "OFF",
        "TLC",
        "MTV",
        "SBT",
        "BBC",
        "FX",
        "ID",
        "E!",
        "USA",
        "VIVA",
        "MAX",
        "DMAX",
        "AMC",
        "SYFY",
    }
)


_BRANDED_NAMES = {
    "SPORTV": "SporTV",
    "BANDNEWS": "BandNews",
    "GLOOB": "Gloob",
    "GLOOBINHO": "Gloobinho",
    "MEGAPIX": "Megapix",
    "CARTOONITO": "Cartoonito",
    "CINEMAX": "Cinemax",
    "TELECINE": "Telecine",
}


def strip_accents(text: str) -> str:
    if text.isascii():
        return text
    trans = text.translate(SUPERSCRIPTS)
    normalized = unicodedata.normalize("NFKD", trans)
    return "".join(char for char in normalized if not unicodedata.combining(char))


def normalize_search_term(text: str) -> str:
    """Normaliza texto para busca insensível a acentos, maiúsculas e pontuação."""
    if not text:
        return ""
    cleaned = strip_accents(text).upper()
    cleaned = re.sub(r"[^A-Z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def clean_channel_title(raw_name: str) -> str:
    if not raw_name:
        return ""
    name = raw_name.translate(SUPERSCRIPTS)
    name = COUNTRY_PREFIXES.sub("", name.strip())
    name = _REDUNDANCY_TAGS.sub("", name)
    name = QUALITY_TAGS.sub("", name)
    name = _EXTRA_PUNCTUATION.sub(" ", name)
    name = re.sub(r"\s+", " ", name).strip(" -:.")
    if not name:
        return raw_name.strip()

    return " ".join(
        _BRANDED_NAMES.get(
            word.upper(),
            word.upper() if word.upper() in _ACRONYMS else word.capitalize(),
        )
        for word in name.split()
    )


def normalize_channel_name(raw_name: str) -> str:
    if not raw_name:
        return ""
    cleaned = strip_accents(raw_name).upper()
    cleaned = COUNTRY_PREFIXES.sub("", cleaned)
    cleaned = _REDUNDANCY_TAGS.sub("", cleaned)
    cleaned = QUALITY_TAGS.sub("", cleaned)
    cleaned = _EXTRA_PUNCTUATION.sub(" ", cleaned)
    cleaned = re.sub(r"[^A-Z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


_CHANNEL_ALIASES_COMPACT: dict[str, str] = {
    alias_key.replace(" ", ""): canonical for alias_key, canonical in CHANNEL_ALIASES.items()
}


def get_canonical_channel_name(raw_name: str) -> str:
    """Normaliza o nome e resolve aliases e afiliadas para o nome canônico do canal."""
    normalized = normalize_channel_name(raw_name)
    if not normalized:
        return ""

    # 1. Alias direto (O(1))
    direct = CHANNEL_ALIASES.get(normalized)
    if direct:
        return direct

    # 2. Alias sem espaços pré-computado (O(1))
    compact = _CHANNEL_ALIASES_COMPACT.get(normalized.replace(" ", ""))
    if compact:
        return compact

    # 3. Reconhecimento de Afiliadas Regionais e Canais Específicos
    if (
        "GLOBONEWS" in normalized
        or "GLOBO NEWS" in normalized
        or "GNEWS" in normalized
        or "GN NEWS" in normalized
    ):
        return "GLOBONEWS"

    if (
        "GLOBOPLAY NOVELAS" in normalized
        or "GLOBO PLAY NOVELAS" in normalized
        or "GLOBO NOVELAS" in normalized
        or normalized == "GLOBOPLAY"
        or normalized.startswith("GLOBOPLAY ")
    ):
        return "GLOBOPLAY NOVELAS"

    if (
        normalized.startswith(
            (
                "RBS ",
                "NSC ",
                "INTER TV ",
                "INTERTV ",
                "INTEGRACAO ",
                "ITEGRACAO ",
                "AMAZONICA ",
                "GLOBO ",
            )
        )
        or "GAZETA SUL" in normalized
        or normalized == "GLOBO"
        or normalized.endswith(" GLOBO")
        or " GLOBO " in normalized
        or "REDE GLOBO" in normalized
        or "TV GLOBO" in normalized
        or any(tok in normalized for tok in GLOBO_AFFILIATE_TOKENS)
    ):
        return "GLOBO SP"

    if any(tok in normalized for tok in SBT_AFFILIATE_TOKENS):
        return "SBT"

    if "RECORD NEWS" in normalized or "RD NEWS" in normalized:
        return "RECORD NEWS"
    if (
        normalized.startswith("RD ")
        or normalized == "RD TV"
        or any(tok in normalized for tok in RECORD_AFFILIATE_TOKENS)
    ):
        return "RECORD"

    if "BAND NEWS" in normalized or "BANDNEWS" in normalized or "BD NEWS" in normalized:
        return "BAND NEWS"
    if "BAND SPORTS" in normalized or "BANDSPORTS" in normalized or "BD SPORTS" in normalized:
        return "BAND SPORTS"
    if (
        normalized.startswith("BD ")
        or normalized == "BD TV"
        or any(tok in normalized for tok in BAND_AFFILIATE_TOKENS)
    ):
        return "BAND"

    if "SPORTV 2" in normalized or "SPORTV2" in normalized:
        return "SPORTV 2"
    if "SPORTV 3" in normalized or "SPORTV3" in normalized:
        return "SPORTV 3"
    if "SPORTV" in normalized or "SPOR TV" in normalized:
        return "SPORTV"

    if "TELECINE" in normalized or normalized.startswith("TC "):
        for var in ("ACTION", "PIPOCA", "FUN", "TOUCH", "CULT", "PREMIUM"):
            if var in normalized:
                return f"TELECINE {var}"
        return "TELECINE PREMIUM"

    if "PREMIERE" in normalized or "PFC" in normalized:
        for num in ("2", "3", "4", "5", "6", "7", "8"):
            if f" {num}" in normalized or f"_{num}" in normalized or normalized.endswith(num):
                return f"PREMIERE {num}"
        return "PREMIERE CLUBES"

    if "ESPN" in normalized:
        for num in ("2", "3", "4", "5", "6"):
            if f" {num}" in normalized or f"_{num}" in normalized or normalized.endswith(num):
                return f"ESPN {num}"
        return "ESPN"

    if "HBO" in normalized:
        for var in ("2", "FAMILY", "POP", "MUNDI", "SIGNATURE", "XTREME", "PLUS"):
            if var in normalized:
                return f"HBO {var}" if var != "2" else "HBO2"
        return "HBO"

    if "DISCOVERY" in normalized or normalized.startswith("DISC "):
        for var in ("KIDS", "TURBO", "THEATER", "SCIENCE", "WORLD", "HOME HEALTH", "ID"):
            if var in normalized:
                return f"DISCOVERY {var}"
        return "DISCOVERY"

    return normalized
