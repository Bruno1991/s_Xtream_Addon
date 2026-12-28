"""Reprodução de uma estação."""

from __future__ import annotations

from typing import Any

from .cards import icon_path, set_video_metadata, sradio_fanart, station_plot
from .catalog import RadioCatalog
from .routing import Request

_STREAM_MIMETYPES = {
    "mp3": "audio/mpeg",
    "aac": "audio/aac",
    "ogg": "audio/ogg",
    "hls": "application/x-mpegURL",
}


def stream_mimetype(media_type: str) -> str:
    """Mimetype do stream TuneIn; vazio quando o tipo é desconhecido (o Kodi detecta)."""
    return _STREAM_MIMETYPES.get((media_type or "").strip().lower(), "")


def _open_fullscreen_player(player: Any) -> None:
    """Abre o player em tela cheia com o OSD frontal quando a reprodução já começou.

    setResolvedUrl/play retornam antes do stream abrir, e o Kodi recusa a janela de tela
    cheia sem reprodução ativa ou com o diálogo modal "Carregando" aberto (visto no
    kodi.log do emulador); por isso espera as duas condições por até 15 s.
    """
    import xbmc

    monitor = xbmc.Monitor()
    for _ in range(60):
        if player.isPlaying() and not xbmc.getCondVisibility("System.HasActiveModalDialog"):
            break
        if monitor.waitForAbort(0.25):
            return
    else:
        return
    window = "fullscreenvideo" if player.isPlayingVideo() else "visualisation"
    xbmc.executebuiltin(f"ActivateWindow({window})")


def handle_play(request: Request, catalog: RadioCatalog) -> None:
    """Resolve stream dinamicamente e ativa o Player OSD frontal em tela cheia (estilo vídeo)."""
    import xbmc
    import xbmcgui
    import xbmcplugin

    guide_id = request.params.get("guide_id", "")
    param_name = request.params.get("name")
    param_subtext = request.params.get("subtext", "")
    param_logo = request.params.get("logo", "")
    param_cat = request.params.get("cat", "")

    fallback_station = catalog.get_station(guide_id)
    name = param_name or (fallback_station.get("name") if fallback_station else "Rádio ao Vivo")
    subtext = param_subtext or (fallback_station.get("subtext") if fallback_station else "")
    logo = (
        param_logo
        or (fallback_station.get("logo") if fallback_station else "")
        or icon_path("common", "radio.png")
    )
    cat = param_cat or (fallback_station.get("category") if fallback_station else "Rádio")

    try:
        import xbmcaddon

        addon = xbmcaddon.Addon("plugin.audio.sradio")
        preferred_bitrate = str(addon.getSetting("preferred_bitrate") or "highest")
    except Exception:
        preferred_bitrate = "highest"

    stream_info = catalog.resolve_station_stream(
        guide_id,
        fallback_station,
        preferred_bitrate=preferred_bitrate,
    )

    if not stream_info or not stream_info.get("url"):
        from sxtream_core.notifications import notify_error

        notify_error("sRadio", f"Stream indisponível para {name}")
        if request.handle >= 0:
            xbmcplugin.setResolvedUrl(request.handle, False, xbmcgui.ListItem(offscreen=True))
        return

    stream_url = stream_info["url"]
    bitrate = stream_info.get("bitrate") or ""
    media_type = stream_info.get("media_type") or "mp3"
    fanart_path = sradio_fanart()

    item = xbmcgui.ListItem(label=name, path=stream_url, offscreen=True)
    mimetype = stream_mimetype(media_type)
    if mimetype:
        item.setContentLookup(False)
        item.setMimeType(mimetype)
    item.setArt(
        {
            "icon": logo,
            "thumb": logo,
            "poster": logo,
            "fanart": fanart_path,
            "clearlogo": logo,
        }
    )

    set_video_metadata(
        item=item,
        title=name,
        artist=subtext or cat,
        genre=cat,
        plot=station_plot(name, subtext, cat, media_type, bitrate, live_stream=True),
    )
    item.setProperty("IsPlayable", "true")
    item.setProperty("KeepAlive", "true")

    player = xbmc.Player()
    if request.handle >= 0:
        xbmcplugin.setResolvedUrl(request.handle, True, item)
    else:
        player.play(stream_url, item)

    _open_fullscreen_player(player)
