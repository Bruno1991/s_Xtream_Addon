"""Converte os dados do add-on para o ``SyncSnapshot`` do app sXtream, e de volta.

O app organiza tudo por perfil; aqui vale só o principal (o Kids do add-on fica no aparelho).
A lista ``profiles`` vai vazia para não renomear nem trocar o avatar do perfil no app.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from sxtream.domain.models import MAIN_PROFILE

if TYPE_CHECKING:
    from sxtream.persistence.repository import CatalogRepository

MEDIA_TYPES = ("live", "vod", "series")
MAX_PROGRESS = 120  # mesmo limite do app
WATCHED_RATIO = 0.95
_MAX_MILLIS = 4_102_444_800_000  # 01/01/2100: além disso é relógio errado ou dado inválido


def now_millis() -> int:
    return int(time.time() * 1000)


def build_snapshot(catalog: CatalogRepository, device_id: str) -> dict[str, Any]:
    favorites = [
        {
            "profileId": MAIN_PROFILE,
            "itemKey": f"{row['media_type']}:{row['item_id']}",
            "kind": row["media_type"].upper(),
            "itemId": row["item_id"],
            "title": row["name"],
            "iconUrl": row["icon"],
            "addedAtMillis": row["added_ms"],
        }
        for row in catalog.favorites_for_sync()
    ]
    removed = [
        {
            "profileId": MAIN_PROFILE,
            "itemKey": f"{row['media_type']}:{row['item_id']}",
            "removedAtMillis": row["removed_ms"],
        }
        for row in catalog.favorite_removals()
    ]
    return {
        "deviceId": device_id,
        "generatedAtMillis": now_millis(),
        "favorites": favorites,
        "progress": [_progress_entry(row) for row in catalog.progress_for_sync(MAX_PROGRESS)],
        "removedFavorites": removed,
    }


def _progress_entry(row: dict[str, Any]) -> dict[str, Any]:
    position, total = float(row["position"]), float(row["total"])
    entry = {
        "profileId": MAIN_PROFILE,
        "itemKey": f"vod:{row['item_id']}",
        "kind": "VOD",
        "itemId": row["item_id"],
        "title": row["name"],
        "iconUrl": row["icon"],
        "positionMs": int(position * 1000),
        "durationMs": int(total * 1000),
        # (0, 0) é como as versões até a 1.1.1 marcavam o item assistido.
        "completed": total <= 0 or position / total >= WATCHED_RATIO,
        "updatedAtMillis": row["updated_ms"],
    }
    if row["media_type"] == "series":
        entry.update(
            itemKey=f"episode:{row['item_id']}",
            kind="SERIES",
            itemId=row["series_id"],
            episode={
                "id": row["item_id"],
                "extension": row["extension"],
                "season": row["season"],
                "number": row["number"],
                "title": row["title"],
            },
        )
    return entry


def apply_snapshot(catalog: CatalogRepository, snapshot: Any) -> dict[str, int]:
    """Mescla o que veio de outro aparelho; em conflito vale a alteração mais recente."""
    if not isinstance(snapshot, dict):
        raise ValueError("Dados de sincronização inválidos")
    added, removed = catalog.merge_favorites(
        _keyed_times(snapshot.get("favorites"), "addedAtMillis"),
        _keyed_times(snapshot.get("removedFavorites"), "removedAtMillis"),
    )
    progress = [
        parsed
        for parsed in map(_parse_progress, _main_entries(snapshot.get("progress")))
        if parsed is not None
    ]
    return {
        "favorites_added": added,
        "favorites_removed": removed,
        "progress_updated": catalog.merge_progress(progress),
    }


def _main_entries(entries: Any) -> list[dict[str, Any]]:
    if not isinstance(entries, list):
        return []
    return [e for e in entries if isinstance(e, dict) and e.get("profileId") == MAIN_PROFILE]


def _valid_millis(value: Any) -> bool:
    return isinstance(value, int) and 0 < value < _MAX_MILLIS


def _keyed_times(entries: Any, field: str) -> list[tuple[str, str, int]]:
    out = []
    for entry in _main_entries(entries):
        media_type, _, item_id = str(entry.get("itemKey", "")).partition(":")
        if media_type in MEDIA_TYPES and item_id and _valid_millis(entry.get(field)):
            out.append((media_type, item_id, entry[field]))
    return out


def _parse_progress(entry: dict[str, Any]) -> dict[str, Any] | None:
    try:
        updated_ms = entry["updatedAtMillis"]
        position = max(0, int(entry["positionMs"])) / 1000.0
        total = max(0, int(entry["durationMs"])) / 1000.0
        if not _valid_millis(updated_ms):
            return None
        parsed: dict[str, Any] = {
            "media_type": "vod",
            "item_id": str(entry["itemId"]),
            # O app considera assistido a partir de 92%; aqui isso precisa passar de 95%.
            "position": total if entry.get("completed") else position,
            "total": total,
            "updated_ms": updated_ms,
            "episode": None,
        }
        if entry["kind"] == "SERIES":
            episode = entry["episode"]
            parsed["media_type"] = "series"
            parsed["item_id"] = str(episode["id"])
            parsed["episode"] = (
                str(entry["itemId"]),
                int(episode["season"]),
                int(episode["number"]),
                str(episode["title"]),
                str(episode["extension"]),
            )
        elif entry["kind"] != "VOD":
            return None
        return parsed if parsed["item_id"] else None
    except (KeyError, TypeError, ValueError):
        return None
