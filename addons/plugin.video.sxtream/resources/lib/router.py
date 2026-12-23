# -*- coding: utf-8 -*-
"""Roteamento e construção das telas do Kodi.

Reproduz a navegação do sXtream dentro da interface do Kodi: Início com Ao Vivo,
Filmes, Séries, Busca e Conta; dentro de cada um, categorias e itens; player
nativo do Kodi para tocar.
"""
from __future__ import annotations

import sys
import urllib.parse
from typing import Dict, Optional

import xbmcgui
import xbmcplugin

from . import cache, kodi
from .textutil import clean_name
from .xtream import Account, MediaItem, XtreamClient, XtreamError

_HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 else -1
_BASE = sys.argv[0]

# Rótulos de menu (ids em strings.po)
S_LIVE, S_VOD, S_SERIES, S_SEARCH, S_ACCOUNT = 30100, 30101, 30102, 30103, 30104
S_SETTINGS, S_ALL, S_CLEARCACHE = 30105, 30106, 30107


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------

def url_for(**kwargs) -> str:
    return _BASE + "?" + urllib.parse.urlencode(
        {k: v for k, v in kwargs.items() if v is not None})


def parse_params(query: str) -> Dict[str, str]:
    return dict(urllib.parse.parse_qsl(query.lstrip("?")))


def _ttl_seconds() -> int:
    return max(0, kodi.get_int("catalog_ttl_hours", 6)) * 3600


def _client() -> Optional[XtreamClient]:
    account = kodi.build_account()
    if account is None:
        return None
    return XtreamClient(account)


def _add_dir(label: str, target_url: str, art: Optional[Dict[str, str]] = None,
             info: Optional[Dict[str, str]] = None, playable: bool = False,
             content_type: str = "video") -> None:
    li = xbmcgui.ListItem(label=label)
    if art:
        li.setArt(art)
    if info:
        li.setInfo(content_type, info)
    if playable:
        li.setProperty("IsPlayable", "true")
    xbmcplugin.addDirectoryItem(_HANDLE, target_url, li, isFolder=not playable)


def _end(content: Optional[str] = None) -> None:
    if content:
        xbmcplugin.setContent(_HANDLE, content)
    # Padrão: ordem do painel (IPTV). O usuário ainda pode ordenar por nome.
    xbmcplugin.addSortMethod(_HANDLE, xbmcplugin.SORT_METHOD_UNSORTED)
    xbmcplugin.addSortMethod(_HANDLE, xbmcplugin.SORT_METHOD_LABEL_IGNORE_THE)
    xbmcplugin.endOfDirectory(_HANDLE)


# ---------------------------------------------------------------------------
# Telas
# ---------------------------------------------------------------------------

def show_root() -> None:
    if kodi.build_account() is None:
        if kodi.login_mode() == 1:
            _add_dir(kodi.tr(30114), url_for(action="cpf_login"),
                     {"icon": "DefaultUser.png"})
        _add_dir(kodi.tr(S_SETTINGS) + "  ▸  (configure sua conta)",
                 url_for(action="settings"))
        _end()
        return
    _add_dir(kodi.tr(S_LIVE), url_for(action="categories", kind="live"),
             {"icon": "DefaultAddonPVRClient.png"})
    _add_dir(kodi.tr(S_VOD), url_for(action="categories", kind="vod"),
             {"icon": "DefaultMovies.png"})
    _add_dir(kodi.tr(S_SERIES), url_for(action="categories", kind="series"),
             {"icon": "DefaultTVShows.png"})
    _add_dir(kodi.tr(S_SEARCH), url_for(action="search_menu"),
             {"icon": "DefaultAddonsSearch.png"})
    _add_dir(kodi.tr(S_ACCOUNT), url_for(action="account"),
             {"icon": "DefaultUser.png"})
    _add_dir(kodi.tr(S_SETTINGS), url_for(action="settings"),
             {"icon": "DefaultAddonService.png"})
    _add_dir(kodi.tr(S_CLEARCACHE), url_for(action="clear_cache"),
             {"icon": "DefaultAddonService.png"})
    _end()


def show_categories(kind: str) -> None:
    client = _client()
    if client is None:
        kodi.notify_error(kodi.tr(30200))
        _end()
        return
    key = "cat_%s" % kind
    data = cache.get(key, _ttl_seconds())
    if data is None:
        try:
            cats = client.categories(kind)
        except XtreamError as e:
            kodi.notify_error(e.message)
            _end()
            return
        data = [{"id": c.category_id, "name": c.name} for c in cats]
        cache.put(key, data)

    # "Todos" primeiro.
    _add_dir(kodi.tr(S_ALL), url_for(action="items", kind=kind, category_id="*"))
    for c in data:
        _add_dir(clean_name(c["name"]),
                 url_for(action="items", kind=kind, category_id=c["id"]))
    _end()


