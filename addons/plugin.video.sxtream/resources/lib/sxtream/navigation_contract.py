from __future__ import annotations

# Ordem fixa; não ordenar alfabeticamente nem misturar com conteúdo dinâmico.
HOME_ENTRIES = (
    ("TV ao Vivo", "section", "live", "sxtream", "live.png"),
    ("VOD", "section", "vod", "sxtream", "vod.png"),
    ("Séries", "section", "series", "sxtream", "series.png"),
    ("Sincronizar Dados", "sync", "", "common", "sync.png"),
)

SECTION_FIXED_ENTRIES = (
    ("Buscar", "search", "common", "search.png"),
    ("Favoritos", "favorites", "sxtream", "favoritos.png"),
)

VALID_SECTIONS = frozenset({"live", "vod", "series"})
