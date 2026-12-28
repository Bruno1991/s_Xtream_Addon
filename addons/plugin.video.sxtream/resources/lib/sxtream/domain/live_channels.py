"""TV ao vivo: junta as qualidades de um canal e as categorias que só diferem na qualidade.

``merge_live_categories`` segue a regra do app (``mergeLiveCategories`` em ``TextCleaner.kt``).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from sxtream_epg.normalizer import normalize_search_term, strip_accents

from sxtream.domain.models import Category, MediaItem

# O \d* cobre "HD¹" e "FHD2", que os painéis usam para a segunda fonte do mesmo canal.
_QUALITIES: tuple[tuple[int, str, re.Pattern[str]], ...] = (
    (4, "4K", re.compile(r"\b(?:4K|UHD|2160P)\d*\b", re.IGNORECASE)),
    (3, "FHD", re.compile(r"\b(?:FULL\s*HD|FHD|1080P)\d*\b", re.IGNORECASE)),
    (2, "HD", re.compile(r"\b(?:HD|720P)\d*\b", re.IGNORECASE)),
    (1, "SD", re.compile(r"\b(?:SD|480P|360P)\d*\b", re.IGNORECASE)),
)
_CODEC = re.compile(r"\b(?:H\.?26[45]|HEVC|AVC)\b", re.IGNORECASE)
_BADGES = re.compile(
    "|".join(pattern.pattern for _rank, _label, pattern in _QUALITIES)
    + "|"
    + _CODEC.pattern
    + r"|\b[56]0\s*FPS\b|\bHDR\b|\bRAW\b",
    re.IGNORECASE,
)
_COUNTRY_PREFIX = re.compile(
    r"^(?:\[(?:BR|PT|LATAM)\]\s*[:|\-–—]?\s*|(?:BR|PT|LATAM)\s*[:|\-–—]\s*)+"
)
_CATEGORY_PREFIX = re.compile(r"^(?:CANAIS|CANAL|TV)\s*(?:[:|\-–—/•·]\s*)+", re.IGNORECASE)
_EMPTY_BRACKETS = re.compile(r"\[\s*\]|\(\s*\)")
_EDGES = " •·-–—|:"

_QUALITY_LIMITS = {"4k": 4, "fhd": 3, "hd": 2, "sd": 1}
# Automática fica em Full HD: 4K trava em boa parte dos Fire Stick e TV Box.
_AUTO_LIMIT = 3
_MINIMUM_MBPS = {4: 18.0, 3: 8.0, 2: 3.5, 1: 1.2}


@dataclass(frozen=True)
class LiveCategory:
    """Categoria exibida e as categorias do painel que ela reúne."""

    name: str
    members: tuple[Category, ...]

    @property
    def category_id(self) -> str:
        return self.members[0].category_id


def _source(item: MediaItem) -> str:
    return strip_accents(item.source_name or item.name)


def variant_quality(item: MediaItem) -> tuple[int, str]:
    """Nível (0 = não informado) e rótulo da qualidade anunciada no nome do canal."""
    source = _source(item)
    for rank, label, pattern in _QUALITIES:
        if pattern.search(source):
            return rank, label
    codec = _CODEC.search(source)
    return 0, codec.group().upper().replace(".", "") if codec else ""


def display_name(item: MediaItem) -> str:
    """Nome com a qualidade, para telas que mostram um canal exato (favoritos)."""
    label = variant_quality(item)[1]
    return f"{item.name} {label}" if label else item.name


def group_variants(items: Sequence[MediaItem]) -> list[tuple[MediaItem, ...]]:
    """Reúne "ESPN FHD", "ESPN HD" e "ESPN SD" em um canal por categoria, na ordem recebida.

    Nomes repetidos sem marca de qualidade ("JOGO", "JOGO") são transmissões diferentes e
    ficam separados.
    """
    groups: dict[tuple[str, str], list[MediaItem]] = {}
    for item in items:
        key = normalize_search_term(_BADGES.sub(" ", _source(item)))
        groups.setdefault((item.category_id, key or item.item_id), []).append(item)

    channels: list[tuple[MediaItem, ...]] = []
    for group in groups.values():
        tagged = [item for item in group if _BADGES.search(_source(item))]
        untagged = [item for item in group if item not in tagged]
        if len(untagged) == 1:
            tagged += untagged
            untagged = []
        if tagged:
            tagged.sort(key=lambda item: (-variant_quality(item)[0], item.item_id))
            channels.append(tuple(tagged))
        channels.extend((item,) for item in untagged)
    return channels


def choose_live_variant(
    variants: Sequence[MediaItem],
    max_quality: str = "auto",
    bandwidth_limit_mbps: float = 0.0,
) -> MediaItem:
    """Melhor qualidade dentro do limite; sem nenhuma dentro dele, a mais leve que houver."""
    if not variants:
        raise ValueError("Canal sem variantes de reprodução")
    limit = _QUALITY_LIMITS.get(max_quality.lower(), _AUTO_LIMIT)
    if bandwidth_limit_mbps > 0:
        usable = bandwidth_limit_mbps * 0.70
        limit = min(
            limit, max((r for r, need in _MINIMUM_MBPS.items() if need <= usable), default=1)
        )

    def rank(item: MediaItem) -> int:
        return variant_quality(item)[0]

    allowed = [item for item in variants if rank(item) <= limit]
    return max(allowed, key=rank) if allowed else min(variants, key=rank)


def _category_title(raw: str) -> str:
    title = _CATEGORY_PREFIX.sub("", _COUNTRY_PREFIX.sub("", raw.strip()))
    without_badges = _EMPTY_BRACKETS.sub("", _BADGES.sub("", title))
    clean = " ".join(without_badges.split()).strip(_EDGES)
    return clean or " ".join(title.split()).strip(_EDGES) or raw.strip()


def merge_live_categories(
    categories: Sequence[Category], is_adult: Callable[[str], bool]
) -> list[LiveCategory]:
    """Une "Canais | SBT", "SBT H265" e "SBT Full HD"; adulta nunca se mistura com comum."""
    groups: dict[tuple[bool, str], list[Category]] = {}
    for category in categories:
        key = normalize_search_term(_category_title(category.name)) or category.category_id
        groups.setdefault((is_adult(category.name), key), []).append(category)
    return [LiveCategory(_category_title(group[0].name), tuple(group)) for group in groups.values()]


def move_to_category(item: MediaItem, category_id: str, origin_name: str) -> MediaItem:
    """Põe o canal na categoria exibida; sem marca própria, herda a da original ("SBT H265")."""
    source = item.source_name or item.name
    if not _BADGES.search(_source(item)):
        source = " ".join([source, *(m.group() for m in _BADGES.finditer(origin_name))])
    return replace(item, category_id=category_id, source_name=source)
