"""Sincronização na rede local com o app sXtream e com outros Kodi (protocolo v2 do app).

Espelho de ``core/sync-lan/LanSyncEngine.kt`` e ``core/sync-model/SyncCrypto.kt``:

- descoberta por UDP: ``SXSYNC2|aparelho|marca|porta`` e resposta ``SXSYNC2_ACK|...``;
- troca por TCP: tamanho (4 bytes) + AES-256-GCM, nos dois sentidos;
- chave e marca saem da conta Xtream, então só aparelhos da mesma conta se falam e a
  credencial nunca trafega.

Mudou o protocolo em um lado, mude no outro: ``tests/test_lan_sync.py`` e
``KodiInteropTest.kt`` usam o mesmo vetor.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import select
import socket
import struct
import threading
import time
import uuid
from contextlib import suppress
from typing import Any, Callable, Dict, NamedTuple
from urllib.parse import urlsplit

from sxtream.infrastructure.aes_gcm import AesGcm

DISCOVERY_PORT = 48621
MAX_PAYLOAD_BYTES = 1024 * 1024
_PROBE = "SXSYNC2"
_ACK = "SXSYNC2_ACK"
_PBKDF2_ITERATIONS = 210_000
_KNOWN_ENDPOINTS = re.compile(r"/(?:player_api|get|xmltv|panel_api)\.php$", re.IGNORECASE)

Snapshot = Dict[str, Any]


class Account(NamedTuple):
    server: str
    username: str
    password: str


class Peer(NamedTuple):
    device_id: str
    host: str
    port: int


class Secret(NamedTuple):
    """Segredo derivado da conta: a cifra e a marca pública usada na descoberta."""

    cipher: AesGcm
    tag: str


def normalize_server(url: str) -> str:
    """Mesma normalização do app (``normalizeServerUrl``): a chave depende dela."""
    raw = url.strip()
    if not raw:
        return ""
    parts = urlsplit(raw if "://" in raw else "http://" + raw)
    scheme, host = parts.scheme.lower(), (parts.hostname or "").lower()
    if scheme not in {"http", "https"} or not host:
        return ""
    if ":" in host:
        host = f"[{host}]"
    default_port = 80 if scheme == "http" else 443
    port = f":{parts.port}" if parts.port and parts.port != default_port else ""
    return f"{scheme}://{host}{port}{_KNOWN_ENDPOINTS.sub('', parts.path).rstrip('/')}"


_secret_lock = threading.Lock()
_secret_cache: dict[Account, Secret] = {}


def derive_secret(account: Account) -> Secret:
    """PBKDF2 custa até alguns segundos em TV Box: calcula uma vez por conta."""
    with _secret_lock:
        secret = _secret_cache.get(account)
        if secret is None:
            server = normalize_server(account.server).lower()
            user = account.username.strip()
            key = hashlib.pbkdf2_hmac(
                "sha256",
                f"{server}|{user}|{account.password}".encode(),
                f"sxtream-lan-key-v2|{server}|{user}".encode(),
                _PBKDF2_ITERATIONS,
            )
            tag = hmac.new(key, b"sxtream-lan-tag-v2", hashlib.sha256).hexdigest()[:16]
            secret = Secret(AesGcm(key), tag)
            _secret_cache.clear()
            _secret_cache[account] = secret
        return secret


def get_device_id(profile_path: str) -> str:
    """Identificador aleatório e persistente deste aparelho na rede local."""
    path = os.path.join(profile_path, "device_id.txt")
    with suppress(OSError), open(path, encoding="utf-8") as fh:
        saved = fh.read().strip()
        if saved:
            return saved
    device_id = f"kodi_{uuid.uuid4().hex[:12]}"
    with suppress(OSError):
        os.makedirs(profile_path, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(device_id)
    return device_id


# ---------- Mensagens ----------


def _parse_message(data: bytes) -> tuple[str, str, str, int] | None:
    parts = data.decode("utf-8", "replace").strip().split("|")
    if len(parts) != 4:
        return None
    try:
        return parts[0], parts[1], parts[2], int(parts[3])
    except ValueError:
        return None


def _read_exact(sock: socket.socket, size: int, deadline: float) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Tempo esgotado na sincronização")
        sock.settimeout(remaining)
        chunk = sock.recv(min(65536, size - len(chunks)))
        if not chunk:
            raise ConnectionError("Conexão encerrada antes do fim")
        chunks += chunk
    return bytes(chunks)


def _receive(sock: socket.socket, secret: Secret, timeout: float) -> Snapshot | None:
    deadline = time.monotonic() + timeout
    (size,) = struct.unpack(">i", _read_exact(sock, 4, deadline))
    if not 0 < size <= MAX_PAYLOAD_BYTES:
        return None
    plain = secret.cipher.decrypt(_read_exact(sock, size, deadline), secret.tag.encode())
    if plain is None:
        return None
    data = json.loads(plain.decode("utf-8"))
    return data if isinstance(data, dict) else None


def _send(sock: socket.socket, secret: Secret, snapshot: Snapshot) -> None:
    plain = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = secret.cipher.encrypt(plain, secret.tag.encode())
    sock.sendall(struct.pack(">i", len(payload)) + payload)


# ---------- Quem procura ----------


def _broadcast_addresses() -> list[str]:
    """Broadcast geral e o da rede em uso (há roteador que só entrega o segundo)."""
    targets = ["255.255.255.255"]
    with suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1", 9))  # não envia nada: só descobre o IP de saída
        targets.append(sock.getsockname()[0].rsplit(".", 1)[0] + ".255")
    return targets


def discover_peers(
    secret: Secret,
    device_id: str,
    timeout: float = 1.8,
    port: int = DISCOVERY_PORT,
    targets: list[str] | None = None,
) -> list[Peer]:
    """Aparelhos da mesma conta que responderam na rede local."""
    probe = f"{_PROBE}|{device_id}|{secret.tag}|-1".encode()
    found: dict[str, Peer] = {}
    addresses = targets or _broadcast_addresses()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        deadline = time.monotonic() + timeout
        next_send = 0.0
        while time.monotonic() < deadline:
            if time.monotonic() >= next_send:
                for address in addresses:
                    with suppress(OSError):
                        sock.sendto(probe, (address, port))
                next_send = time.monotonic() + 0.7
            sock.settimeout(0.3)
            try:
                data, origin = sock.recvfrom(512)
            except OSError:  # inclui o timeout e o "porta inalcançável" do Windows
                continue
            message = _parse_message(data)
            if message is None:
                continue
            kind, peer_id, tag, peer_port = message
            if (
                kind == _ACK
                and peer_id != device_id
                and hmac.compare_digest(tag.encode(), secret.tag.encode())
                and 0 < peer_port < 65536
            ):
                found[peer_id] = Peer(peer_id, origin[0], peer_port)
    return list(found.values())


def exchange(host: str, port: int, secret: Secret, snapshot: Snapshot) -> Snapshot | None:
    """Envia os dados locais e recebe os do outro aparelho."""
    with socket.create_connection((host, port), timeout=4) as sock:
        sock.settimeout(10)
        _send(sock, secret, snapshot)
        return _receive(sock, secret, timeout=20)


def sync_now(
    account: Account,
    device_id: str,
    load: Callable[[], Snapshot],
    apply: Callable[[Snapshot], dict[str, int]],
    port: int = DISCOVERY_PORT,
    targets: list[str] | None = None,
) -> dict[str, int]:
    """Procura aparelhos da mesma conta e troca os dados com cada um."""
    secret = derive_secret(account)
    peers = discover_peers(secret, device_id, port=port, targets=targets)
    totals = {"peers_found": len(peers), "peers_synced": 0}
    for peer in peers:
        try:
            remote = exchange(peer.host, peer.port, secret, load())
            if remote is None:
                continue
            for key, value in apply(remote).items():
                totals[key] = totals.get(key, 0) + value
            totals["peers_synced"] += 1
        except (OSError, ValueError):
            continue
    return totals


# ---------- Quem responde ----------


class LanSyncServer:
    """Responde à descoberta e à troca de dados em uma única thread, até ``stop()``."""

    def __init__(
        self,
        account: Account,
        device_id: str,
        load: Callable[[], Snapshot],
        apply: Callable[[Snapshot], dict[str, int]],
        port: int = DISCOVERY_PORT,
    ) -> None:
        self._account = account
        self._device_id = device_id
        self._load = load
        self._apply = apply
        self._discovery_port = port
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None
        self.tcp_port = 0

    def start(self) -> None:
        tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            tcp.bind(("0.0.0.0", 0))
            tcp.listen(4)
            # O app para PC e o Kodi podem dividir a porta no mesmo computador.
            udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            udp.bind(("0.0.0.0", self._discovery_port))
        except OSError:
            tcp.close()
            udp.close()
            raise
        self.tcp_port = tcp.getsockname()[1]
        self._thread = threading.Thread(
            target=self._serve, args=(tcp, udp), daemon=True, name="sXtream-LanSync"
        )
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(3)

    def _serve(self, tcp: socket.socket, udp: socket.socket) -> None:
        with tcp, udp:
            secret = derive_secret(self._account)
            while not self._stopping.is_set():
                ready, _, _ = select.select([tcp, udp], [], [], 0.5)
                # Pacote malformado ou aparelho que caiu no meio não derruba o serviço.
                if udp in ready:
                    with suppress(Exception):
                        self._answer_probe(udp, secret)
                if tcp in ready:
                    with suppress(Exception):
                        client, _origin = tcp.accept()
                        with client:
                            self._answer_exchange(client, secret)

    def _answer_probe(self, udp: socket.socket, secret: Secret) -> None:
        data, origin = udp.recvfrom(512)
        message = _parse_message(data)
        if message is None:
            return
        kind, peer_id, tag, _port = message
        same_account = hmac.compare_digest(tag.encode(), secret.tag.encode())
        if kind == _PROBE and peer_id != self._device_id and same_account:
            reply = f"{_ACK}|{self._device_id}|{secret.tag}|{self.tcp_port}"
            udp.sendto(reply.encode(), origin)

    def _answer_exchange(self, client: socket.socket, secret: Secret) -> None:
        remote = _receive(client, secret, timeout=5)
        if remote is None:
            return
        self._apply(remote)
        client.settimeout(5)
        _send(client, secret, self._load())
