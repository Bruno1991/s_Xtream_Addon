"""O que cada perfil pode abrir: conteúdo adulto atrás do PIN e portão do Perfil Kids."""

from __future__ import annotations

from collections.abc import Sequence

from sxtream.app.services import AppContainer
from sxtream.domain.models import KIDS_PROFILE, MAIN_PROFILE, MediaItem
from sxtream.parental import ensure_pin, verify_parental_pin
from sxtream.routing import Request
from sxtream.ui.cards import icon_path


def item_category_name(app: AppContainer, media_type: str, item_id: str) -> str:
    catalog = getattr(app, "catalog", None)
    if catalog is not None and hasattr(catalog, "get_item_category_name"):
        try:
            return str(catalog.get_item_category_name(media_type, item_id) or "")
        except Exception:
            return ""
    return ""


def close_directory(handle: int, succeeded: bool = False) -> None:
    """Encerra o pedido de lista do Kodi sem mostrar nada."""
    if handle >= 0:
        import xbmcplugin

        xbmcplugin.endOfDirectory(
            handle, succeeded=succeeded, updateListing=False, cacheToDisc=False
        )


def unlock_directory(handle: int, reason: str) -> bool:
    """Pede o PIN antes de mostrar uma lista e a encerra se ele não for confirmado."""
    import xbmcaddon

    if verify_parental_pin(xbmcaddon.Addon(), reason=reason):
        return True
    close_directory(handle)
    return False


def wants_adult(request: Request) -> bool:
    return request.params.get("adult") == "1"


def lock_adult(
    request: Request,
    app: AppContainer,
    section: str,
    items: Sequence[MediaItem],
    fanart: str,
) -> Sequence[MediaItem] | None:
    """Troca os títulos adultos por um item com cadeado, que os mostra depois do PIN.

    Devolve o que a lista deve mostrar, ou ``None`` se o PIN não foi confirmado.
    """
    from sxtream.ui.directory import add_folder

    visible, adult = app.split_adult(section, items)
    if wants_adult(request) and not app.is_kids:
        return adult if unlock_directory(request.handle, "Conteúdo adulto") else None
    if adult:
        add_folder(
            request.handle,
            f"Conteúdo adulto ({len(adult)})",
            request.url(**{**request.params, "adult": "1"}),
            icon=icon_path("common", "cadeado.png"),
            fanart=fanart,
            is_folder=True,
            media_type="video",
        )
    return visible


def switch_profile(app: AppContainer, addon: object) -> None:
    """Entra no Kids, que exige um PIN criado, ou sai dele com o PIN."""
    import xbmc

    if app.is_kids:
        allowed = verify_parental_pin(addon, reason="Sair do Perfil Kids")
    else:
        allowed = ensure_pin(addon)
    if allowed:
        addon.setSetting("active_profile", MAIN_PROFILE if app.is_kids else KIDS_PROFILE)
        xbmc.executebuiltin("Container.Refresh")


def kids_can_open(request: Request, app: AppContainer) -> bool:
    """Confere o link em si: atalho do Kodi ou lista antiga não pode furar o perfil Kids."""
    params = request.params
    section = params.get("section", "live")
    if request.action == "category":
        return app.kids_can_open_category(section, params.get("category_id", ""))
    if request.action.startswith("series_") or (request.action == "play" and section == "series"):
        return app.kids_can_open_item("series", params.get("series_id", ""))
    if "stream_id" in params:
        return app.kids_can_open_item(section, params["stream_id"])
    return True
