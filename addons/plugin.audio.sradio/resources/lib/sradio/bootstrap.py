"""Entrada do sRadio: lê o link e chama a tela ou a ação."""

from __future__ import annotations

from .cards import sradio_fanart
from .catalog import RadioCatalog
from .favorites import FavoritesManager
from .playback import handle_play
from .routing import Request
from .screens import handle_search, show_browse_directory, show_home, show_station_list


def handle_toggle_fav(
    request: Request,
    catalog: RadioCatalog,
    favorites: FavoritesManager,
) -> None:
    import xbmc
    from sxtream_core.notifications import notify_success

    guide_id = request.params.get("guide_id", "")
    station = catalog.get_station(guide_id)
    if not station:
        station = {
            "guide_id": guide_id,
            "name": request.params.get("name", "Rádio"),
            "subtext": request.params.get("subtext", ""),
            "logo": request.params.get("logo", ""),
            "category": request.params.get("cat", ""),
        }

    added = favorites.toggle(station)
    action_label = "adicionada aos" if added else "removida dos"
    notify_success("sRadio", f"{station.get('name')} {action_label} Favoritos")
    if request.handle >= 0:
        import xbmcplugin

        xbmcplugin.endOfDirectory(request.handle, succeeded=True)
    xbmc.executebuiltin("Container.Refresh")


def run(argv: list[str]) -> None:
    request = Request.from_argv(argv)
    catalog = RadioCatalog()
    favorites = FavoritesManager()
    fanart = sradio_fanart()

    action = request.action
    if action == "play":
        handle_play(request, catalog)
    elif action == "toggle_fav":
        handle_toggle_fav(request, catalog, favorites)
    elif action == "search":
        handle_search(request, catalog, favorites, fanart)
    elif action == "browse":
        show_browse_directory(request, catalog, favorites, fanart)
    elif action == "favorites":
        show_station_list(request, favorites.get_all(), favorites, fanart)
    elif action == "all_stations":
        show_station_list(request, catalog.get_all(), favorites, fanart)
    else:
        show_home(request, catalog, favorites, fanart)
