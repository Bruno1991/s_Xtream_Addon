"""Backup local dos favoritos em arquivo (exportar e importar no menu de sincronização)."""

from __future__ import annotations

import time
from contextlib import suppress
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sxtream.app.services import AppContainer

FORMAT_VERSION = 1
ADDON_ID = "plugin.video.sxtream"
SCOPES = ("live", "vod", "series")


def build_export_payload(app: AppContainer) -> dict[str, Any]:
    """Favoritos em formato de arquivo, sem nenhuma credencial."""
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    entities = [
        {"entity": "favorite", "scope": scope, "key": str(item_id), "updated_at": now_iso}
        for scope in SCOPES
        for item_id in app.catalog.get_favorite_ids(scope)
    ]
    entities += [
        {
            "entity": "channel_favorite",
            "scope": "live_channel",
            "key": channel_key,
            "updated_at": now_iso,
        }
        for channel_key in app.catalog.get_favorite_channel_keys()
        if channel_key
    ]
    return {
        "protocol_version": FORMAT_VERSION,
        "addon_id": ADDON_ID,
        "exported_at": now_iso,
        "entities": entities,
    }


def apply_import_payload(app: AppContainer, payload: Any) -> int:
    """Restaura os favoritos do arquivo e devolve quantos foram aplicados."""
    if not isinstance(payload, dict) or payload.get("addon_id") != ADDON_ID:
        raise ValueError("Arquivo de backup inválido")
    if payload.get("protocol_version") != FORMAT_VERSION:
        raise ValueError("Versão de backup incompatível")
    entities = payload.get("entities")
    applied = 0
    for entity in entities if isinstance(entities, list) else []:
        if not isinstance(entity, dict) or entity.get("deleted") or not entity.get("key"):
            continue
        kind, scope, key = entity.get("entity"), entity.get("scope"), str(entity["key"])
        with suppress(Exception):
            if kind == "favorite" and scope in SCOPES:
                app.catalog.add_favorite(scope, key)
                applied += 1
            elif kind == "channel_favorite" and scope == "live_channel":
                app.catalog.add_channel_favorite(key)
                applied += 1
    return applied
