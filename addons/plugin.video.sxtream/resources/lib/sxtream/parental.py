"""Controle parental: PIN de 4 dígitos, conteúdo adulto e filtro do perfil Kids."""

from __future__ import annotations

import re

from sxtream_epg import strip_accents

PIN_DIGITS = 4
# Com "true", a tela de ajustes do Kodi só mostra o botão de desbloquear (settings.xml).
SETTINGS_LOCK = "settings_locked"


# Mesmas regras do app (AdultText.kt). Sem palavras soltas como "hot" ou "sexy": escondiam
# Hot Wheels e Red Hot Chili Peppers. "Adult Swim" é desenho.
_ADULT_WORDS = re.compile(
    r"(?<![^\W_])(?:adult(?!\s*swim)(?:[oa]s?|s)?|xxx|porn\w*|erotic\w*|onlyfans|playboy|"
    r"sexy\s*hot|hentai|brazzers|hustler|penthouse)(?![^\W_])"
)
_ADULT_AGE = re.compile(r"(?<!\d)(?:\+\s?18|18\s?\+)(?!\d)")


def is_restricted(name: str = "", category_name: str = "") -> bool:
    """Conteúdo adulto pelo nome do título ou da categoria."""
    text = strip_accents(f"{name} {category_name}").lower()
    return bool(_ADULT_WORDS.search(text) or _ADULT_AGE.search(text))


_KIDS_CATEGORY = re.compile(
    # Mesma lista do app (ParentalPolicy.kt).
    r"\b(infantil|infantis|kids?|criancas?|disney|pixar|nickelodeon|nick\s*jr|gloob|boomerang|"
    r"dreamworks|tooncast|baby\s*tv|animes?|animacao|animacoes|desenhos?|cartoon)\b"
)


def is_kids_category(name: str) -> bool:
    """Categoria liberada no perfil Kids: infantil pelo nome e nunca adulta."""
    return bool(_KIDS_CATEGORY.search(strip_accents(name).lower())) and not is_restricted(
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
    addon.setSetting(SETTINGS_LOCK, "true")
    notify_success("Controle Parental", "PIN cadastrado")
    return True


def _check_pin(addon: object, saved: str, reason: str) -> bool:
    from sxtream_core.notifications import notify_error

    entered = _ask_pin(f"Digite o PIN ({reason})", saved)
    if not entered:
        return False
    # Até a 1.2.1 o PIN criado era cortado em 6 dígitos, sem avisar.
    if saved not in (entered, entered[:6]):
        notify_error("Controle Parental", "PIN incorreto")
        return False
    return True


def verify_parental_pin(addon: object, reason: str = "Conteúdo Restrito") -> bool:
    """Pede o PIN; sem PIN cadastrado, pede para criar um."""
    from sxtream_core.notifications import notify_info

    saved = _saved_pin(addon)
    if not saved:
        return create_pin(addon)
    if not _check_pin(addon, saved, reason):
        return False
    if not _is_valid_pin(saved):
        notify_info("Controle Parental", f"O PIN agora tem {PIN_DIGITS} dígitos. Crie um novo.")
        create_pin(addon)
    return True


def change_pin(addon: object) -> None:
    saved = _saved_pin(addon)
    if not saved or _check_pin(addon, saved, "Trocar PIN"):
        create_pin(addon)


def ensure_pin(addon: object) -> bool:
    """Garante que existe um PIN, sem pedir o que já existe."""
    return bool(_saved_pin(addon)) or create_pin(addon)


def lock_settings(addon: object) -> None:
    """Com PIN cadastrado, o "Configurar" do Kodi também não mostra os ajustes."""
    if _saved_pin(addon) and addon.getSetting(SETTINGS_LOCK) != "true":
        addon.setSetting(SETTINGS_LOCK, "true")


def open_settings(addon: object) -> None:
    """Abre os ajustes; com PIN cadastrado, só depois dele, e volta a travar ao fechar."""
    import xbmcaddon

    if not _saved_pin(addon):
        addon.openSettings()
        return
    if not verify_parental_pin(addon, reason="Configurações"):
        return
    addon.setSetting(SETTINGS_LOCK, "false")
    try:
        addon.openSettings()  # só volta quando a janela fecha
    finally:
        # Outra instância: esta ainda tem os valores de antes da janela.
        lock_settings(xbmcaddon.Addon())
