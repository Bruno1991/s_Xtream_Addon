# -*- coding: utf-8 -*-
"""Cliente Xtream Codes (player_api.php + URLs de stream).

Portado da metodologia do app sXtream (core/xtream) para Python puro, sem
depender de nenhum módulo do Kodi — assim este arquivo roda e é testável fora
do Kodi (ver tests/test_xtream.py).

Regras herdadas do sXtream:
- Nunca registrar/expor credenciais: use redact() em qualquer texto de erro.
- Catálogo que volta em formato inesperado é FALHA, não lista vazia.
- Failover automático entre o servidor principal e os de reserva.
"""
from __future__ import annotations

import json
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

DEFAULT_USER_AGENT = "sXtream-Kodi/1.0 (Linux; Android)"

# Timeouts generosos: painéis grandes demoram a gerar get_vod_streams/get_series.
CONNECT_TIMEOUT = 15
READ_TIMEOUT = 180


class XtreamError(Exception):
    """Falha de uso do cliente. `kind` em {auth, network, parse, validation}."""

    def __init__(self, message: str, kind: str = "network"):
        super().__init__(message)
        self.kind = kind
        self.message = message


def redact(text: str, *secrets: str) -> str:
    """Mascara segredos (senha, token) em mensagens de erro."""
    if not text:
        return text
    out = text
    for secret in secrets:
        if secret and len(secret) >= 2:
            out = out.replace(secret, "***")
    return out


def normalize_server(raw: str) -> str:
    """Normaliza a URL base do servidor: adiciona esquema, remove barra final."""
    s = (raw or "").strip()
    if not s:
        return ""
    if "://" not in s:
        s = "http://" + s
    return s.rstrip("/")


@dataclass
class Account:
    server: str
    username: str
    password: str
    user_agent: str = DEFAULT_USER_AGENT
    backup_servers: List[str] = field(default_factory=list)

    @property
    def effective_user_agent(self) -> str:
        return self.user_agent.strip() or DEFAULT_USER_AGENT

    def all_servers(self) -> List[str]:
        seen: List[str] = []
        for raw in [self.server, *self.backup_servers]:
            clean = normalize_server(raw)
            if clean and clean not in seen:
                seen.append(clean)
        return seen


@dataclass
class AccountInfo:
    status: str
    is_trial: bool
    active_connections: int
    max_connections: int
    expires_epoch: Optional[int]
    allowed_formats: List[str]


@dataclass
class Category:
    category_id: str
    name: str
    kind: str  # live | vod | series


@dataclass
class MediaItem:
    kind: str  # live | vod | series
    stream_id: str
    name: str
    category_id: str = ""
    icon: str = ""
    extension: str = ""         # container_extension (vod)
    epg_channel_id: str = ""    # live
    rating: str = ""
    added: str = ""
    is_adult: bool = False


# ---------------------------------------------------------------------------
# HTTP (urllib, sem dependências externas)
# ---------------------------------------------------------------------------

def _http_get(url: str, user_agent: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": user_agent,
        "Accept": "*/*",
    })
    ctx = ssl.create_default_context()
    # Painéis Xtream usam muito certificado inválido/auto-assinado: não travar nisso.
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, timeout=READ_TIMEOUT, context=ctx) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, errors="replace")


def _parse_json(body: str) -> Optional[Any]:
    try:
        return json.loads(body)
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Cliente
# ---------------------------------------------------------------------------

