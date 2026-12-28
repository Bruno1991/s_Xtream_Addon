"""Abrir um canal, filme ou episódio no player, com o PIN quando preciso."""

from __future__ import annotations

from contextlib import suppress

from sxtream.access import item_category_name
from sxtream.app.services import AppContainer
from sxtream.parental import is_restricted, verify_parental_pin
from sxtream.routing import Request


def fail_playable(handle: int) -> None:
    if handle >= 0:
        import xbmcgui
        import xbmcplugin

        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem(offscreen=True))


def play_item(
    request: Request,
    app: AppContainer,
    section: str,
    stream_id: str,
    extension: str,
    title: str = "",
) -> None:
    import xbmcaddon
    from sxtream_core.notifications import notify_error, sanitize_error_message

    # O episódio não está no catálogo: quem tem categoria é a série.
    series_id = request.params.get("series_id", "") if section == "series" else ""
    cat_name = item_category_name(app, section, series_id or stream_id)
    if is_restricted(name=title, category_name=cat_name):
        addon = xbmcaddon.Addon()
        if not verify_parental_pin(addon, reason=title or cat_name or "Conteúdo Restrito"):
            fail_playable(request.handle)
            return

    try:
        app.xtream.ensure_reachable()
        url = app.xtream.stream_url(section, stream_id, extension)
    except Exception as exc:
        notify_error("sXtream", f"Não foi possível reproduzir: {sanitize_error_message(exc)}")
        fail_playable(request.handle)
        return

    if section == "series" and request.params.get("series_id"):
        with suppress(Exception):
            app.catalog.save_episode_ref(
                stream_id,
                request.params["series_id"],
                int(request.params.get("season_num", "1")),
                int(request.params.get("episode_num", "1")),
                title,
                extension,
            )

    from sxtream.ui.player import play_video

    play_video(request.handle, app, section, stream_id, url)


def choose_quality(request: Request, app: AppContainer, stream_id: str) -> None:
    """Menu do canal: toca uma qualidade específica, ignorando o limite das configurações."""
    import xbmcgui

    from sxtream.domain.live_channels import display_name

    variants = app.live_variants(stream_id)
    if not variants:
        return
    names = [display_name(item) for item in variants]
    labels = [
        f"{name} (opção {names[: index + 1].count(name)})" if names.count(name) > 1 else name
        for index, name in enumerate(names)
    ]
    choice = xbmcgui.Dialog().select("Escolher qualidade", labels)
    if choice >= 0:
        item = variants[choice]
        play_item(request, app, "live", item.item_id, item.extension, title=item.name)
