"""TV ao vivo: junta as qualidades de um canal e as categorias que só diferem na qualidade.

``merge_live_categories`` segue a regra do app (``mergeLiveCategories`` em ``TextCleaner.kt``).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import NamedTuple

from sxtream_epg.normalizer import QUALITY_TAGS, strip_accents

from sxtream.domain.models import Category, MediaItem

_QUALITIES: tuple[tuple[int, str, re.Pattern[str]], ...] = (
    (4, "4K", re.compile(r"\b(?:4K|UHD|2160P)\d*\b", re.IGNORECASE)),
    (3, "FHD", re.compile(r"\b(?:FULL\s*HD|FHD|1080P)\d*\b", re.IGNORECASE)),
    (2, "HD", re.compile(r"\b(?:HD|720P)\d*\b", re.IGNORECASE)),
    (1, "SD", re.compile(r"\b(?:SD|480P|360P)\d*\b", re.IGNORECASE)),
)
_CODEC = re.compile(r"\b(?:H\.?\s?26[45]|HEVC|AVC)\b", re.IGNORECASE)
_COUNTRY_PREFIX = re.compile(
    r"^(?:\[(?:BR|PT|LATAM)\]\s*[:|\-–—]?\s*|(?:BR|PT|LATAM)\s*[:|\-–—]\s*)+"
)
_CATEGORY_PREFIX = re.compile(r"^(?:CANAIS|CANAL|TV)\s*(?:[:|\-–—/•·]\s*)+", re.IGNORECASE)
_EMPTY_BRACKETS = re.compile(r"\[\s*\]|\(\s*\)")
_SEPARATORS = re.compile(r"[\s\-–—_.,:;|/()\[\]]+")
_EDGES = " •·-–—|:"

_QUALITY_LIMITS = {label.lower(): rank for rank, label, _pattern in _QUALITIES}
# Automática fica em Full HD: 4K trava em boa parte dos Fire Stick e TV Box.
_AUTO_LIMIT = 3
_UNKNOWN_LEVEL = 2
_MINIMUM_MBPS = {4: 18.0, 3: 8.0, 2: 3.5, 1: 1.2}


@dataclass(frozen=True)
class LiveCategory:
    """Categoria exibida e as categorias do painel que ela reúne."""

    name: str
    members: tuple[Category, ...]

    @property
    def category_id(self) -> str:
        return self.members[0].category_id


class _Traits(NamedTuple):
    rank: int
    label: str
    tagged: bool
    key: str  # nome sem marcas nem pontuação; "Paramount+" segue diferente de "Paramount"


@lru_cache(maxsize=4096)
def _read_name(name: str) -> _Traits:
    source = strip_accents(name)
    rank, label = next(
        ((rank, label) for rank, label, pattern in _QUALITIES if pattern.search(source)), (0, "")
    )
    codec = _CODEC.search(source)
    if not label and codec:
        label = re.sub(r"[.\s]", "", codec.group().upper())
    key = _SEPARATORS.sub(" ", QUALITY_TAGS.sub(" ", source).upper()).strip()
    return _Traits(rank, label, bool(QUALITY_TAGS.search(source)), key)


def _traits(item: MediaItem) -> _Traits:
    return _read_name(item.source_name or item.name)


def variant_quality(item: MediaItem) -> tuple[int, str]:
    """Nível (0 = não informado) e rótulo da qualidade anunciada no nome do canal."""
    traits = _traits(item)
    return traits.rank, traits.label


def display_name(item: MediaItem) -> str:
    """Nome com a qualidade, para telas que mostram um canal exato (favoritos)."""
    label = variant_quality(item)[1]
    return f"{item.name} {label}" if label else item.name


def _level(item: MediaItem) -> tuple[int, bool]:
    """Ordem de qualidade; sem resolução informada conta como HD, atrás do HD declarado."""
    rank = variant_quality(item)[0]
    return rank or _UNKNOWN_LEVEL, rank > 0


def group_variants(items: Sequence[MediaItem]) -> list[tuple[MediaItem, ...]]:
    """Reúne "ESPN FHD", "ESPN HD" e "ESPN SD" de uma categoria em um canal, na ordem recebida.

    Nomes repetidos sem marca de qualidade ("JOGO", "JOGO") são transmissões diferentes e
    ficam separados.
    """
    groups: dict[str, list[MediaItem]] = {}
    for item in items:
        groups.setdefault(_traits(item).key or item.item_id, []).append(item)

    channels: list[tuple[MediaItem, ...]] = []
    for group in groups.values():
        untagged = [item for item in group if not _traits(item).tagged]
        if len(untagged) > 1:
            channels.extend((item,) for item in untagged)
            group = [item for item in group if _traits(item).tagged]
        if group:
            channels.append(tuple(sorted(group, key=_level, reverse=True)))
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

    allowed = [item for item in variants if _level(item)[0] <= limit]
    if allowed:
        return max(allowed, key=_level)
    lowest = min(_level(item)[0] for item in variants)
    return max((item for item in variants if _level(item)[0] == lowest), key=_level)


def _category_title(raw: str) -> str:
    title = _CATEGORY_PREFIX.sub("", _COUNTRY_PREFIX.sub("", raw.strip()))
    without_badges = _EMPTY_BRACKETS.sub("", QUALITY_TAGS.sub("", title))
    clean = " ".join(without_badges.split()).strip(_EDGES)
    return clean or " ".join(title.split()).strip(_EDGES) or raw.strip()


def merge_live_categories(
    categories: Sequence[Category], is_adult: Callable[[str], bool]
) -> list[LiveCategory]:
    """Une "Canais | SBT", "SBT H265" e "SBT Full HD"; adulta nunca se mistura com comum."""
    groups: dict[tuple[bool, str], list[Category]] = {}
    for category in categories:
        key = _read_name(_category_title(category.name)).key or category.category_id
        groups.setdefault((is_adult(category.name), key), []).append(category)
    return [LiveCategory(_category_title(group[0].name), tuple(group)) for group in groups.values()]


def inherit_quality(items: Sequence[MediaItem], category_name: str) -> list[MediaItem]:
    """Canal sem marca dentro de "SBT H265" vale como "... H265".

    Nome repetido na categoria não herda: "JOGO" três vezes em "Jogos FHD" são três jogos.
    """
    badges = " ".join(match.group() for match in QUALITY_TAGS.finditer(category_name))
    if not badges:
        return list(items)
    names = Counter(_traits(item).key for item in items)
    return [
        item
        if _traits(item).tagged or names[_traits(item).key] > 1
        else replace(item, source_name=f"{item.source_name or item.name} {badges}")
        for item in items
    ]
