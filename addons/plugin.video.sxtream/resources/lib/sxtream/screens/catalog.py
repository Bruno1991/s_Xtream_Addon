"""Telas do catálogo: início, seções, categorias, busca e favoritos."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from sxtream.access import close_directory, lock_adult, unlock_directory, wants_adult
from sxtream.app.services import AppContainer
from sxtream.app.sync import ensure_categories_loaded, ensure_streams_loaded
from sxtream.domain.models import MediaItem
from sxtream.events import notify_addon_in_use
from sxtream.navigation_contract import HOME_ENTRIES, KIDS_HOME_ENTRIES, SECTION_FIXED_ENTRIES
from sxtream.parental import is_restricted
from sxtream.routing import Request
from sxtream.ui.cards import (
    icon_path,
    item_icon,
    render_live_channels,
    render_media_items,
)


def show_home(request: Request, app: AppContainer, fanart: str) -> None:
    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    notify_addon_in_use()
    view_mode = getattr(app, "preferred_view_mode", 54)
    init_directory(request.handle, "movies")

    for label, action, section, scope, filename in (
        KIDS_HOME_ENTRIES if app.is_kids else HOME_ENTRIES
    ):
        url = request.url(action=action, section=section) if section else request.url(action=action)
        add_folder(
            request.handle,
            label,
            url,
            icon=icon_path(scope, filename),
            fanart=fanart,
            is_folder=action == "section",
            media_type="video",
        )
    # Sem cache: o menu muda conforme o perfil.
    finish_directory(request.handle, content="movies", view_mode=view_mode, cache=False)


def show_section(request: Request, app: AppContainer, section: str, fanart: str) -> None:
    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    notify_addon_in_use()
    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"
    init_directory(request.handle, content_type)

    for label, action, scope, filename in SECTION_FIXED_ENTRIES:
        add_folder(
            request.handle,
            label,
            request.url(action=action, section=section),
            icon=icon_path(scope, filename),
            fanart=fanart,
            # Buscar é ação: como pasta, o Kodi descartaria o Container.Update dos resultados.
            is_folder=action != "search",
            media_type="video",
        )

    ensure_categories_loaded(app, section)
    categories = app.live_categories() if section == "live" else app.categories(section)
    folder_icon = icon_path("common", "folder.png")
    for cat in categories:
        add_folder(
            request.handle,
            cat.name,
            request.url(
                action="category",
                section=section,
                category_id=cat.category_id,
                category_name=cat.name,
            ),
            icon=folder_icon,
            fanart=fanart,
            is_folder=True,
            media_type="video",
        )

    finish_directory(request.handle, content=content_type, view_mode=view_mode)


def show_category(
    request: Request,
    app: AppContainer,
    section: str,
    category_id: str,
    fanart: str,
    category_name: str = "",
) -> None:
    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    notify_addon_in_use()
    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"
    init_directory(request.handle, content_type)

    adult = is_restricted(category_name=category_name)
    if adult and not unlock_directory(request.handle, category_name or "Categoria Adulta"):
        return

    if section == "live":
        category = app.live_category(category_id)
        for member in category.members:
            ensure_streams_loaded(app, section, member.category_id)
        channels = {variants[0].item_id: variants for variants in app.live_channels_in(category)}
        items = [variants[0] for variants in channels.values()]
    else:
        ensure_streams_loaded(app, section, category_id)
        items = app.catalog.get_media_items(section, category_id)

    shown: Sequence[MediaItem] | None = items
    if not adult:  # título adulto em categoria comum
        shown = lock_adult(request, app, section, items, fanart)
        if shown is None:
            return

    if not items:
        add_folder(
            request.handle,
            "Nenhum canal/conteúdo disponível",
            "",
            icon=item_icon(section, ""),
            fanart=fanart,
            is_folder=False,
            media_type="video",
        )
    elif section == "live":
        render_live_channels(request, app, [channels[item.item_id] for item in shown], fanart)
    else:
        render_media_items(request, app, section, shown, fanart)

    finish_directory(
        request.handle,
        content=content_type,
        view_mode=view_mode,
        cache=not (adult or wants_adult(request)),
    )


def show_search(request: Request, app: AppContainer, section: str, fanart: str) -> None:
    import xbmc

    from sxtream.ui.directory import finish_directory, init_directory

    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"

    query = request.params.get("query", "").strip()
    if not query:
        keyboard = xbmc.Keyboard("", "Buscar...")
        keyboard.doModal()
        if keyboard.isConfirmed():
            query = keyboard.getText().strip()
        if not query:
            close_directory(request.handle)
            return

    if request.handle < 0:
        search_url = request.url(action="search", section=section, query=query)
        xbmc.executebuiltin(f"Container.Update({search_url})")
        return

    init_directory(request.handle, content_type)
    items = app.search(section, query)
    if not items:
        from sxtream_core.notifications import notify_info

        notify_info("sXtream", f"Nada encontrado para '{query}'")
    request = replace(request, params={**request.params, "query": query})
    shown = lock_adult(request, app, section, items, fanart)
    if shown is None:
        return
    if section == "live":
        render_live_channels(request, app, app.live_channels(shown), fanart)
    else:
        render_media_items(request, app, section, shown, fanart)
    finish_directory(
        request.handle, content=content_type, view_mode=view_mode, cache=not wants_adult(request)
    )


def show_favorites(request: Request, app: AppContainer, section: str, fanart: str) -> None:
    from sxtream.ui.directory import finish_directory, init_directory

    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"
    init_directory(request.handle, content_type)

    items = app.catalog.get_favorites(section)
    shown = lock_adult(request, app, section, items, fanart)
    if shown is None:
        return
    if section == "live":
        render_live_channels(request, app, [(item,) for item in shown], fanart, exact=True)
    else:
        render_media_items(request, app, section, shown, fanart)
    finish_directory(
        request.handle, content=content_type, view_mode=view_mode, cache=not wants_adult(request)
    )
