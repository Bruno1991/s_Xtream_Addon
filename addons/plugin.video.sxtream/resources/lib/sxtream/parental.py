"""Controle parental: PIN de 4 dígitos, conteúdo adulto e filtro do perfil Kids."""

from __future__ import annotations

import re
import unicodedata

PIN_DIGITS = 4


def _normalize_text(text: str) -> str:
    """Remove acentuação e converte para minúsculas para comparação uniforme."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in normalized if not unicodedata.combining(c))
    return ascii_text.lower()


# Mesmas regras do app (AdultText.kt). Sem palavras soltas como "hot" ou "sexy": escondiam
# Hot Wheels e Red Hot Chili Peppers. "Adult Swim" é desenho.
_ADULT_WORDS = re.compile(
    r"(?<![^\W_])(?:adult(?!\s*swim)(?:[oa]s?|s)?|xxx|porn\w*|erotic\w*|onlyfans|playboy|"
    r"sexy\s*hot|hentai|brazzers)(?![^\W_])"
)
_ADULT_AGE = re.compile(r"(?<!\d)(?:\+\s?18|18\s?\+)(?!\d)")


def is_restricted(name: str = "", category_name: str = "") -> bool:
    """Conteúdo adulto pelo nome do título ou da categoria."""
    text = _normalize_text(f"{name} {category_name}")
    return bool(_ADULT_WORDS.search(text) or _ADULT_AGE.search(text))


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
    return str(addon.getSetting("parental_pin") or "").strip()


def _ask_pin(heading: str, saved: str = "") -> str:
    """Pede o PIN sem mostrar o que é digitado; senha antiga com letras usa o outro teclado."""
    import xbmcgui

    dialog = xbmcgui.Dialog()
    if saved and not saved.isdigit():
        hidden = xbmcgui.ALPHANUM_HIDE_INPUT
        return str(dialog.input(heading, type=xbmcgui.INPUT_ALPHANUM, option=hidden)).strip()
    # numeric(tipo, título, valor inicial, esconder o que é digitado)
    return str(dialog.numeric(0, heading, "", True) or "").strip()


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
    entered = _ask_pin(f"Digite o PIN ({reason})", saved)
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
