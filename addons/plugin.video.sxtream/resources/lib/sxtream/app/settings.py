"""Lê as configurações do add-on no formato que o ``AppContainer`` espera."""

from __future__ import annotations

from sxtream.domain.models import MAIN_PROFILE

_DEFAULTS = {
    "xtream_url": "",
    "xtream_backup_servers": "",
    "xtream_username": "",
    "xtream_password": "",
    "tmdb_language": "",
    "epg_enabled": "true",
    "epg_ttl_hours": "6",
    "cache_ttl_hours": "12",
    "live_max_quality": "auto",
    "live_bandwidth_limit_mbps": "0",
    "preferred_view_mode": "",
    "active_profile": MAIN_PROFILE,
    "lan_sync_enabled": "true",
    "lan_sync_auto": "true",
}


def load_settings() -> dict[str, str]:
    import xbmcaddon
    import xbmcvfs

    addon = xbmcaddon.Addon("plugin.video.sxtream")
    epg_addon = xbmcaddon.Addon("script.module.sxtream.epg")
    settings = {key: addon.getSetting(key) or default for key, default in _DEFAULTS.items()}
    settings["profile_path"] = xbmcvfs.translatePath(addon.getAddonInfo("profile"))
    settings["epg_profile_path"] = xbmcvfs.translatePath(epg_addon.getAddonInfo("profile"))
    return settings
