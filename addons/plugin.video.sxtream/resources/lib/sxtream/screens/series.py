"""Telas de uma série: temporadas e episódios."""

from __future__ import annotations

from sxtream.access import item_category_name, unlock_directory
from sxtream.app.services import AppContainer
from sxtream.parental import is_restricted
from sxtream.routing import Request
from sxtream.ui.cards import episode_thumbnail, item_icon, series_artwork


def show_series_seasons(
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

    cat_name = item_category_name(app, "series", series_id)
    adult = is_restricted(name=series_title, category_name=cat_name)
    if adult and not unlock_directory(request.handle, series_title or cat_name):
        return

    try:
        data = app.xtream.get_series_info(series_id)
        episodes_by_season = data.get("episodes", {})
        info = data.get("info", {})
        series_cover, _, series_fanart = series_artwork(info, fanart)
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
            season_cover = item_icon("series", raw_cover)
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


def show_series_episodes(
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

    cat_name = item_category_name(app, "series", series_id)
    adult = is_restricted(name=series_title, category_name=cat_name)
    if adult and not unlock_directory(request.handle, series_title or cat_name):
        return

    try:
        data = app.xtream.get_series_info(series_id)
        episodes_by_season = data.get("episodes", {})
        info = data.get("info", {})
        _, series_backdrop, series_fanart = series_artwork(info, fanart)
        series_plot = str(info.get("plot", ""))
        episodes = episodes_by_season.get(str(season_num), [])

        for ep in episodes:
            if not isinstance(ep, dict):
                continue
            ep_id = str(ep.get("id", ""))
            ep_num = str(ep.get("episode_num", "1"))
            try:
                ep_int = int(ep_num)
            except (ValueError, TypeError):
                ep_int = 1

            ep_title = str(ep.get("title") or f"Episódio {ep_num}").strip()
            ep_ext = str(ep.get("container_extension", "mp4"))
            ep_plot = str(ep.get("info", {}).get("plot") or series_plot)
            ep_thumb = episode_thumbnail(ep, series_backdrop=series_backdrop)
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
