"""Itens das listas do sRadio: imagens, textos e menus."""

from __future__ import annotations

from typing import Any

from .favorites import FavoritesManager
from .routing import Request

_FOLDER_ICON_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...], str], ...] = (
    (("music",), ("música", "musica"), "musica.png"),
    (("podcast",), ("podcast",), "podcast.png"),
    (("sport",), ("esporte",), "esportes.png"),
    (("talk",), ("notícia", "noticia"), "noticias.png"),
    (("local",), ("local",), "local.png"),
    (("best",), ("alta",), "alta.png"),
    (("lang",), ("idioma",), "idioma.png"),
    (("r101223",), ("brasil",), "brasil.png"),
    (("r0",), ("localização", "mundo"), "mundo.png"),
)


def icon_path(scope: str, filename: str) -> str:
    try:
        from sxtream_core.artwork import artwork_path

        return artwork_path(scope, filename)
    except Exception:
        return ""


def sradio_fanart() -> str:
    import os

    try:
        import xbmcaddon
        import xbmcvfs

        addon = xbmcaddon.Addon("plugin.audio.sradio")
        path = os.path.join(addon.getAddonInfo("path"), "fanart.jpg")
        return xbmcvfs.translatePath(path)
    except Exception:
        return os.path.join("addons", "plugin.audio.sradio", "fanart.jpg")


def folder_icon_for(url: str, title: str) -> str:
    low_url = (url or "").lower()
    low_title = (title or "").lower()
    for url_tokens, title_tokens, icon_name in _FOLDER_ICON_RULES:
        if any(tok in low_url for tok in url_tokens) or any(
            tok in low_title for tok in title_tokens
        ):
            return icon_path("common", icon_name)
    return icon_path("common", "folder.png")


def station_plot(
    name: str,
    subtext: str = "",
    category: str = "",
    fmt: Any = "",
    bitrate: Any = "",
    live_stream: bool = False,
) -> str:
    lines = [name]
    if subtext:
        lines.append(subtext)
    details: list[str] = []
    if live_stream:
        details.append("Transmissão oficial ao vivo.")
    if category and not live_stream:
        details.append(f"Categoria: {category}")
    if fmt:
        details.append(f"Formato: {str(fmt).upper() if live_stream else fmt}")
    if bitrate:
        details.append(f"Bitrate: {bitrate} kbps")
    if details:
        lines.append("")
        lines.extend(details)
    return "\n".join(lines)


def set_video_metadata(
    item: Any,
    title: str,
    artist: str = "",
    genre: str = "",
    plot: str = "",
) -> None:
    try:
        tag = item.getVideoInfoTag()
        if hasattr(tag, "setTitle"):
            tag.setTitle(title)
        if artist and hasattr(tag, "setArtists"):
            tag.setArtists([artist])
        if genre and hasattr(tag, "setGenres"):
            tag.setGenres([genre])
        if plot and hasattr(tag, "setPlot"):
            tag.setPlot(plot)
        if hasattr(tag, "setMediaType"):
            tag.setMediaType("video")
        if hasattr(tag, "setTagLine"):
            tag.setTagLine("Rádio ao Vivo - sRadio")
        return
    except Exception:
        pass

    try:
        info: dict[str, Any] = {
            "title": title,
            "plot": plot,
            "mediatype": "video",
            "tagline": "Rádio ao Vivo - sRadio",
        }
        if artist:
            info["artist"] = [artist]
        if genre:
            info["genre"] = [genre]
        item.setInfo("video", info)
    except Exception:
        pass


def add_directory_item(
    handle: int,
    label: str,
    url: str,
    icon: str = "",
    fanart: str = "",
    thumb: str = "",
    poster: str = "",
    is_folder: bool = True,
    is_playable: bool = False,
    title: str = "",
    artist: str = "",
    genre: str = "",
    plot: str = "",
    context_menu: list[tuple[str, str]] | None = None,
) -> None:
    import xbmcgui
    import xbmcplugin

    item = xbmcgui.ListItem(label=label, offscreen=True)
    art: dict[str, str] = {}
    if icon:
        art["icon"] = icon
    if thumb or icon:
        art["thumb"] = thumb or icon
    if poster or icon:
        art["poster"] = poster or icon
    if fanart:
        art["fanart"] = fanart

    item.setArt(art)

    set_video_metadata(
        item=item,
        title=title or label,
        artist=artist,
        genre=genre,
        plot=plot,
    )

    if is_playable:
        item.setProperty("IsPlayable", "true")
        item.setProperty("KeepAlive", "true")

    if context_menu:
        item.addContextMenuItems(context_menu)

    from sxtream_core.views import mark_infowall_item

    mark_infowall_item(item)

    xbmcplugin.addDirectoryItem(handle, url, item, isFolder=is_folder)


def finish_directory(handle: int, content: str = "videos") -> None:
    import xbmcplugin

    xbmcplugin.setContent(handle, content)
    xbmcplugin.endOfDirectory(handle, succeeded=True, updateListing=False, cacheToDisc=True)

    from sxtream_core.views import force_infowall

    force_infowall(handle, "plugin://plugin.audio.sradio%")


def render_station_item(
    request: Request,
    station: dict[str, Any],
    favorites: FavoritesManager,
    fanart: str,
) -> None:
    guide_id = station.get("guide_id", "")
    name = station.get("name", "Rádio")
    subtext = station.get("subtext", "")
    logo = station.get("logo") or icon_path("common", "radio.png")
    cat = station.get("category", "")
    bitrate = (
        station.get("bitrate") or station.get("stream_bitrate") or station.get("declared_bitrate")
    )
    fmt = station.get("declared_formats") or station.get("stream_media_type")

    badge = f" [{fmt.upper()} {bitrate}k]" if fmt and bitrate else ""
    label = f"{name}{badge}"

    is_fav = favorites.is_favorite(guide_id)
    fav_text = "Remover dos Favoritos" if is_fav else "Adicionar aos Favoritos"
    fav_action = request.url(
        action="toggle_fav",
        guide_id=guide_id,
        name=name,
        subtext=subtext,
        logo=logo,
        cat=cat,
    )
    play_url = request.url(
        action="play",
        guide_id=guide_id,
        name=name,
        subtext=subtext,
        logo=logo,
        cat=cat,
    )

    add_directory_item(
        handle=request.handle,
        label=label,
        url=play_url,
        icon=logo,
        thumb=logo,
        poster=logo,
        fanart=fanart,
        is_folder=False,
        is_playable=True,
        title=name,
        artist=subtext or cat,
        genre=cat,
        plot=station_plot(name, subtext, cat, fmt, bitrate),
        context_menu=[(fav_text, f"RunPlugin({fav_action})")],
    )
