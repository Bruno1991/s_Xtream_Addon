"""Backup local dos favoritos em arquivo (exportar e importar no menu de sincronização)."""

from __future__ import annotations

import hashlib
import os
import time
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from sxtream.domain.models import KIDS_PROFILE, MAIN_PROFILE
from sxtream.persistence.repository import CatalogRepository

if TYPE_CHECKING:
    from sxtream.app.services import AppContainer

FORMAT_VERSION = 1
ADDON_ID = "plugin.video.sxtream"
PROFILES = (MAIN_PROFILE, KIDS_PROFILE)
SCOPES = ("live", "vod", "series")
_PBKDF2_ITERATIONS = 210_000


def backup_filename(app: AppContainer) -> str:
    """Um arquivo por conta; o nome antigo continua valendo para a primeira."""
    return app.database.path.stem.replace("sxtream", "stv_backup", 1) + ".json"


def _account_mark(app: AppContainer, salt: str) -> str:
    """Reconhece a conta sem dizer qual é; a senha nunca entra, nem cifrada."""
    username = app.settings.get("xtream_username", "").strip()
    if not username:
        return ""
    digest = hashlib.pbkdf2_hmac("sha256", username.encode(), salt.encode(), _PBKDF2_ITERATIONS)
    return f"{salt}${digest.hex()}"


def build_export_payload(app: AppContainer) -> dict[str, Any]:
    """Favoritos em formato de arquivo, sem nenhuma credencial."""
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    entities = [
        {
            "entity": "favorite",
            "profile": profile,
            "scope": scope,
            "key": str(item_id),
            "updated_at": now_iso,
        }
        for profile in PROFILES
        for scope in SCOPES
        for item_id in CatalogRepository(app.database, profile).get_favorite_ids(scope)
    ]
    return {
        "protocol_version": FORMAT_VERSION,
        "addon_id": ADDON_ID,
        "account": _account_mark(app, os.urandom(16).hex()),
        "exported_at": now_iso,
        "entities": entities,
    }


def apply_import_payload(app: AppContainer, payload: Any) -> int:
    """Restaura os favoritos do arquivo e devolve quantos foram aplicados."""
    if not isinstance(payload, dict) or payload.get("addon_id") != ADDON_ID:
        raise ValueError("Arquivo de backup inválido")
    if payload.get("protocol_version") != FORMAT_VERSION:
        raise ValueError("Versão de backup incompatível")
    account = str(payload.get("account") or "")  # os backups até a 1.2.1 não dizem a conta
    if account and _account_mark(app, account.partition("$")[0]) != account:
        raise ValueError("Este backup é de outra conta")
    entities = payload.get("entities")
    applied = 0
    for entity in entities if isinstance(entities, list) else []:
        if not isinstance(entity, dict) or entity.get("deleted") or not entity.get("key"):
            continue
        kind, scope, key = entity.get("entity"), entity.get("scope"), str(entity["key"])
        profile = entity.get("profile", MAIN_PROFILE)
        with suppress(Exception):
            if kind == "favorite" and scope in SCOPES and profile in PROFILES:
                CatalogRepository(app.database, profile).add_favorite(scope, key)
                applied += 1
    return applied