class XtreamClient:
    def __init__(self, account: Account):
        self.account = account

    # -- API -----------------------------------------------------------------

    def login(self) -> AccountInfo:
        body = self._fetch_api(action=None)
        data = _parse_json(body)
        info = _parse_auth(data)
        if info is None:
            raise XtreamError(
                "Usuário ou senha incorretos, ou servidor sem acesso Xtream.", kind="auth")
        return info

    def categories(self, kind: str) -> List[Category]:
        action = {
            "live": "get_live_categories",
            "vod": "get_vod_categories",
            "series": "get_series_categories",
        }[kind]
        body = self._fetch_api(action)
        data = self._require_json(body)
        out: List[Category] = []
        if isinstance(data, list):
            for raw in data:
                if not isinstance(raw, dict):
                    continue
                cid = str(raw.get("category_id", "")).strip()
                name = str(raw.get("category_name", "")).strip()
                if cid and name:
                    out.append(Category(cid, name, kind))
        return out

    def items(self, kind: str, category_id: Optional[str] = None) -> List[MediaItem]:
        action = {
            "live": "get_live_streams",
            "vod": "get_vod_streams",
            "series": "get_series",
        }[kind]
        params = {}
        if category_id:
            params["category_id"] = category_id
        body = self._fetch_api(action, params)
        data = self._require_json(body)
        out: List[MediaItem] = []
        if isinstance(data, list):
            for raw in data:
                item = _parse_item(raw, kind)
                if item is not None:
                    out.append(item)
        return out

    def movie_info(self, vod_id: str) -> Dict[str, Any]:
        body = self._fetch_api("get_vod_info", {"vod_id": vod_id})
        data = self._require_json(body)
        return data if isinstance(data, dict) else {}

    def series_info(self, series_id: str) -> Dict[str, Any]:
        body = self._fetch_api("get_series_info", {"series_id": series_id})
        data = self._require_json(body)
        return data if isinstance(data, dict) else {}

    def short_epg(self, stream_id: str, limit: int = 8) -> List[Dict[str, Any]]:
        body = self._fetch_api(
            "get_short_epg", {"stream_id": stream_id, "limit": str(limit)})
        data = _parse_json(body)
        if isinstance(data, dict):
            listings = data.get("epg_listings")
            if isinstance(listings, list):
                return [x for x in listings if isinstance(x, dict)]
        return []

    # -- URLs de stream ------------------------------------------------------

    def live_url(self, stream_id: str, fmt: str = "ts") -> str:
        ext = "m3u8" if fmt == "m3u8" else "ts"
        return self._stream_url("live", "%s.%s" % (_enc(stream_id), ext))

    def movie_url(self, stream_id: str, extension: str) -> str:
        return self._stream_url("movie", "%s.%s" % (_enc(stream_id), extension or "mp4"))

    def episode_url(self, episode_id: str, extension: str) -> str:
        return self._stream_url("series", "%s.%s" % (_enc(episode_id), extension or "mp4"))

    def xmltv_url(self) -> str:
        base = self.account.all_servers()[0]
        return "%s/xmltv.php?username=%s&password=%s" % (
            base, _enc(self.account.username), _enc(self.account.password))

    def _stream_url(self, root: str, filename: str) -> str:
        base = self.account.all_servers()[0]
        return "%s/%s/%s/%s/%s" % (
            base, root, _enc(self.account.username), _enc(self.account.password), filename)

    # -- interno -------------------------------------------------------------

    def _fetch_api(self, action: Optional[str], params: Optional[Dict[str, str]] = None) -> str:
        query = [
            "username=%s" % _enc(self.account.username),
            "password=%s" % _enc(self.account.password),
        ]
        if action:
            query.append("action=%s" % _enc(action))
        for k, v in (params or {}).items():
            query.append("%s=%s" % (_enc(k), _enc(v)))
        qs = "&".join(query)

        servers = self.account.all_servers()
        if not servers:
            raise XtreamError("Nenhum servidor configurado.", kind="validation")

        last_error: Optional[XtreamError] = None
        for base in servers:
            url = "%s/player_api.php?%s" % (base, qs)
            try:
                return _http_get(url, self.account.effective_user_agent)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise XtreamError(
                        "O servidor recusou o acesso (HTTP %d)." % e.code, kind="auth")
                last_error = XtreamError(
                    "Erro HTTP %d ao consultar o servidor." % e.code, kind="network")
            except (urllib.error.URLError, socket.timeout, OSError) as e:
                msg = redact(str(e) or "Falha de rede.", self.account.password)
                last_error = XtreamError(msg, kind="network")
        raise last_error or XtreamError("Falha de rede ao consultar o servidor.", kind="network")

    def _require_json(self, body: str) -> Any:
        """Corpo que não é JSON (erro/manutenção) é falha, não lista vazia."""
        data = _parse_json(body)
        if data is None:
            raise XtreamError(
                "O servidor respondeu em formato inesperado. Tente de novo mais tarde.",
                kind="parse")
        return data


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def _enc(value: str) -> str:
    return urllib.parse.quote(str(value), safe="")


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (ValueError, TypeError, AttributeError):
        return default


def _parse_auth(data: Any) -> Optional[AccountInfo]:
    if not isinstance(data, dict):
        return None
    user = data.get("user_info")
    if not isinstance(user, dict):
        return None
    auth = user.get("auth")
    status = str(user.get("status", "")).strip()
    # auth == 1 e status "Active" indicam acesso válido; alguns painéis omitem auth.
    if auth is not None and _as_int(auth, 1) == 0:
        return None
    if status and status.lower() not in ("active", "ativo", "trial"):
        # Expirado/banido: devolve info para a UI avisar, mas marca status.
        pass
    exp = user.get("exp_date")
    expires = _as_int(exp, 0) if exp not in (None, "", "null") else None
    formats = user.get("allowed_output_formats")
    if not isinstance(formats, list):
        formats = []
    return AccountInfo(
        status=status or "Active",
        is_trial=str(user.get("is_trial", "0")).strip() in ("1", "true", "True"),
        active_connections=_as_int(user.get("active_cons"), 0),
        max_connections=_as_int(user.get("max_connections"), 0),
        expires_epoch=expires,
        allowed_formats=[str(f) for f in formats],
    )


def _parse_item(raw: Any, kind: str) -> Optional[MediaItem]:
    if not isinstance(raw, dict):
        return None
    if kind == "series":
        sid = str(raw.get("series_id", "")).strip()
    else:
        sid = str(raw.get("stream_id", "")).strip()
    name = str(raw.get("name", "")).strip()
    if not sid or not name:
        return None
    icon = str(raw.get("stream_icon") or raw.get("cover") or "").strip()
    return MediaItem(
        kind=kind,
        stream_id=sid,
        name=name,
        category_id=str(raw.get("category_id", "")).strip(),
        icon=icon,
        extension=str(raw.get("container_extension", "")).strip(),
        epg_channel_id=str(raw.get("epg_channel_id", "")).strip(),
        rating=str(raw.get("rating", "")).strip(),
        added=str(raw.get("added", "")).strip(),
    )
