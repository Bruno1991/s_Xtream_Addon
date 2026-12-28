from __future__ import annotations

from collections.abc import Sequence
from contextlib import suppress
from dataclasses import replace

from sxtream.app.services import AppContainer
from sxtream.app.sync import ensure_categories_loaded, ensure_streams_loaded
from sxtream.domain.catalog import first_backdrop
from sxtream.domain.models import KIDS_PROFILE, MAIN_PROFILE, MediaItem
from sxtream.events import notify_addon_in_use, notify_data_changed
from sxtream.navigation_contract import (
    HOME_ENTRIES,
    KIDS_HOME_ENTRIES,
    SECTION_FIXED_ENTRIES,
    VALID_SECTIONS,
)
from sxtream.parental import (
    change_pin,
    ensure_pin,
    is_restricted,
    verify_parental_pin,
    verify_settings_access,
)
from sxtream.routing import Request
from sxtream.ui.dialogs import show_sync_dialog


def _icon(scope: str, filename: str) -> str:
    from sxtream_core.artwork import artwork_path

    return artwork_path(scope, filename)


def _item_icon(section: str, icon_str: str) -> str:
    """Retorna uma URL de imagem válida ou o ícone oficial da respectiva seção."""
    if icon_str and (
        icon_str.startswith(("http://", "https://", "special://", "/")) or "\\" in icon_str
    ):
        return icon_str.strip()
    section_map = {
        "live": "live.png",
        "vod": "vod.png",
        "series": "series.png",
    }
    filename = section_map.get(section, "folder.png")
    return _icon("sxtream" if section in section_map else "common", filename)


def _normalize_tmdb_still_url(url: str) -> str:
    """Converte URLs cortadas de pôster vertical do TMDB em frames 16:9 autênticos."""
    if not url:
        return ""
    if "image.tmdb.org/t/p/w600_and_h900" in url:
        return url.replace("w600_and_h900_bestv2", "w500").replace("w600_and_h900", "w500")
    if "image.tmdb.org/t/p/w185" in url or "image.tmdb.org/t/p/w300" in url:
        return url.replace("/w185/", "/w500/").replace("/w300/", "/w500/")
    return url


def _series_artwork(info: dict[str, object], fanart: str) -> tuple[str, str, str]:
    """Capa, backdrop 16:9 e fanart de fundo de uma série a partir do get_series_info do Xtream."""
    cover = str(info.get("cover") or "")
    backdrop = first_backdrop(info.get("backdrop_path"))
    cover_url = cover if _is_remote_or_absolute(cover) else ""
    return cover, backdrop, backdrop or fanart or cover_url


def _is_remote_or_absolute(path: str) -> bool:
    return path.startswith(("http", "/"))


def _episode_thumbnail(
    episode: dict[str, object],
    series_backdrop: str = "",
    tmdb_ep_meta: dict[str, object] | None = None,
) -> str:
    """Prioriza um frame real 16:9 do episódio (TMDB / Xtream) e nunca a capa vertical."""
    if tmdb_ep_meta and tmdb_ep_meta.get("still_url"):
        return str(tmdb_ep_meta["still_url"])

    raw_info = episode.get("info")
    info = raw_info if isinstance(raw_info, dict) else {}

    raw_thumb = str(
        info.get("still_path")
        or info.get("movie_image")
        or info.get("image")
        or episode.get("still_path")
        or episode.get("movie_image")
        or episode.get("image")
        or ""
    ).strip()

    if raw_thumb:
        normalized = _normalize_tmdb_still_url(raw_thumb)
        return _item_icon("series", normalized)

    if series_backdrop and _is_remote_or_absolute(series_backdrop):
        return series_backdrop

    return _item_icon("series", "")


def _local_hhmm(timestamp_utc: int) -> str:
    """Converte Unix timestamp UTC para HH:MM no fuso local do dispositivo."""
    from datetime import datetime, timezone

    dt_utc = datetime.fromtimestamp(timestamp_utc, tz=timezone.utc)
    return dt_utc.astimezone().strftime("%H:%M")


def _item_category_name(app: AppContainer, media_type: str, item_id: str) -> str:
    catalog = getattr(app, "catalog", None)
    if catalog is not None and hasattr(catalog, "get_item_category_name"):
        try:
            return str(catalog.get_item_category_name(media_type, item_id) or "")
        except Exception:
            return ""
    return ""