def show_items(kind: str, category_id: str) -> None:
    client = _client()
    if client is None:
        kodi.notify_error(kodi.tr(30200))
        _end()
        return
    cat = None if category_id == "*" else category_id
    key = "items_%s_%s" % (kind, category_id)
    raw = cache.get(key, _ttl_seconds())
    if raw is None:
        try:
            items = client.items(kind, cat)
        except XtreamError as e:
            kodi.notify_error(e.message)
            _end()
            return
        raw = [_item_to_dict(i) for i in items]
        cache.put(key, raw)

    if kodi.get_bool("hide_adult"):
        from .textutil import is_adult
        raw = [d for d in raw if not is_adult(d["name"])]

    for d in raw:
        _add_media_item(kind, d)

    content = {"live": "videos", "vod": "movies", "series": "tvshows"}[kind]
    _end(content)


def _item_to_dict(i: MediaItem) -> dict:
    return {
        "stream_id": i.stream_id, "name": i.name, "icon": i.icon,
        "extension": i.extension, "rating": i.rating, "epg": i.epg_channel_id,
    }


def _add_media_item(kind: str, d: dict) -> None:
    name = clean_name(d["name"])
    art = {"thumb": d["icon"], "icon": d["icon"], "poster": d["icon"]}
    info = {"title": name}
    if d.get("rating"):
        info["rating"] = _safe_float(d["rating"])
    if kind == "series":
        _add_dir(name, url_for(action="series", series_id=d["stream_id"]),
                 art, info, playable=False)
    elif kind == "vod":
        _add_dir(name, url_for(action="play_movie", stream_id=d["stream_id"],
                               ext=d["extension"]),
                 art, info, playable=True)
    else:  # live
        info["mediatype"] = "video"
        _add_dir(name, url_for(action="play_live", stream_id=d["stream_id"]),
                 art, info, playable=True)


def _safe_float(value: str):
    try:
        return float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        return 0.0


# -- Séries ------------------------------------------------------------------

def show_series(series_id: str) -> None:
    client = _client()
    if client is None:
        _end()
        return
    try:
        info = client.series_info(series_id)
    except XtreamError as e:
        kodi.notify_error(e.message)
        _end()
        return
    episodes = info.get("episodes") or {}
    if not isinstance(episodes, dict):
        episodes = {}
    for season in sorted(episodes.keys(), key=lambda s: _safe_int(s)):
        count = len(episodes[season]) if isinstance(episodes[season], list) else 0
        label = "%s %s (%d)" % (kodi.tr(30108), season, count)
        _add_dir(label, url_for(action="season", series_id=series_id, season=season))
    _end("seasons")


def show_season(series_id: str, season: str) -> None:
    client = _client()
    if client is None:
        _end()
        return
    try:
        info = client.series_info(series_id)
    except XtreamError as e:
        kodi.notify_error(e.message)
        _end()
        return
    eps = ((info.get("episodes") or {}).get(season)) or []
    for ep in eps:
        if not isinstance(ep, dict):
            continue
        ep_id = str(ep.get("id", "")).strip()
        title = clean_name(str(ep.get("title", "") or ep.get("name", "")))
        if not ep_id or not title:
            continue
        ext = str(ep.get("container_extension", "")).strip()
        li_info = {"title": title, "season": _safe_int(season),
                   "episode": _safe_int(ep.get("episode_num"))}
        _add_dir(title, url_for(action="play_episode", episode_id=ep_id, ext=ext),
                 None, li_info, playable=True)
    _end("episodes")


def _safe_int(value) -> int:
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return 0


# -- Playback ----------------------------------------------------------------

def _with_headers(url: str, account: Account) -> str:
    ua = urllib.parse.quote(account.effective_user_agent, safe="")
    return "%s|User-Agent=%s" % (url, ua)


def play_live(stream_id: str) -> None:
    client = _client()
    if client is None:
        xbmcplugin.setResolvedUrl(_HANDLE, False, xbmcgui.ListItem())
        return
    fmt = "m3u8" if kodi.get_bool("live_hls") else "ts"
    url = _with_headers(client.live_url(stream_id, fmt), client.account)
    _resolve(url)


def play_movie(stream_id: str, ext: str) -> None:
    client = _client()
    if client is None:
        xbmcplugin.setResolvedUrl(_HANDLE, False, xbmcgui.ListItem())
        return
    url = _with_headers(client.movie_url(stream_id, ext), client.account)
    _resolve(url)


