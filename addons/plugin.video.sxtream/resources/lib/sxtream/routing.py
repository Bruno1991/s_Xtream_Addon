from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode


@dataclass(frozen=True)
class Request:
    base_url: str
    handle: int
    params: dict[str, str]
    # Vai em todo link gerado; distingue os perfis no cache de listas do Kodi.
    profile: str = ""

    @property
    def action(self) -> str:
        return self.params.get("action", "home")

    @classmethod
    def from_argv(cls, argv: list[str]) -> Request:
        base_url = argv[0] if argv else "plugin://plugin.video.sxtream/"
        handle = int(argv[1]) if len(argv) > 1 and argv[1] else -1
        query = argv[2][1:] if len(argv) > 2 and argv[2].startswith("?") else ""
        params = dict(parse_qsl(query))
        params.pop("profile", None)  # quem decide o perfil são os ajustes, não o link
        return cls(base_url=base_url, handle=handle, params=params)

    def url(self, **params: object) -> str:
        clean = {key: str(value) for key, value in params.items() if value is not None}
        if self.profile:
            clean["profile"] = self.profile
        return f"{self.base_url}?{urlencode(clean)}"
