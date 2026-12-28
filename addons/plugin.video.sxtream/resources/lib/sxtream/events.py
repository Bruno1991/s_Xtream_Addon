"""Avisos do plugin para o serviço. Módulo leve, porque roda a cada clique."""

from __future__ import annotations

ADDON_ID = "plugin.video.sxtream"
DATA_CHANGED = "dados_alterados"
ADDON_IN_USE = "addon_em_uso"


def _notify(event: str) -> None:
    import xbmc

    xbmc.executebuiltin(f"NotifyAll({ADDON_ID},{event})")


def notify_data_changed() -> None:
    """Um favorito ou o progresso mudou neste aparelho."""
    _notify(DATA_CHANGED)


def notify_addon_in_use() -> None:
    """O add-on está aberto; o serviço baixa o catálogo e o guia que estiverem vencidos."""
    _notify(ADDON_IN_USE)