def play_episode(episode_id: str, ext: str) -> None:
    client = _client()
    if client is None:
        xbmcplugin.setResolvedUrl(_HANDLE, False, xbmcgui.ListItem())
        return
    url = _with_headers(client.episode_url(episode_id, ext), client.account)
    _resolve(url)


def _resolve(url: str) -> None:
    li = xbmcgui.ListItem(path=url)
    li.setContentLookup(False)
    xbmcplugin.setResolvedUrl(_HANDLE, True, li)


# -- Busca -------------------------------------------------------------------

def show_search_menu() -> None:
    _add_dir(kodi.tr(S_LIVE), url_for(action="search", kind="live"))
    _add_dir(kodi.tr(S_VOD), url_for(action="search", kind="vod"))
    _add_dir(kodi.tr(S_SERIES), url_for(action="search", kind="series"))
    _end()


def show_search(kind: str) -> None:
    term = kodi.ask_text(kodi.tr(S_SEARCH))
    if not term:
        _end()
        return
    client = _client()
    if client is None:
        kodi.notify_error(kodi.tr(30200))
        _end()
        return
    key = "items_%s_*" % kind
    raw = cache.get(key, _ttl_seconds())
    if raw is None:
        try:
            raw = [_item_to_dict(i) for i in client.items(kind, None)]
        except XtreamError as e:
            kodi.notify_error(e.message)
            _end()
            return
        cache.put(key, raw)
    needle = term.lower()
    hits = [d for d in raw if needle in d["name"].lower()][:300]
    if kodi.get_bool("hide_adult"):
        from .textutil import is_adult
        hits = [d for d in hits if not is_adult(d["name"])]
    for d in hits:
        _add_media_item(kind, d)
    content = {"live": "videos", "vod": "movies", "series": "tvshows"}[kind]
    _end(content)


# -- Conta / manutenção ------------------------------------------------------

def show_account() -> None:
    client = _client()
    if client is None:
        kodi.open_settings()
        return
    try:
        info = client.login()
    except XtreamError as e:
        kodi.notify_error(e.message)
        return
    import datetime
    if info.expires_epoch:
        exp = datetime.datetime.fromtimestamp(info.expires_epoch).strftime("%d/%m/%Y")
    else:
        exp = "—"
    msg = "%s: %s\n%s: %s\n%s: %d/%d" % (
        kodi.tr(30110), info.status,
        kodi.tr(30111), exp,
        kodi.tr(30112), info.active_connections, info.max_connections)
    kodi.ok(kodi.tr(S_ACCOUNT), msg)


def clear_cache() -> None:
    cache.clear()
    kodi.notify(kodi.tr(30113))


def cpf_login() -> None:
    """Login por CPF/CNPJ pelo painel CRD Hub; grava as credenciais Xtream."""
    from .dezpila import DezPilaClient
    cpf = kodi.ask_text(kodi.tr(30114))
    if not cpf:
        _end()
        return
    try:
        creds = DezPilaClient().login_by_cpf(
            cpf_input=cpf,
            device_name="Kodi",
            device_id=kodi.device_id(),
            app_version=kodi.ADDON_VERSION,
        )
    except XtreamError as e:
        kodi.notify_error(e.message)
        _end()
        return
    if not creds.servers:
        kodi.notify_error(kodi.tr(30201))
        _end()
        return
    kodi.set_setting("server", creds.servers[0])
    kodi.set_setting("backup_server_1", creds.servers[1] if len(creds.servers) > 1 else "")
    kodi.set_setting("backup_server_2", creds.servers[2] if len(creds.servers) > 2 else "")
    kodi.set_setting("username", creds.username)
    kodi.set_setting("password", creds.password)
    cache.clear()
    kodi.notify(kodi.tr(30202))
    import xbmc
    xbmc.executebuiltin("Container.Refresh")


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def dispatch(query: str) -> None:
    params = parse_params(query)
    action = params.get("action")
    if action is None:
        show_root()
    elif action == "categories":
        show_categories(params["kind"])
    elif action == "items":
        show_items(params["kind"], params.get("category_id", "*"))
    elif action == "series":
        show_series(params["series_id"])
    elif action == "season":
        show_season(params["series_id"], params["season"])
    elif action == "play_live":
        play_live(params["stream_id"])
    elif action == "play_movie":
        play_movie(params["stream_id"], params.get("ext", ""))
    elif action == "play_episode":
        play_episode(params["episode_id"], params.get("ext", ""))
    elif action == "search_menu":
        show_search_menu()
    elif action == "search":
        show_search(params["kind"])
    elif action == "account":
        show_account()
    elif action == "settings":
        kodi.open_settings()
    elif action == "clear_cache":
        clear_cache()
    elif action == "cpf_login":
        cpf_login()
    else:
        show_root()