def _format_epg_card(
    channel_title: str,
    default_plot: str,
    now_prog: object | None,
    next_prog: object | None,
) -> tuple[str, str, dict[str, str]]:
    """Formata um card de canal com Agora/Próximo e progresso reutilizável."""
    import time

    if not now_prog and not next_prog:
        return (
            default_plot or f"{channel_title}\n\nProgramação indisponível",
            "Programação indisponível",
            {"EPG.Status": "unavailable", "EPG.Progress": "0"},
        )

    plot_parts: list[str] = []
    properties = {"EPG.Status": "available", "EPG.Progress": "0"}
    label2 = "Programação indisponível"
    if now_prog:
        start_label = _local_hhmm(now_prog.start_utc)
        end_label = _local_hhmm(now_prog.end_utc)
        plot_parts.append(
            f"[B][COLOR=FF4FC3F7]AGORA[/COLOR][/B]  {start_label} — {end_label}\n"
            f"[B]{now_prog.title}[/B]"
        )
        label2 = f"{start_label}  {now_prog.title}"
        duration = max(1, now_prog.end_utc - now_prog.start_utc)
        progress = max(
            0,
            min(100, int(((int(time.time()) - now_prog.start_utc) / duration) * 100)),
        )
        properties.update(
            {
                "EPG.NowTitle": now_prog.title,
                "EPG.NowStart": start_label,
                "EPG.NowEnd": end_label,
                "EPG.Progress": str(progress),
            }
        )
        if now_prog.description:
            plot_parts.append(f"\n{now_prog.description}")

    if next_prog:
        next_start = _local_hhmm(next_prog.start_utc)
        next_end = _local_hhmm(next_prog.end_utc)
        prefix = "\n\n" if plot_parts else ""
        plot_parts.append(f"{prefix}[B]A SEGUIR[/B]  {next_start} — {next_end}\n{next_prog.title}")
        properties.update(
            {
                "EPG.NextTitle": next_prog.title,
                "EPG.NextStart": next_start,
                "EPG.NextEnd": next_end,
            }
        )
        if not now_prog:
            label2 = f"A seguir {next_start}  {next_prog.title}"
        if next_prog.description and not now_prog:
            plot_parts.append(f"\n{next_prog.description}")

    full_plot = "".join(plot_parts).strip()
    return full_plot or default_plot or channel_title, label2, properties


def _render_media_items(
    request: Request,
    app: AppContainer,
    section: str,
    items: Sequence[MediaItem],
    fanart: str,
) -> None:
    """Renderiza cards padronizados de filmes ou séries (Categorias, Busca e Favoritos)."""
    from sxtream.ui.directory import add_folder

    if not items:
        return

    for item in items:
        icon_url = _item_icon(section, item.icon)
        fav_action = request.url(action="toggle_fav", section=section, stream_id=item.item_id)
        enrich_action = request.url(
            action="enrich",
            section=section,
            stream_id=item.item_id,
            title=item.name,
        )
        context_menu = [
            ("Adicionar/Remover Favoritos", f"RunPlugin({fav_action})"),
            ("Atualizar Metadados (TMDB)", f"RunPlugin({enrich_action})"),
        ]

        if section == "series":
            url = request.url(
                action="series_info",
                section=section,
                series_id=item.item_id,
                title=item.name,
            )
            add_folder(
                request.handle,
                item.name,
                url,
                icon=icon_url,
                poster=icon_url,
                fanart=item.fanart or fanart,
                is_folder=True,
                context_menu=context_menu,
                plot=item.plot,
                media_type="tvshow",
            )
        else:
            url = request.url(
                action="play",
                section=section,
                stream_id=item.item_id,
                extension=item.extension,
                title=item.name,
            )
            add_folder(
                request.handle,
                item.name,
                url,
                icon=icon_url,
                poster=icon_url,
                fanart=item.fanart or fanart,
                is_folder=False,
                is_playable=True,
                context_menu=context_menu,
                plot=item.plot,
                media_type="movie",
            )


