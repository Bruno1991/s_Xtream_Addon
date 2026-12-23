# -*- coding: utf-8 -*-
"""Login por CPF/CNPJ pelo painel central CRD Hub (DezPila).

Portado de core/xtream/DezPilaApiClient.kt do sXtream. Opcional: só é usado
quando o usuário escolhe o modo de login "CPF" nas configurações. Devolve as
credenciais Xtream (usuário/senha/servidores) que então alimentam o
XtreamClient normal.

Sem downgrade silencioso HTTPS->HTTP; mascara dados sensíveis em erros.
"""
from __future__ import annotations

import json
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import List, Optional

from .xtream import XtreamError, normalize_server, redact

DEFAULT_API_BASE = "https://api.crdhub.cloud/v1"
DEFAULT_CPF_API_BASE = "https://api.crdhub.cloud"
DEFAULT_PROJECT = "dezpila"
DEFAULT_FIXED_CODE = "1060"
DEFAULT_FALLBACK_SERVER = "http://autopecasuniweb.bond"


@dataclass
class DezPilaConfig:
    api_bases: List[str] = field(default_factory=lambda: [DEFAULT_API_BASE])
    cpf_api_base: str = DEFAULT_CPF_API_BASE
    project: str = DEFAULT_PROJECT
    fixed_code: str = DEFAULT_FIXED_CODE
    fallback_server: str = DEFAULT_FALLBACK_SERVER


@dataclass
class DezPilaCredentials:
    code: str
    username: str
    password: str
    servers: List[str] = field(default_factory=list)


def clean_cpf_cnpj(raw: str) -> str:
    return "".join(ch for ch in (raw or "") if ch.isdigit())[:14]


def _post_json(url: str, payload: dict, timeout: int = 20) -> str:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "Accept": "application/json",
    }, method="POST")
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, errors="replace")


def _get(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"Cache-Control": "no-store"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, errors="replace")


class DezPilaClient:
    def __init__(self, config: Optional[DezPilaConfig] = None):
        self.config = config or DezPilaConfig()

    def login_by_cpf(self, cpf_input: str, device_name: str, device_id: str,
                     app_version: str) -> DezPilaCredentials:
        cpf = clean_cpf_cnpj(cpf_input)
        if len(cpf) not in (11, 14):
            raise XtreamError(
                "Digite o CPF (11 dígitos) ou CNPJ (14 dígitos) completo.", kind="validation")
        base = self.config.cpf_api_base.strip().rstrip("/")
        url = "%s/v1/login.php" % base
        payload = {
            "projeto": self.config.project,
            "cpf": cpf,
            "aparelho": "%s · %s" % (device_name or "sXtream", device_id),
            "app": "sXtream-Kodi %s" % app_version,
        }
        try:
            raw = _post_json(url, payload)
        except urllib.error.HTTPError as e:
            raise XtreamError("Erro HTTP %d no servidor de CPF." % e.code, kind="network")
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            raise XtreamError(redact(str(e) or "Sem conexão com o login.", cpf), kind="network")

        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            raise XtreamError("Resposta inválida do servidor de login.", kind="parse")

        if not parsed.get("ok") or not parsed.get("user") or not parsed.get("pass"):
            msg = parsed.get("msg") or "CPF não encontrado ou sem acesso ativo."
            raise XtreamError(msg, kind="auth")

        code = str(parsed.get("code") or self.config.fixed_code).strip()
        servers = self._fetch_servers(code, device_id, device_name, app_version)
        return DezPilaCredentials(
            code=code,
            username=str(parsed["user"]).strip(),
            password=str(parsed["pass"]),
            servers=servers,
        )

    def _fetch_servers(self, code: str, device_id: str, model: str,
                       app_version: str) -> List[str]:
        bases = [b.strip().rstrip("/") for b in self.config.api_bases
                 if b.strip().lower().startswith(("http://", "https://"))]
        q = urllib.parse.urlencode({
            "action": "config",
            "code": code or self.config.fixed_code,
            "mac": device_id,
            "os": "android",
            "model": model or "sXtream",
            "v": app_version,
        })
        ordered: List[str] = []
        for base in bases:
            try:
                raw = _get("%s/app.php?%s" % (base, q))
                parsed = json.loads(raw)
            except Exception:
                continue
            if parsed.get("ok") and parsed.get("server"):
                for raw_srv in [parsed.get("server"), parsed.get("server_backup"),
                                self.config.fallback_server]:
                    clean = normalize_server(raw_srv or "")
                    if clean and clean not in ordered:
                        ordered.append(clean)
                return ordered
        # Falhou tudo: usa só o fallback.
        fb = normalize_server(self.config.fallback_server)
        return [fb] if fb else []
