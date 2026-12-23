# -*- coding: utf-8 -*-
"""Ponte com a API do Kodi (xbmc*) e acesso às configurações do addon.

Isolar aqui tudo que depende do Kodi mantém xtream.py/dezpila.py puros e
testáveis fora do Kodi.
"""
from __future__ import annotations

import time
from typing import List, Optional

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .xtream import Account, DEFAULT_USER_AGENT

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")
ADDON_NAME = ADDON.getAddonInfo("name")
ADDON_VERSION = ADDON.getAddonInfo("version")
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))


def log(message: str, level: int = xbmc.LOGINFO) -> None:
    xbmc.log("[%s] %s" % (ADDON_ID, message), level)


def tr(string_id: int) -> str:
    """Texto localizado do addon (strings.po)."""
    return ADDON.getLocalizedString(string_id)


# -- Configurações -----------------------------------------------------------

def get(setting_id: str) -> str:
    return ADDON.getSetting(setting_id).strip()


def get_bool(setting_id: str) -> bool:
    return ADDON.getSettingBool(setting_id)


def get_int(setting_id: str, default: int = 0) -> int:
    try:
        return ADDON.getSettingInt(setting_id)
    except Exception:
        return default


def set_setting(setting_id: str, value: str) -> None:
    ADDON.setSetting(setting_id, value)


def open_settings() -> None:
    ADDON.openSettings()


def login_mode() -> int:
    """0 = Xtream (servidor/usuário/senha); 1 = CPF (CRD Hub)."""
    return get_int("login_mode", 0)


def build_account() -> Optional[Account]:
    """Monta a Account a partir das configurações salvas. None se incompleta."""
    server = get("server")
    username = get("username")
    password = get("password")
    if not server or not username or not password:
        return None
    ua = get("user_agent") or DEFAULT_USER_AGENT
    backups: List[str] = []
    for i in (1, 2):
        b = get("backup_server_%d" % i)
        if b:
            backups.append(b)
    return Account(server=server, username=username, password=password,
                   user_agent=ua, backup_servers=backups)


def device_id() -> str:
    """Identificador estável do aparelho para o login por CPF."""
    stored = get("device_id")
    if stored:
        return stored
    import hashlib
    seed = "%s-%s" % (xbmc.getInfoLabel("System.FriendlyName"), time.time())
    did = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]
    set_setting("device_id", did)
    return did


# -- Diálogos ----------------------------------------------------------------

def notify(message: str, heading: str = "", icon: str = xbmcgui.NOTIFICATION_INFO,
           ms: int = 5000) -> None:
    xbmcgui.Dialog().notification(heading or ADDON_NAME, message, icon, ms)


def notify_error(message: str) -> None:
    notify(message, icon=xbmcgui.NOTIFICATION_ERROR, ms=7000)


def ask_text(heading: str, default: str = "", hidden: bool = False) -> str:
    kind = xbmcgui.INPUT_ALPHANUM
    opt = xbmcgui.ALPHANUM_HIDE_INPUT if hidden else 0
    return xbmcgui.Dialog().input(heading, default, type=kind, option=opt).strip()


def ok(heading: str, message: str) -> None:
    xbmcgui.Dialog().ok(heading, message)