def _render_live_channels(
    request: Request,
    app: AppContainer,
    channels: Sequence[tuple[MediaItem, ...]],
    fanart: str,
    exact: bool = False,
) -> None:
    """Um card por canal, já na qualidade escolhida; ``exact`` mostra qual transmissão é."""
    from sxtream.domain.live_channels import display_name
    from sxtream.ui.directory import add_folder

    epg_schedule = app.get_items_epg_schedule([item for group in channels for item in group])
    for variants in channels:
        item = app.choose_live_variant(variants)
        title = display_name(item) if exact else item.name
        icon_url = _item_icon("live", item.icon)
        fav_action = request.url(action="toggle_fav", section="live", stream_id=item.item_id)
        context_menu = [("Adicionar/Remover Favoritos", f"RunPlugin({fav_action})")]
        if len(variants) > 1:
            quality_action = request.url(action="choose_quality", stream_id=item.item_id)
            context_menu.insert(0, ("Escolher qualidade", f"RunPlugin({quality_action})"))
        # O painel às vezes só liga o guia a uma das qualidades.
        candidates = (item, *variants)
        now_prog, next_prog = next(
            (
                epg_schedule[variant.item_id]
                for variant in candidates
                if any(epg_schedule.get(variant.item_id, ()))
            ),
            (None, None),
        )
        plot, label2, epg_props = _format_epg_card(title, item.plot, now_prog, next_prog)
        add_folder(
            request.handle,
            title,
            request.url(
                action="play",
                section="live",
                stream_id=item.item_id,
                extension=item.extension,
                title=item.name,
            ),
            icon=icon_url,
            clearlogo=icon_url,
            landscape=icon_url,
            fanart=item.fanart or fanart,
            is_folder=False,
            is_playable=True,
            context_menu=context_menu,
            plot=plot,
            media_type="video",
            label2=label2,
            properties=epg_props,
        )


def _show_home(request: Request, app: AppContainer, fanart: str) -> None:
    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    notify_addon_in_use()
    view_mode = getattr(app, "preferred_view_mode", 54)
    init_directory(request.handle, "movies")

    for label, action, section, scope, filename in (
        KIDS_HOME_ENTRIES if app.is_kids else HOME_ENTRIES
    ):
        url = request.url(action=action, section=section) if section else request.url(action=action)
        add_folder(
            request.handle,
            label,
            url,
            icon=_icon(scope, filename),
            fanart=fanart,
            is_folder=action == "section",
            media_type="video",
        )
    # Sem cache: o menu muda conforme o perfil.
    finish_directory(request.handle, content="movies", view_mode=view_mode, cache=False)


def _show_section(request: Request, app: AppContainer, section: str, fanart: str) -> None:
    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    notify_addon_in_use()
    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"
    init_directory(request.handle, content_type)

    for label, action, scope, filename in SECTION_FIXED_ENTRIES:
        add_folder(
            request.handle,
            label,
            request.url(action=action, section=section),
            icon=_icon(scope, filename),
            fanart=fanart,
            # Buscar é ação: como pasta, o Kodi descartaria o Container.Update dos resultados.
            is_folder=action != "search",
            media_type="video",
        )

    ensure_categories_loaded(app, section)
    categories = app.live_categories() if section == "live" else app.categories(section)
    folder_icon = _icon("common", "folder.png")
    for cat in categories:
        add_folder(
            request.handle,
            cat.name,
            request.url(
                action="category",
                section=section,
                category_id=cat.category_id,
                category_name=cat.name,
            ),
            icon=folder_icon,
            fanart=fanart,
            is_folder=True,
            media_type="video",
        )

    finish_directory(request.handle, content=content_type, view_mode=view_mode)


def _show_category(
    request: Request,
    app: AppContainer,
    section: str,
    category_id: str,
    fanart: str,
    category_name: str = "",
) -> None:
    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    notify_addon_in_use()
    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"
    init_directory(request.handle, content_type)

    adult = is_restricted(category_name=category_name)
    if adult:
        import xbmcaddon

        addon = xbmcaddon.Addon()
        if not verify_parental_pin(addon, reason=category_name or "Categoria Adulta"):
            _close_directory(request.handle)
            return

    if section == "live":
        category = app.live_category(category_id)
        for member in category.members:
            ensure_streams_loaded(app, section, member.category_id)
        channels = {variants[0].item_id: variants for variants in app.live_channels_in(category)}
        items = [variants[0] for variants in channels.values()]
    else:
        ensure_streams_loaded(app, section, category_id)
        items = app.catalog.get_media_items(section, category_id)

    shown: Sequence[MediaItem] | None = items
    if not adult:  # título adulto em categoria comum
        link = {
            "action": "category",
            "section": section,
            "category_id": category_id,
            "category_name": category_name,
        }
        shown = _lock_adult(request, app, section, items, fanart, link)
        if shown is None:
            return

    if not items:
        add_folder(
            request.handle,
            "Nenhum canal/conteúdo disponível",
            "",
            icon=_item_icon(section, ""),
            fanart=fanart,
            is_folder=False,
            media_type="video",
        )
    elif section == "live":
        _render_live_channels(request, app, [channels[item.item_id] for item in shown], fanart)
    else:
        _render_media_items(request, app, section, shown, fanart)

    finish_directory(
        request.handle,
        content=content_type,
        view_mode=view_mode,
        cache=not (adult or _wants_adult(request)),
    )


