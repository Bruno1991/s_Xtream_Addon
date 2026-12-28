"""Manipulador de diretórios e itens de interface do Kodi com suporte nativo ao modo InfoWall."""

from __future__ import annotations

import contextlib

INFOWALL_VIEW_MODE = 54


def add_folder(
    handle: int,
    label: str,
    url: str,
    icon: str = "",
    fanart: str = "",
    poster: str = "",
    banner: str = "",
    clearlogo: str = "",
    landscape: str = "",
    thumb: str = "",
    is_folder: bool = True,
    context_menu: list[tuple[str, str]] | None = None,
    plot: str = "",
    is_playable: bool = False,
    media_type: str = "video",
    year: int | str | None = None,
    rating: float | None = None,
    duration: int | None = None,
    label2: str = "",
    properties: dict[str, str] | None = None,
) -> None:
    """Adiciona um item ao diretório Kodi preenchendo poster e thumb para o InfoWall."""
    import xbmcgui
    import xbmcplugin

    if is_folder and not icon:
        from sxtream_core.artwork import common_art

        icon = common_art("folder.png")

    try:
        item = xbmcgui.ListItem(label=label, label2=label2, offscreen=True)
    except TypeError:
        item = xbmcgui.ListItem(label=label, offscreen=True)
        if label2:
            with contextlib.suppress(Exception):
                item.setLabel2(label2)

    art: dict[str, str] = {}
    if icon:
        art["icon"] = icon

    effective_thumb = thumb or icon or poster
    if effective_thumb:
        art["thumb"] = effective_thumb

    if poster:
        art["poster"] = poster
        art["keyart"] = poster
        if media_type in {"tvshow", "season"}:
            art["tvshow.poster"] = poster
            art["season.poster"] = poster
    elif media_type in {"movie", "tvshow", "season"} and icon:
        art["poster"] = icon
        art["keyart"] = icon
        if media_type in {"tvshow", "season"}:
            art["tvshow.poster"] = icon
            art["season.poster"] = icon
    elif media_type == "episode" and effective_thumb:
        art["poster"] = effective_thumb
        art["keyart"] = effective_thumb
        art["still"] = effective_thumb

    if fanart:
        art["fanart"] = fanart
    if landscape:
        art["landscape"] = landscape
    elif fanart:
        art["landscape"] = fanart

    if clearlogo:
        art["clearlogo"] = clearlogo
    elif icon and not poster and media_type == "video":
        art["clearlogo"] = icon

    if banner:
        art["banner"] = banner

    item.setArt(art)

    info_dict = {
        "title": label,
        "plot": plot or label,
        "mediatype": media_type,
    }
    if year:
        with contextlib.suppress(Exception):
            info_dict["year"] = int(year)
    if rating:
        with contextlib.suppress(Exception):
            info_dict["rating"] = float(rating)
    if duration:
        with contextlib.suppress(Exception):
            info_dict["duration"] = int(duration)

    with contextlib.suppress(Exception):
        item.setInfo("video", info_dict)

    if is_playable:
        item.setProperty("IsPlayable", "true")

    # Propriedades de skin para fixar visualização InfoWall / Poster (compartilhado no core)
    from sxtream_core.views import mark_infowall_item

    mark_infowall_item(item)

    for key, value in (properties or {}).items():
        item.setProperty(str(key), str(value))

    if context_menu:
        item.addContextMenuItems(context_menu)

    xbmcplugin.addDirectoryItem(handle=handle, url=url, listitem=item, isFolder=is_folder)


def init_directory(handle: int, content: str = "movies") -> None:
    """Inicializa o diretório definindo o tipo de conteúdo antes de adicionar itens."""
    import xbmcplugin

    with contextlib.suppress(Exception):
        xbmcplugin.setContent(handle, content)


def finish_directory(
    handle: int,
    content: str = "movies",
    view_mode: int = INFOWALL_VIEW_MODE,
    cache: bool = True,
) -> None:
    """Finaliza o diretório aplicando InfoWall 54.

    ``cache=False`` para lista aberta com PIN: do cache, o Kodi a reabriria sem pedir de novo.
    """
    import xbmcplugin

    try:
        xbmcplugin.setContent(handle, content)
        xbmcplugin.addSortMethod(handle, xbmcplugin.SORT_METHOD_UNSORTED)
        xbmcplugin.addSortMethod(handle, xbmcplugin.SORT_METHOD_LABEL_IGNORE_THE)
        xbmcplugin.addSortMethod(handle, xbmcplugin.SORT_METHOD_VIDEO_TITLE)
        xbmcplugin.addSortMethod(handle, xbmcplugin.SORT_METHOD_GENRE)
    except Exception:
        pass

    # O cache preserva a pilha navegada sem voltar ao modo List no botão Voltar
    xbmcplugin.endOfDirectory(handle, succeeded=True, cacheToDisc=cache)

    if view_mode:
        from sxtream_core.views import force_infowall

        force_infowall(handle, "plugin://plugin.video.sxtream%")
