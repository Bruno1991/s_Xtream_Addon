"""Serviço do Kodi: mantém este aparelho sincronizado na rede local enquanto o Kodi roda.

Fica fora do plugin porque uma thread presa a ele impede o Kodi de encerrar.
"""

from __future__ import annotations

import time
from contextlib import suppress

import xbmc

from sxtream.app.lan_sync import LanSyncServer
from sxtream.app.services import AppContainer
from sxtream.app.settings import load_settings

ADDON_ID = "plugin.video.sxtream"
DATA_CHANGED = "dados_alterados"
FIRST_SYNC_DELAY_S = 10
CHANGE_SYNC_DELAY_S = 3
SYNC_INTERVAL_S = 300


def notify_data_changed() -> None:
    """Avisa o serviço de que um favorito ou o progresso mudou neste aparelho."""
    xbmc.executebuiltin(f"NotifyAll({ADDON_ID},{DATA_CHANGED})")


class _Monitor(xbmc.Monitor):
    def __init__(self) -> None:
        super().__init__()
        self.settings_changed = False
        self.data_changed = False

    def onSettingsChanged(self) -> None:
        self.settings_changed = True

    def onNotification(self, sender: str, method: str, data: str) -> None:
        if sender == ADDON_ID and method.endswith(DATA_CHANGED):
            self.data_changed = True


def _start_server(app: AppContainer) -> LanSyncServer | None:
    account = app.lan_account
    if account is None:
        return None
    server = LanSyncServer(account, app.device_id, app.sync_snapshot, app.apply_sync_snapshot)
    try:
        server.start()
    except OSError:
        xbmc.log("[sXtream][LAN] porta de sincronização indisponível", xbmc.LOGWARNING)
        return None
    return server


def run() -> None:
    monitor = _Monitor()
    player = xbmc.Player()
    app = AppContainer(load_settings())
    server = _start_server(app)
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
            if monitor.data_changed:
                monitor.data_changed = False
                next_sync = time.monotonic() + CHANGE_SYNC_DELAY_S
            # Durante um vídeo só responde: a cifra em Python pesa em TV Box.
            if time.monotonic() < next_sync or player.isPlayingVideo():
                continue
            next_sync = time.monotonic() + SYNC_INTERVAL_S
            if app.lan_account is not None and app.settings["lan_sync_auto"] != "false":
                with suppress(Exception):
                    app.sync_lan()
    finally:
        if server is not None:
            server.stop()