def _show_series_seasons(
    request: Request,
    app: AppContainer,
    series_id: str,
    series_title: str,
    fanart: str,
) -> None:
    from sxtream_core.notifications import notify_error, sanitize_error_message

    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    view_mode = getattr(app, "preferred_view_mode", 54)
    init_directory(request.handle, "seasons")

    cat_name = _item_category_name(app, "series", series_id)
    adult = is_restricted(name=series_title, category_name=cat_name)
    if adult:
        import xbmcaddon

        addon = xbmcaddon.Addon()
        if not verify_parental_pin(addon, reason=series_title or cat_name):
            _close_directory(request.handle)
            return

    try:
        data = app.xtream.get_series_info(series_id)
        episodes_by_season = data.get("episodes", {})
        info = data.get("info", {})
        series_cover, _, series_fanart = _series_artwork(info, fanart)
        series_plot = str(info.get("plot", ""))
        seasons_meta = {
            str(s.get("season_number", "")): s
            for s in data.get("seasons", [])
            if isinstance(s, dict)
        }

        sorted_season_keys = sorted(
            episodes_by_season.keys(),
            key=lambda k: int(k) if str(k).isdigit() else 999,
        )

        for season_num in sorted_season_keys:
            episodes = episodes_by_season[season_num]
            if not isinstance(episodes, list) or not episodes:
                continue

            season_info = seasons_meta.get(str(season_num), {})
            season_name = season_info.get("name") or f"Temporada {season_num}"
            raw_cover = str(
                season_info.get("cover") or season_info.get("poster_path") or series_cover or ""
            )
            season_cover = _item_icon("series", raw_cover)
            season_plot = season_info.get("overview") or series_plot
            label = f"{season_name} ({len(episodes)} episódios)"

            url = request.url(
                action="series_episodes",
                section="series",
                series_id=series_id,
                season_num=str(season_num),
                title=series_title,
            )
            add_folder(
                request.handle,
                label,
                url,
                icon=season_cover,
                poster=season_cover,
                thumb=season_cover,
                landscape=series_fanart,
                fanart=series_fanart,
                is_folder=True,
                plot=season_plot,
                media_type="season",
            )
    except Exception as exc:
        notify_error("sXtream", f"Erro ao obter temporadas: {sanitize_error_message(exc)}")

    finish_directory(request.handle, content="seasons", view_mode=view_mode, cache=not adult)


