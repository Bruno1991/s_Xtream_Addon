"""Entrada do add-on: lê o link, confere o perfil e chama a tela ou a ação."""

from __future__ import annotations

from dataclasses import replace

from sxtream.access import close_directory, kids_can_open, switch_profile
from sxtream.app.services import AppContainer
from sxtream.domain.models import KIDS_PROFILE
from sxtream.events import notify_data_changed
from sxtream.navigation_contract import VALID_SECTIONS
from sxtream.parental import change_pin, open_settings, verify_parental_pin
from sxtream.playback import choose_quality, fail_playable, play_item
from sxtream.routing import Request
from sxtream.screens.catalog import (
    show_category,
    show_favorites,
    show_home,
    show_search,
    show_section,
)
from sxtream.screens.series import show_series_episodes, show_series_seasons
from sxtream.ui.dialogs import show_sync_dialog


def run(argv: list[str]) -> None:
    """Entrypoint estrutural com o contrato oficial de navegação do sXtream."""
    import xbmcaddon

    from sxtream.app.settings import load_settings

    request = Request.from_argv(argv)
    addon = xbmcaddon.Addon()
    fanart = addon.getAddonInfo("fanart")

    app = AppContainer(load_settings())
    if app.is_kids:
        request = replace(request, profile=KIDS_PROFILE)
        if not kids_can_open(request, app):
            from sxtream_core.notifications import notify_info

            notify_info("sXtream", "Fora do Perfil Kids")
            if request.action == "play":
                fail_playable(request.handle)
            else:
                close_directory(request.handle)
            return

    if request.action in {"", "home"}:
        show_home(request, app, fanart)
        return

    if request.action == "section":
        section = request.params.get("section", "")
        if section in VALID_SECTIONS:
            show_section(request, app, section, fanart)
            return

    if request.action == "category":
        section = request.params.get("section", "")
        category_id = request.params.get("category_id", "")
        category_name = request.params.get("category_name") or request.params.get("title", "")
        if section in VALID_SECTIONS and category_id:
            show_category(
                request,
                app,
                section,
                category_id,
                fanart,
                category_name=category_name,
            )
            return

    if request.action in {"series_info", "series_seasons"}:
        series_id = request.params.get("series_id", "")
        title = request.params.get("title", "Série")
        if series_id:
            show_series_seasons(request, app, series_id, title, fanart)
            return

    if request.action == "series_episodes":
        series_id = request.params.get("series_id", "")
        season_num = request.params.get("season_num", "1")
        title = request.params.get("title", "Série")
        if series_id:
            show_series_episodes(request, app, series_id, season_num, title, fanart)
            return

    if request.action == "play":
        section = request.params.get("section", "")
        stream_id = request.params.get("stream_id", "")
        extension = request.params.get("extension", "")
        title = request.params.get("title", "")
        if section in VALID_SECTIONS and stream_id:
            play_item(request, app, section, stream_id, extension, title=title)
            return

    if request.action == "choose_quality":
        stream_id = request.params.get("stream_id", "")
        if stream_id:
            choose_quality(request, app, stream_id)
            return

    if request.action in {"settings", "open_settings"}:
        close_directory(request.handle)
        open_settings(addon)
        return

    if request.action == "switch_profile":
        close_directory(request.handle)
        switch_profile(app, addon)
        return

    if request.action == "change_pin":
        close_directory(request.handle)
        change_pin(addon)
        return

    if request.action == "sync":
        close_directory(request.handle, succeeded=True)
        if app.is_kids and not verify_parental_pin(addon, reason="Sincronizar Dados"):
            return
        show_sync_dialog(app)
        return

    if request.action == "search":
        section = request.params.get("section", "")
        if section in VALID_SECTIONS:
            show_search(request, app, section, fanart)
            return

    if request.action == "favorites":
        section = request.params.get("section", "")
        if section in VALID_SECTIONS:
            show_favorites(request, app, section, fanart)
            return

    if request.action == "toggle_fav":
        section = request.params.get("section", "")
        stream_id = request.params.get("stream_id", "")
        if section in VALID_SECTIONS and stream_id:
            import xbmc
            from sxtream_core.notifications import notify_success

            added = app.toggle_favorite(section, stream_id)
            notify_data_changed()
            notify_success(
                "sXtream", "Adicionado aos Favoritos" if added else "Removido dos Favoritos"
            )
            xbmc.executebuiltin("Container.Refresh")
            return

    show_home(request, app, fanart)
