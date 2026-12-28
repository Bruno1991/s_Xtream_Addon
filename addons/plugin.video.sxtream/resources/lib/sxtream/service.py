"""Serviço do Kodi: sincroniza na rede local e atualiza catálogo e guia em segundo plano.

Fica fora do plugin porque uma thread presa a ele impede o Kodi de encerrar, e porque cada
clique é um interpretador novo: só aqui dá para garantir um download de cada vez.
"""

from __future__ import annotations

import time

import xbmc
import xbmcaddon

from sxtream.app.lan_sync import LanSyncServer
from sxtream.app.services import AppContainer
from sxtream.app.settings import load_settings
from sxtream.app.sync import sync_section_catalog
from sxtream.events import ADDON_ID, ADDON_IN_USE, DATA_CHANGED
from sxtream.parental import lock_settings

FIRST_SYNC_DELAY_S = 10
CHANGE_SYNC_DELAY_S = 3
SYNC_INTERVAL_S = 300
UPDATE_RETRY_S = 300


class _Monitor(xbmc.Monitor):
    def __init__(self) -> None:
        super().__init__()
        self.settings_changed = False
        self.data_changed = False
        self.addon_in_use = False

    def onSettingsChanged(self) -> None:
        self.settings_changed = True

    def onNotification(self, sender: str, method: str, data: str) -> None:
        if sender != ADDON_ID:
            return
        if method.endswith(DATA_CHANGED):
            self.data_changed = True
        elif method.endswith(ADDON_IN_USE):
            self.addon_in_use = True


def _log(message: str, level: int = xbmc.LOGINFO) -> None:
    xbmc.log(f"[sXtream] {message}", level)


def _sync(app: AppContainer) -> None:
    """Sincroniza e deixa o resultado no log, sem nenhum dado da conta."""
    try:
        result = app.sync_lan()
    except Exception as exc:
        _log(f"LAN: sincronização falhou: {type(exc).__name__}", xbmc.LOGWARNING)
        return
    counts = ", ".join(f"{key}={value}" for key, value in result.items())
    _log(f"LAN: sincronização concluída: {counts}")


def _start_server(app: AppContainer) -> LanSyncServer | None:
    account = app.lan_account
    if account is None:
        return None
    server = LanSyncServer(account, app.device_id, app.sync_snapshot, app.apply_sync_snapshot)
    try:
        server.start()
    except OSError:
        _log("LAN: porta de sincronização indisponível", xbmc.LOGWARNING)
        return None
    _log("LAN: aguardando outros aparelhos na rede local")
    return server


class _Updater:
    """Baixa o catálogo e o guia vencidos, uma parte por chamada, sem insistir em falhas."""

    def __init__(self) -> None:
        self._retry_at: dict[str, float] = {}

    def update_next(self, settings: dict[str, str]) -> bool:
        """Atualiza a próxima parte vencida; ``False`` quando não há mais nada a fazer."""
        # Container novo a cada parte: o servidor reserva em uso muda no plugin.
        app = AppContainer(settings)
        expired = app.expired_catalog_sections()
        if app.is_epg_expired():
            expired.append("epg")
        now = time.monotonic()
        part = next((part for part in expired if now >= self._retry_at.get(part, 0)), None)
        if part is None:
            return False
        self._retry_at[part] = now + UPDATE_RETRY_S
        try:
            if part == "epg":
                app.sync_epg()
            else:
                sync_section_catalog(app, part)
            _log(f"atualizado: {part}")
        except Exception as exc:
            _log(f"atualização de {part} falhou: {type(exc).__name__}", xbmc.LOGWARNING)
        return True


def run() -> None:
    monitor = _Monitor()
    player = xbmc.Player()
    # Quem já tinha PIN, ou o Kodi fechado com os ajustes abertos.
    lock_settings(xbmcaddon.Addon(ADDON_ID))
    app = AppContainer(load_settings())
    server = _start_server(app)
    updater = _Updater()
    next_sync = time.monotonic() + FIRST_SYNC_DELAY_S
    try:
        while not monitor.waitForAbort(1):
            if monitor.settings_changed:
                monitor.settings_changed = False
                settings = load_settings()
                if settings != app.settings:
                    if server is not None:
                        server.stop()
                    app = AppContainer(settings)
                    server = _start_server(app)
                    next_sync = time.monotonic() + CHANGE_SYNC_DELAY_S
            if server is not None and server.saw_other_account:
                server.saw_other_account = False
                _log("LAN: um aparelho procurou com outra conta ou com versão antiga do sXtream")
            if monitor.data_changed:
                monitor.data_changed = False
                next_sync = time.monotonic() + CHANGE_SYNC_DELAY_S
            # Durante um vídeo só responde: a cifra e o catálogo em Python pesam em TV Box.
            if player.isPlayingVideo():
                continue
            if time.monotonic() >= next_sync:
                next_sync = time.monotonic() + SYNC_INTERVAL_S
                if app.lan_account is not None and app.settings["lan_sync_auto"] != "false":
                    _sync(app)
            elif monitor.addon_in_use:
                monitor.addon_in_use = updater.update_next(app.settings)
    finally:
        if server is not None:
            server.stop()