def _show_series_episodes(
    request: Request,
    app: AppContainer,
    series_id: str,
    season_num: str,
    series_title: str,
    fanart: str,
) -> None:
    from sxtream_core.notifications import notify_error, sanitize_error_message

    from sxtream.ui.directory import add_folder, finish_directory, init_directory

    view_mode = getattr(app, "preferred_view_mode", 54)
    init_directory(request.handle, "episodes")

    cat_name = _item_category_name(app, "series", series_id)
    adult = is_restricted(name=series_title, category_name=cat_name)
    if adult:
        import xbmcaddon

        addon = xbmcaddon.Addon()
        if not verify_parental_pin(addon, reason=series_title or cat_name):
            _close_directory(request.handle)
            return

    try:
        data = app.xtream.get_series_info(series_id)
        episodes_by_season = data.get("episodes", {})
        info = data.get("info", {})
        _, series_backdrop, series_fanart = _series_artwork(info, fanart)
        series_plot = str(info.get("plot", ""))
        episodes = episodes_by_season.get(str(season_num), [])

        tmdb_id = info.get("tmdb_id")
        clean_series_name = str(info.get("name") or series_title)
        tmdb_episodes = app.get_season_episodes_metadata(
            clean_series_name,
            season_num,
            tmdb_id=tmdb_id,
        )

        for ep in episodes:
            if not isinstance(ep, dict):
                continue
            ep_id = str(ep.get("id", ""))
            ep_num = str(ep.get("episode_num", "1"))
            try:
                ep_int = int(ep_num)
            except (ValueError, TypeError):
                ep_int = 1

            tmdb_meta = tmdb_episodes.get(ep_int)
            ep_title = str(
                (tmdb_meta.get("name") if tmdb_meta else "")
                or ep.get("title")
                or f"Episódio {ep_num}"
            ).strip()
            ep_ext = str(ep.get("container_extension", "mp4"))
            ep_plot = str(
                (tmdb_meta.get("overview") if tmdb_meta else "")
                or ep.get("info", {}).get("plot")
                or series_plot
            )
            ep_thumb = _episode_thumbnail(
                ep,
                series_backdrop=series_backdrop,
                tmdb_ep_meta=tmdb_meta,
            )
            label = f"T{str(season_num).zfill(2)}E{ep_num.zfill(2)} - {ep_title}"

            url = request.url(
                action="play",
                section="series",
                stream_id=ep_id,
                extension=ep_ext,
                title=ep_title,
                series_id=series_id,
                season_num=season_num,
                episode_num=ep_int,
            )
            add_folder(
                request.handle,
                label,
                url,
                icon=ep_thumb,
                thumb=ep_thumb,
                landscape=ep_thumb,
                poster=ep_thumb,
                fanart=series_fanart,
                is_folder=False,
                is_playable=True,
                plot=ep_plot,
                media_type="episode",
            )
    except Exception as exc:
        notify_error("sXtream", f"Erro ao obter episódios: {sanitize_error_message(exc)}")

    finish_directory(request.handle, content="episodes", view_mode=view_mode, cache=not adult)


def _close_directory(handle: int, succeeded: bool = False) -> None:
    """Encerra o pedido de lista do Kodi sem mostrar nada."""
    if handle >= 0:
        import xbmcplugin

        xbmcplugin.endOfDirectory(
            handle, succeeded=succeeded, updateListing=False, cacheToDisc=False
        )


def _wants_adult(request: Request) -> bool:
    return request.params.get("adult") == "1"


def _lock_adult(
    request: Request,
    app: AppContainer,
    section: str,
    items: Sequence[MediaItem],
    fanart: str,
    link: dict[str, str],
) -> Sequence[MediaItem] | None:
    """Troca os títulos adultos por um item com cadeado, que os mostra depois do PIN.

    Devolve o que a lista deve mostrar, ou ``None`` se o PIN não foi confirmado. No Kids o
    conteúdo adulto nem é citado.
    """
    from sxtream.ui.directory import add_folder

    visible, adult = app.split_adult(section, items)
    if app.is_kids:
        return visible
    if _wants_adult(request):
        import xbmcaddon

        if verify_parental_pin(xbmcaddon.Addon(), reason="Conteúdo adulto"):
            return adult
        _close_directory(request.handle)
        return None
    if adult:
        add_folder(
            request.handle,
            f"Conteúdo adulto ({len(adult)})",
            request.url(**link, adult="1"),
            icon=_icon("common", "cadeado.png"),
            fanart=fanart,
            is_folder=True,
            media_type="video",
        )
    return visible


def _switch_profile(app: AppContainer, addon: object) -> None:
    """Entra no Kids, que exige um PIN criado, ou sai dele com o PIN."""
    import xbmc

    if app.is_kids:
        allowed = verify_parental_pin(addon, reason="Sair do Perfil Kids")
    else:
        allowed = ensure_pin(addon)
    if allowed:
        addon.setSetting("active_profile", MAIN_PROFILE if app.is_kids else KIDS_PROFILE)
        xbmc.executebuiltin("Container.Refresh")


def _is_allowed_in_profile(request: Request, app: AppContainer) -> bool:
    """Confere o link em si: atalho do Kodi ou lista antiga não pode furar o perfil Kids."""
    if not app.is_kids:
        return True
    params = request.params
    section = params.get("section", "live")
    if request.action == "category":
        return app.is_category_allowed(section, params.get("category_id", ""))
    if request.action.startswith("series_") or (request.action == "play" and section == "series"):
        return app.is_item_allowed("series", params.get("series_id", ""))
    if "stream_id" in params:
        return app.is_item_allowed(section, params["stream_id"])
    return True


