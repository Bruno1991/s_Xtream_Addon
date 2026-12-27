"""Forçador da visualização InfoWall (view 54) compartilhado pelos add-ons sXtream.

Centraliza aqui o que antes só existia no plugin.video.sxtream, para que o
plugin.audio.sradio (e futuros add-ons) apliquem a MESMA view sem duplicar código.
"""

from __future__ import annotations

import contextlib

# InfoWall no skin Estuary.
INFOWALL_VIEW_MODE = 54
# Valor correspondente gravado na coluna viewMode do ViewModes6.db do Kodi.
_INFOWALL_DB_VALUE = 131126


def mark_infowall_item(item) -> None:
    """Marca um ListItem para favorecer a visualização InfoWall/Poster."""
    with contextlib.suppress(Exception):
        item.setProperty("widget", "true")
        item.setProperty("skin.infowall", "true")
        item.setProperty("viewmode", str(INFOWALL_VIEW_MODE))


def force_infowall(handle: int, path_pattern: str) -> None:
    """Aplica InfoWall ao container recém-finalizado e persiste a rota no banco."""
    import xbmc

    with contextlib.suppress(Exception):
        xbmc.executebuiltin(f"SetViewMode({INFOWALL_VIEW_MODE})")
    with contextlib.suppress(Exception):
        xbmc.executebuiltin(f"Container.SetViewMode({INFOWALL_VIEW_MODE})")
    ensure_infowall_in_kodi_db(path_pattern)


def ensure_infowall_in_kodi_db(path_pattern: str) -> None:
    """Grava no ViewModes6.db que as rotas do padrão usam InfoWall (131126)."""
    import os
    import sqlite3
    from contextlib import closing
    from pathlib import Path

    try:
        db_candidates: list[Path] = []
        try:
            import xbmcvfs

            kodi_db_path = xbmcvfs.translatePath("special://database/ViewModes6.db")
            if kodi_db_path:
                db_candidates.append(Path(kodi_db_path))
        except Exception:
            pass

        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            db_candidates.append(
                Path(local_app_data)
                / "Packages"
                / "XBMCFoundation.Kodi_4n2hpmxwrvr6p"
                / "LocalCache"
                / "Roaming"
                / "Kodi"
                / "userdata"
                / "Database"
                / "ViewModes6.db"
            )
        app_data = os.environ.get("APPDATA", "")
        if app_data:
            db_candidates.append(
                Path(app_data) / "Kodi" / "userdata" / "Database" / "ViewModes6.db"
            )

        for db_path in db_candidates:
            if db_path.exists():
                with closing(sqlite3.connect(str(db_path), timeout=0.5)) as conn, conn:
                    conn.execute(
                        "UPDATE view SET viewMode = ? WHERE path LIKE ? AND viewMode != ?",
                        (_INFOWALL_DB_VALUE, path_pattern, _INFOWALL_DB_VALUE),
                    )
    except Exception:
        pass
