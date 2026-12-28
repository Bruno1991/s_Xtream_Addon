"""Cliente para integração robusta com a API Xtream Codes (player_api.php)."""

from __future__ import annotations

import re
import socket
from contextlib import suppress
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

from sxtream.infrastructure.http import HttpClient

_CONNECT_TIMEOUT_S = 4.0
_CHECK_TIMEOUT_S = 6.0


def _accepts_connection(server: str) -> bool:
    """Só abre a conexão TCP: não gasta uma das conexões de vídeo da conta."""
    try:
        parts = urlsplit(server)
        port = parts.port or (443 if parts.scheme == "https" else 80)
        with socket.create_connection((parts.hostname or "", port), timeout=_CONNECT_TIMEOUT_S):
            return True
    except (OSError, ValueError):
        return False


class XtreamClient:
    """Consome endpoints do provedor Xtream e gera URLs diretas de streaming."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        http: HttpClient | None = None,
        backup_servers: str = "",
        active_server: str = "",
        on_server_change: Callable[[str], None] | None = None,
    ) -> None:
        primary = self._normalize_host(host)
        backups = map(self._normalize_host, re.split(r"[,;\s]+", backup_servers))
        self.servers = tuple(dict.fromkeys(s for s in (primary, *backups) if s)) if primary else ()
        # Endereço em uso: o último que respondeu, se ainda estiver na lista.
        self.host = active_server if active_server in self.servers else primary
        self._answered = ""
        self._on_server_change = on_server_change
        self.username = username.strip()
        self.password = password.strip()
        # O painel Xtream costuma usar certificado autoassinado: só este cliente
        # pode cair para TLS tolerante (e apenas em falha de certificado).
        self.http = http or HttpClient(allow_insecure_fallback=True)

    @staticmethod
    def _normalize_host(host: str) -> str:
        """Normaliza e valida o host informado pelo usuário."""
        value = host.strip().rstrip("/")
        if not value:
            return ""
        if not value.startswith(("http://", "https://")):
            value = "http://" + value
        try:
            parts = urlsplit(value)
        except ValueError:
            return ""
        return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))

    @property
    def is_configured(self) -> bool:
        """Verifica se as credenciais mínimas foram preenchidas."""
        return bool(self.host and self.username and self.password)

    def request(
        self,
        action: str,
        request_timeout: float | None = None,
        **params: object,
    ) -> Any:
        """Executa uma chamada autenticada à API player_api.php."""
        if not self.is_configured:
            raise ValueError("Servidor Xtream não configurado nas configurações do add-on")

        query = {
            "username": self.username,
            "password": self.password,
            **({"action": action} if action else {}),
            **{key: str(value) for key, value in params.items() if value is not None},
        }
        path = f"player_api.php?{urlencode(query)}"
        error: RuntimeError | None = None
        empty: Any = None
        for server in self._servers_to_try():
            # Testa a conexão antes (o pedido espera até 30 s), menos em quem já respondeu.
            if (
                len(self.servers) > 1
                and server != self._answered
                and not _accepts_connection(server)
            ):
                continue
            try:
                data = self.http.get_json(f"{server}/{path}", timeout=request_timeout)
            except RuntimeError as exc:
                cause = exc.__cause__
                if isinstance(cause, HTTPError) and cause.code in {401, 403}:
                    raise  # conta recusada: outro endereço do mesmo painel não muda isso
                error = exc
                continue
            if not data and len(self.servers) > 1:
                empty = data  # servidor quebrado também responde vazio: confere nos outros
                continue
            self._answered = server
            self._use_server(server)
            return data
        if empty is not None:
            return empty
        raise error or RuntimeError("Nenhum servidor Xtream respondeu")

    def _servers_to_try(self) -> list[str]:
        return [self.host, *(server for server in self.servers if server != self.host)]

    def _use_server(self, server: str) -> None:
        if server != self.host:
            self.host = server
            if self._on_server_change is not None:
                self._on_server_change(server)

    def ensure_reachable(self) -> None:
        """Antes de reproduzir: consulta leve à conta, que troca para um reserva se preciso."""
        if len(self.servers) > 1:
            with suppress(RuntimeError):
                self.request("", request_timeout=_CHECK_TIMEOUT_S)

    def get_series_info(self, series_id: str) -> dict[str, Any]:
        """Obtém temporadas e episódios de uma série, com `info` sempre como dict.

        Painéis Xtream mandam `"info": []` quando não há dados; normalizar aqui evita
        guardas espalhadas em quem lê a série ou os episódios.
        """
        data = self.request("get_series_info", series_id=series_id)
        if not isinstance(data, dict):
            return {}
        if not isinstance(data.get("info"), dict):
            data["info"] = {}
        episodes = data.get("episodes")
        if isinstance(episodes, dict):
            for season_episodes in episodes.values():
                for episode in season_episodes if isinstance(season_episodes, list) else ():
                    if isinstance(episode, dict) and not isinstance(episode.get("info"), dict):
                        episode["info"] = {}
        return data

    def xmltv_url(self) -> str:
        """Gera a URL XMLTV autorizada do provedor sem realizar a requisição."""
        if not self.is_configured:
            raise ValueError("Servidor Xtream não configurado")
        query = urlencode({"username": self.username, "password": self.password})
        return f"{self.host}/xmltv.php?{query}"

    def stream_url(self, media_type: str, stream_id: str, extension: str = "") -> str:
        """Gera a URL de streaming final no momento da reprodução."""
        if not self.is_configured:
            raise ValueError("Servidor Xtream não configurado")
        roots = {"live": "live", "vod": "movie", "series": "series"}
        root = roots.get(media_type, "live")
        ext = extension.lstrip(".") or ("ts" if media_type == "live" else "mp4")
        username, password = (quote(value, safe="") for value in (self.username, self.password))
        return f"{self.host}/{root}/{username}/{password}/{stream_id}.{ext}"