def _show_search(request: Request, app: AppContainer, section: str, fanart: str) -> None:
    import xbmc

    from sxtream.ui.directory import finish_directory, init_directory

    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"

    query = request.params.get("query", "").strip()
    if not query:
        keyboard = xbmc.Keyboard("", "Buscar...")
        keyboard.doModal()
        if keyboard.isConfirmed():
            query = keyboard.getText().strip()
        if not query:
            if request.handle >= 0:
                import xbmcplugin

                xbmcplugin.endOfDirectory(request.handle, succeeded=False)
            return

    if request.handle < 0:
        search_url = request.url(action="search", section=section, query=query)
        xbmc.executebuiltin(f"Container.Update({search_url})")
        return

    init_directory(request.handle, content_type)
    items = app.search(section, query)
    if not items:
        from sxtream_core.notifications import notify_info

        notify_info("sXtream", f"Nada encontrado para '{query}'")
    link = {"action": "search", "section": section, "query": query}
    shown = _lock_adult(request, app, section, items, fanart, link)
    if shown is None:
        return
    if section == "live":
        _render_live_channels(request, app, app.live_channels(shown), fanart)
    else:
        _render_media_items(request, app, section, shown, fanart)
    finish_directory(
        request.handle, content=content_type, view_mode=view_mode, cache=not _wants_adult(request)
    )


def _show_favorites(request: Request, app: AppContainer, section: str, fanart: str) -> None:
    from sxtream.ui.directory import finish_directory, init_directory

    view_mode = getattr(app, "preferred_view_mode", 54)
    content_type = "tvshows" if section == "series" else "movies"
    init_directory(request.handle, content_type)

    items = app.catalog.get_favorites(section)
    link = {"action": "favorites", "section": section}
    shown = _lock_adult(request, app, section, items, fanart, link)
    if shown is None:
        return
    if section == "live":
        _render_live_channels(request, app, [(item,) for item in shown], fanart, exact=True)
    else:
        _render_media_items(request, app, section, shown, fanart)
    finish_directory(
        request.handle, content=content_type, view_mode=view_mode, cache=not _wants_adult(request)
    )


def _fail_playable(handle: int) -> None:
    if handle >= 0:
        import xbmcgui
        import xbmcplugin

        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem(offscreen=True))


def _play_item(
    request: Request,
    app: AppContainer,
    section: str,
    stream_id: str,
    extension: str,
    title: str = "",
) -> None:
    import xbmcaddon
    from sxtream_core.notifications import notify_error, sanitize_error_message

    cat_name = _item_category_name(app, section, stream_id)
    if is_restricted(name=title, category_name=cat_name):
        addon = xbmcaddon.Addon()
        if not verify_parental_pin(addon, reason=title or cat_name or "Conteúdo Restrito"):
            _fail_playable(request.handle)
            return

    try:
        app.xtream.ensure_reachable()
        url = app.xtream.stream_url(section, stream_id, extension)
    except Exception as exc:
        notify_error("sXtream", f"Não foi possível reproduzir: {sanitize_error_message(exc)}")
        _fail_playable(request.handle)
        return

    if section == "series" and request.params.get("series_id"):
        with suppress(Exception):
            app.catalog.save_episode_ref(
                stream_id,
                request.params["series_id"],
                int(request.params.get("season_num", "1")),
                int(request.params.get("episode_num", "1")),
                title,
                extension,
            )

    from sxtream.ui.player import play_video

    play_video(request.handle, app, section, stream_id, url)


def _choose_quality(request: Request, app: AppContainer, stream_id: str) -> None:
    """Menu do canal: toca uma qualidade específica, ignorando o limite das configurações."""
    import xbmcgui

    from sxtream.domain.live_channels import display_name

    variants = app.live_variants(stream_id)
    if not variants:
        return
    names = [display_name(item) for item in variants]
    labels = [
        f"{name} (opção {names[: index + 1].count(name)})" if names.count(name) > 1 else name
        for index, name in enumerate(names)
    ]
    choice = xbmcgui.Dialog().select("Escolher qualidade", labels)
    if choice >= 0:
        item = variants[choice]
        _play_item(request, app, "live", item.item_id, item.extension, title=item.name)


