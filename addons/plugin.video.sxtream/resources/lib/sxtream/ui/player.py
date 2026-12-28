"""Gerenciador de reprodução de vídeo compatível com Kodi setResolvedUrl e resume point."""

from __future__ import annotations

import sqlite3
from contextlib import suppress
from typing import TYPE_CHECKING, Any

import xbmc
import xbmcgui
import xbmcplugin

from sxtream.events import notify_data_changed

if TYPE_CHECKING:
    from sxtream.app.services import AppContainer

# Abaixo disso a retomada é oferecida; acima, o item conta como assistido.
RESUME_MAX_RATIO = 0.95
SAVE_EVERY_READS = 60  # uma leitura por segundo
RESUMABLE_MEDIA_TYPES = frozenset({"vod", "series"})


def resume_progress_to_save(position: float, total: float) -> tuple[float, float] | None:
    """Progresso a gravar ao fim da reprodução; posição igual ao total marca como assistido."""
    if total <= 0 or position <= 0:
        return None
    if position / total >= RESUME_MAX_RATIO:
        return (total, total)
    return (position, total)


def _is_playing(player: Any, url: str) -> bool:
    try:
        return bool(player.isPlayingVideo()) and player.getPlayingFile() == url
    except RuntimeError:
        return False


def track_playback_progress(
    app: AppContainer,
    media_type: str,
    item_id: str,
    url: str,
    player: Any,
    monitor: Any,
    start_timeout_s: float = 30.0,
) -> None:
    """Acompanha a reprodução de VOD/episódio e grava o ponto de retomada.

    Lê a posição por polling enquanto o próprio item toca: nos callbacks de parada do
    xbmc.Player o getTime() já não responde, então a última posição lida é a que vale.
    Grava a cada minuto também: o Kodi pode ser encerrado à força, sem chance de gravar no fim.
    """
    waited = 0.0
    while not _is_playing(player, url):  # o vídeo anterior ainda pode estar na tela
        if waited >= start_timeout_s or monitor.waitForAbort(0.5):
            return
        waited += 0.5

    def save() -> bool:
        progress = resume_progress_to_save(position, total)
        if progress is not None:
            app.catalog.update_playback_progress(media_type, item_id, *progress)
        return progress is not None

    position = total = 0.0
    reads = 0
    while not monitor.abortRequested() and _is_playing(player, url):
        try:
            position = player.getTime()
            total = player.getTotalTime()
        except RuntimeError:
            break
        reads += 1
        if reads % SAVE_EVERY_READS == 0:
            with suppress(sqlite3.Error):  # banco ocupado: a gravação do fim resolve
                save()
        if monitor.waitForAbort(1):
            break

    if save():
        notify_data_changed()


def play_video(
    handle: int,
    app: AppContainer,
    media_type: str,
    item_id: str,
    url: str,
) -> None:
    """Resolve a URL de reprodução para o Kodi, encerrando o carregamento imediatamente."""
    listitem = xbmcgui.ListItem(path=url, offscreen=True)
    listitem.setProperty("IsPlayable", "true")

    # Retomada de onde parou (Resume Point)
    resume = app.catalog.get_playback_progress(media_type, item_id)
    if (
        resume
        and resume.get("position", 0) > 0
        and resume.get("total", 0) > 0
        and (resume["position"] / resume["total"]) < RESUME_MAX_RATIO
    ):
        listitem.setProperty("StartOffset", str(resume["position"]))

    player = xbmc.Player()
    if handle >= 0:
        # Clique em item navegável: resolve a URL pelo handle do diretório.
        xbmcplugin.setResolvedUrl(handle=handle, succeeded=True, listitem=listitem)
    else:
        # Ações de contexto usam RunPlugin e não recebem um handle reproduzível.
        player.play(url, listitem=listitem)

    if media_type in RESUMABLE_MEDIA_TYPES:
        # TV ao vivo não tem ponto de retomada; VOD e episódios gravam onde pararam.
        track_playback_progress(app, media_type, item_id, url, player, xbmc.Monitor())
