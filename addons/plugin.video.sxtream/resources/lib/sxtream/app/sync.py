"""Sincronização otimizada do catálogo Xtream com o banco SQLite local."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from sxtream_epg import clean_channel_title, normalize_channel_name, normalize_search_term

from sxtream.domain.catalog import first_backdrop
from sxtream.domain.models import Category, MediaItem

if TYPE_CHECKING:
    from sxtream.app.services import AppContainer

_CATEGORY_ACTIONS = {
    "live": "get_live_categories",
    "vod": "get_vod_categories",
    "series": "get_series_categories",
}
_STREAM_ACTIONS = {
    "live": "get_live_streams",
    "vod": "get_vod_streams",
    "series": "get_series",
}
SECTION_TITLES = {"live": "TV ao Vivo", "vod": "Filmes", "series": "Séries"}
_UPSERT_CHUNK_SIZE = 500


def _parse_categories(media_type: str, generation_id: int, data: object) -> list[Category]:
    if not isinstance(data, list):
        return []

    categories = []
    for item in data:
        if not isinstance(item, dict):
            continue
        category_id = str(item.get("category_id", "")).strip()
        name = str(item.get("category_name", "")).strip()
        parent_id = str(item.get("parent_id", "0"))

        if category_id and name:
            categories.append(
                Category(
                    category_id=category_id,
                    name=name,
                    parent_id=parent_id,
                    media_type=media_type,
                    generation_id=generation_id,
                )
            )
    return categories


def _parse_streams(
    media_type: str,
    generation_id: int,
    data: object,
    default_category_id: str = "",
) -> list[MediaItem]:
    if not isinstance(data, list):
        return []

    items = []
    for item in data:
        if not isinstance(item, dict):
            continue

        item_id = str(item.get("stream_id") or item.get("series_id") or "").strip()
        source_name = str(item.get("name") or item.get("title") or "").strip()
        name = clean_channel_title(source_name) if media_type == "live" else source_name
        normalized_name = (
            normalize_channel_name(source_name)
            if media_type == "live"
            else normalize_search_term(source_name)
        )
        raw_cat = str(item.get("category_id") or "").strip()
        category_id = (
            raw_cat if (raw_cat and raw_cat != "0") else (default_category_id or raw_cat or "0")
        )

        icon = str(
            item.get("stream_icon")
            or item.get("logo")
            or item.get("icon")
            or item.get("cover")
            or item.get("movie_image")
            or ""
        ).strip()
        fanart = str(item.get("fanart") or "").strip()
        if not fanart and media_type in {"vod", "series"}:
            fanart = first_backdrop(item.get("backdrop_path"))

        extension = str(item.get("container_extension", "")).strip()
        plot = str(item.get("plot", "")).strip()
        epg_id = str(item.get("epg_channel_id") or item.get("tvg_id") or "").strip()

        if item_id and source_name and name:
            items.append(
                MediaItem(
                    media_type=media_type,
                    item_id=item_id,
                    name=name,
                    category_id=category_id,
                    icon=icon,
                    fanart=fanart,
                    extension=extension,
                    plot=plot,
                    epg_id=epg_id,
                    source_name=source_name,
                    normalized_name=normalized_name,
                    generation_id=generation_id,
                )
            )
    return items


def _upsert_items_in_chunks(app: AppContainer, items: list[MediaItem]) -> None:
    for offset in range(0, len(items), _UPSERT_CHUNK_SIZE):
        app.catalog.upsert_media_items(items[offset : offset + _UPSERT_CHUNK_SIZE])


def ensure_categories_loaded(app: AppContainer, section: str) -> None:
    """Carrega sob demanda as categorias da seção para o SQLite se ainda não existirem."""
    if app.catalog.get_categories(section):
        return  # o serviço atualiza em segundo plano; a tela não espera o painel

    if not app.xtream.is_configured:
        from sxtream_core.notifications import notify_info

        notify_info("sXtream", "Configure os dados do Xtream nas configurações")
        return

    action = _CATEGORY_ACTIONS.get(section, "")
    if not action:
        return

    try:
        raw_cats = app.xtream.request(action)
        parsed = _parse_categories(section, int(time.time()), raw_cats)
        if parsed:
            app.catalog.upsert_categories(parsed)
    except Exception as exc:
        from sxtream_core.notifications import notify_error, sanitize_error_message

        notify_error("sXtream", f"Erro ao obter categorias: {sanitize_error_message(exc)}")


def ensure_streams_loaded(app: AppContainer, section: str, category_id: str) -> None:
    """Carrega sob demanda as mídias de uma categoria específica para o SQLite."""
    if app.catalog.has_media_items(section, category_id) or not app.xtream.is_configured:
        return

    action = _STREAM_ACTIONS.get(section, "")
    if not action:
        return

    try:
        raw_streams = app.xtream.request(action, category_id=category_id)
        parsed = _parse_streams(
            section,
            int(time.time()),
            raw_streams,
            default_category_id=category_id,
        )
        if parsed:
            _upsert_items_in_chunks(app, parsed)
    except Exception as exc:
        from sxtream_core.notifications import notify_error, sanitize_error_message

        notify_error("sXtream", f"Erro ao carregar mídias: {sanitize_error_message(exc)}")


def sync_section_catalog(
    app: AppContainer,
    section: str,
    raw_streams: object | None = None,
) -> dict[str, int]:
    """Atualiza uma seção inteira; resposta ruim do painel gera erro e não apaga nada."""
    generation_id = int(time.time())
    raw_categories = app.xtream.request(_CATEGORY_ACTIONS[section])
    if raw_streams is None:
        raw_streams = app.xtream.request(_STREAM_ACTIONS[section])
    # Conta vencida ou painel com defeito responde um objeto no lugar da lista.
    if not isinstance(raw_categories, list) or not isinstance(raw_streams, list):
        raise ValueError("O provedor não devolveu a lista")

    categories = _parse_categories(section, generation_id, raw_categories)
    streams = _parse_streams(section, generation_id, raw_streams)
    # Vazio só vale para quem nunca teve conteúdo nesta seção (plano sem séries, por exemplo).
    if (not categories and app.catalog.get_categories(section)) or (
        not streams and app.catalog.has_media_items(section)
    ):
        raise ValueError("O provedor devolveu a lista vazia")

    app.catalog.upsert_categories(categories)
    _upsert_items_in_chunks(app, streams)
    app.catalog.clean_obsolete_categories(section, generation_id)
    app.catalog.clean_obsolete_items(section, generation_id)
    app.catalog.mark_catalog_synced(section, generation_id)
    app.catalog.optimize()
    return {"category_count": len(categories), "stream_count": len(streams)}


def sync_full_catalog(app: AppContainer) -> bool:
    """Sincroniza todas as seções com barra de progresso; a falha de uma não para as outras."""
    from sxtream_core.notifications import notify_error, sanitize_error_message

    if not app.xtream.is_configured:
        notify_error("sXtream", "Preencha URL, Usuário e Senha nas configurações")
        return False

    import xbmcgui

    dialog = xbmcgui.DialogProgress()
    dialog.create("sXtream", "Sincronizando Catálogo Completo...")
    failures = []
    try:
        for index, (section, title) in enumerate(SECTION_TITLES.items()):
            if dialog.iscanceled():
                return False
            dialog.update(index * 100 // len(SECTION_TITLES), f"Atualizando {title}...")
            try:
                sync_section_catalog(app, section)
            except Exception as exc:
                failures.append(f"{title}: {sanitize_error_message(exc)}")
        if failures:
            notify_error("sXtream", f"Falha na sincronização. {' | '.join(failures)}")
            return False
        dialog.update(100, "Catálogo sincronizado com sucesso!")
        time.sleep(0.5)
        return True
    finally:
        dialog.close()
