# -*- coding: utf-8 -*-
"""Cache em disco do catálogo Xtream.

O protocolo Xtream não tem consulta incremental: a lista vem inteira. Guardar
em disco evita rebaixar milhares de itens a cada navegação. TTL configurável
(padrão 6 h, igual ao sXtream).
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Optional

import xbmcvfs

from . import kodi


def _cache_dir() -> str:
    path = os.path.join(kodi.PROFILE, "cache")
    if not xbmcvfs.exists(path):
        xbmcvfs.mkdirs(path)
    return path


def _path(key: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in key)
    return os.path.join(_cache_dir(), safe + ".json")


def get(key: str, ttl_seconds: int) -> Optional[Any]:
    path = _path(key)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            blob = json.load(fh)
        if time.time() - blob.get("ts", 0) > ttl_seconds:
            return None
        return blob.get("data")
    except (OSError, ValueError):
        return None


def put(key: str, data: Any) -> None:
    try:
        with open(_path(key), "w", encoding="utf-8") as fh:
            json.dump({"ts": time.time(), "data": data}, fh)
    except OSError as e:
        kodi.log("cache put falhou: %s" % e)


def clear() -> None:
    import shutil
    try:
        shutil.rmtree(_cache_dir(), ignore_errors=True)
    except OSError:
        pass