def run(argv: list[str]) -> None:
    """Entrypoint estrutural com o contrato oficial de navegação do sXtream."""
    import xbmcaddon

    from sxtream.app.settings import load_settings

    request = Request.from_argv(argv)
    addon = xbmcaddon.Addon()
    fanart = addon.getAddonInfo("fanart")

    app = AppContainer(load_settings())
    if app.is_kids:
        request = replace(request, profile=KIDS_PROFILE)
        if not _is_allowed_in_profile(request, app):
            from sxtream_core.notifications import notify_info

            notify_info("sXtream", "Fora do Perfil Kids")
            if request.action == "play":
                _fail_playable(request.handle)
            else:
                _close_directory(request.handle)
            return

    if request.action in {"", "home"}:
        _show_home(request, app, fanart)
        return

    if request.action == "section":
        section = request.params.get("section", "")
        if section in VALID_SECTIONS:
            _show_section(request, app, section, fanart)
            return

    if request.action == "category":
        section = request.params.get("section", "")
        category_id = request.params.get("category_id", "")
        category_name = request.params.get("category_name") or request.params.get("title", "")
        if section in VALID_SECTIONS and category_id:
            _show_category(
                request,
                app,
                section,
                category_id,
                fanart,
                category_name=category_name,
            )
            return

    if request.action in {"series_info", "series_seasons"}:
        series_id = request.params.get("series_id", "")
        title = request.params.get("title", "Série")
        if series_id:
            _show_series_seasons(request, app, series_id, title, fanart)
            return

    if request.action == "series_episodes":
        series_id = request.params.get("series_id", "")
        season_num = request.params.get("season_num", "1")
        title = request.params.get("title", "Série")
        if series_id:
            _show_series_episodes(request, app, series_id, season_num, title, fanart)
            return

    if request.action == "play":
        section = request.params.get("section", "")
        stream_id = request.params.get("stream_id", "")
        extension = request.params.get("extension", "")
        title = request.params.get("title", "")
        if section in VALID_SECTIONS and stream_id:
            _play_item(request, app, section, stream_id, extension, title=title)
            return

    if request.action == "choose_quality":
        stream_id = request.params.get("stream_id", "")
        if stream_id:
            _choose_quality(request, app, stream_id)
            return

    if request.action in {"settings", "open_settings"}:
        _close_directory(request.handle)
        if verify_settings_access(addon):
            addon.openSettings()
        return

    if request.action == "switch_profile":
        _close_directory(request.handle)
        _switch_profile(app, addon)
        return

    if request.action == "change_pin":
        _close_directory(request.handle)
        change_pin(addon)
        return

    if request.action == "sync":
        _close_directory(request.handle, succeeded=True)
        if app.is_kids and not verify_parental_pin(addon, reason="Sincronizar Dados"):
            return
        show_sync_dialog(app)
        return

    if request.action == "search":
        section = request.params.get("section", "")
        if section in VALID_SECTIONS:
            _show_search(request, app, section, fanart)
            return

    if request.action == "favorites":
        section = request.params.get("section", "")
        if section in VALID_SECTIONS:
            _show_favorites(request, app, section, fanart)
            return

    if request.action == "toggle_fav":
        section = request.params.get("section", "")
        stream_id = request.params.get("stream_id", "")
        if section in VALID_SECTIONS and stream_id:
            import xbmc
            from sxtream_core.notifications import notify_success

            added = app.toggle_favorite(section, stream_id)
            notify_data_changed()
            notify_success(
                "sXtream", "Adicionado aos Favoritos" if added else "Removido dos Favoritos"
            )
            xbmc.executebuiltin("Container.Refresh")
            return

    if request.action == "enrich":
        section = request.params.get("section", "")
        stream_id = request.params.get("stream_id", "")
        title = request.params.get("title", "")
        if section in {"vod", "series"} and stream_id and title:
            import xbmc
            from sxtream_core.notifications import notify_error, notify_success

            if app.catalog.enrich_item(app.tmdb, section, stream_id, title):
                notify_success("TMDB", "Metadados atualizados")
                xbmc.executebuiltin("Container.Refresh")
            else:
                notify_error("TMDB", "Nenhum metadado encontrado")
            return

    _show_home(request, app, fanart)
