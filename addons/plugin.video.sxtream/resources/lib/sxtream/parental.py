"""Controle parental: PIN de 4 dígitos, conteúdo adulto e filtro do perfil Kids."""

from __future__ import annotations

import re
import unicodedata

PIN_DIGITS = 4
RESTRICTED_KEYWORDS = [
    "xxx",
    "adulto",
    "adultos",
    "adult",
    "adults",
    "+18",
    "18+",
    "18 +",
    "porn",
    "porno",
    "erotico",
    "erotica",
    "eroticos",
    "eroticas",
    "for adults",
    "playboy",
    "sexy",
    "hot",
    "venus",
    "red light",
    "redlight",
    "prive",
    "sensual",
    "hentai",
    "hustler",
    "brazzers",
    "penthouse",
    "manpack",
]


def _normalize_text(text: str) -> str:
    """Remove acentuação e converte para minúsculas para comparação uniforme."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in normalized if not unicodedata.combining(c))
    return ascii_text.lower()


_WORD_BOUNDARY_PATTERNS = [
    re.compile(r"(?:^|\W|_)" + re.escape(kw) + r"(?:$|\W|_)", re.IGNORECASE)
    for kw in RESTRICTED_KEYWORDS
]


def is_restricted(
    name: str = "", plot: str = "", category_name: str = "", tmdb_adult: bool = False
) -> bool:
    """Verifica se o conteúdo ou categoria possui classificação restrita/adulta."""
    if tmdb_adult:
        return True

    text_to_check = _normalize_text(f"{name} {category_name} {plot}")
    return any(pattern.search(text_to_check) for pattern in _WORD_BOUNDARY_PATTERNS)


_KIDS_CATEGORY = re.compile(
    # Mesma lista do app (ParentalPolicy.kt).
    r"\b(infantil|infantis|kids?|criancas?|disney|pixar|nickelodeon|nick\s*jr|gloob|boomerang|"
    r"dreamworks|tooncast|baby\s*tv|animes?|animacao|animacoes|desenhos?|cartoon)\b"
)


def is_kids_category(name: str) -> bool:
    """Categoria liberada no perfil Kids: infantil pelo nome e nunca adulta."""
    return bool(_KIDS_CATEGORY.search(_normalize_text(name))) and not is_restricted(
        category_name=name
    )


def _is_valid_pin(pin: str) -> bool:
    return re.fullmatch(rf"[0-9]{{{PIN_DIGITS}}}", pin) is not None


def _saved_pin(addon: object) -> str:
    """PIN salvo; o que tem letras não serve, porque o teclado do Kodi só digita números."""
    pin = str(addon.getSetting("parental_pin") or "").strip()
    return pin if re.fullmatch(r"[0-9]+", pin) else ""


def _ask_pin(heading: str) -> str:
    import xbmcgui

    # numeric(tipo, título, valor inicial, esconder o que é digitado)
    return str(xbmcgui.Dialog().numeric(0, heading, "", True) or "").strip()


def create_pin(addon: object) -> bool:
    from sxtream_core.notifications import notify_error, notify_success

    pin = _ask_pin(f"Crie um PIN de {PIN_DIGITS} dígitos")
    if not pin:
        return False
    if not _is_valid_pin(pin):
        notify_error("Controle Parental", f"O PIN precisa ter {PIN_DIGITS} dígitos.")
        return False
    if _ask_pin("Digite o novo PIN de novo") != pin:
        notify_error("Controle Parental", "Os PINs digitados não conferem.")
        return False
    addon.setSetting("parental_pin", pin)
    notify_success("Controle Parental", "PIN cadastrado")
    return True


def verify_parental_pin(addon: object, reason: str = "Conteúdo Restrito") -> bool:
    """Pede o PIN; sem PIN cadastrado, pede para criar um."""
    from sxtream_core.notifications import notify_error, notify_info

    saved = _saved_pin(addon)
    if not saved:
        return create_pin(addon)
    entered = _ask_pin(f"Digite o PIN ({reason})")
    if not entered:
        return False
    # Até a 1.2.1 o PIN criado era cortado em 6 dígitos, sem avisar.
    if saved not in (entered, entered[:6]):
        notify_error("Controle Parental", "PIN incorreto")
        return False
    if not _is_valid_pin(saved):
        notify_info("Controle Parental", f"O PIN agora tem {PIN_DIGITS} dígitos. Crie um novo.")
        create_pin(addon)
    return True


def change_pin(addon: object) -> None:
    # Sem PIN, ou com um do formato antigo, a própria conferência já pede o novo.
    had_valid_pin = _is_valid_pin(_saved_pin(addon))
    if verify_parental_pin(addon, reason="Trocar PIN") and had_valid_pin:
        create_pin(addon)


def ensure_pin(addon: object) -> bool:
    """Garante que existe um PIN, sem pedir o que já existe."""
    return bool(_saved_pin(addon)) or create_pin(addon)


def verify_settings_access(addon: object) -> bool:
    """Os ajustes só pedem PIN quando há um cadastrado."""
    return not _saved_pin(addon) or verify_parental_pin(addon, reason="Configurações")
