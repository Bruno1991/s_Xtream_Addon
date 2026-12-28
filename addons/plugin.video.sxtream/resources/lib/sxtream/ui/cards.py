"""Cards das listas: imagens, programação do canal e itens de filmes, séries e canais."""

from __future__ import annotations

from collections.abc import Sequence

from sxtream.app.services import AppContainer
from sxtream.domain.catalog import first_backdrop
from sxtream.domain.models import MediaItem
from sxtream.routing import Request


def icon_path(scope: str, filename: str) -> str:
    from sxtream_core.artwork import artwork_path

    return artwork_path(scope, filename)


def item_icon(section: str, icon_str: str) -> str:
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
    return icon_path("sxtream" if section in section_map else "common", filename)


def _is_remote_or_absolute(path: str) -> bool:
    return path.startswith(("http", "/"))


def series_artwork(info: dict[str, object], fanart: str) -> tuple[str, str, str]:
    """Capa, backdrop 16:9 e fanart de fundo de uma série a partir do get_series_info do Xtream."""
    cover = str(info.get("cover") or "")
    backdrop = first_backdrop(info.get("backdrop_path"))
    cover_url = cover if _is_remote_or_absolute(cover) else ""
    return cover, backdrop, backdrop or fanart or cover_url


def episode_thumbnail(
    episode: dict[str, object],
    series_backdrop: str = "",
) -> str:
    """Imagem do episódio enviada pelo painel ou, sem ela, o fundo da série."""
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
        return item_icon("series", raw_thumb)

    if series_backdrop and _is_remote_or_absolute(series_backdrop):
        return series_backdrop

    return item_icon("series", "")


def _local_hhmm(timestamp_utc: int) -> str:
    """Converte Unix timestamp UTC para HH:MM no fuso local do dispositivo."""
    from datetime import datetime, timezone

    dt_utc = datetime.fromtimestamp(timestamp_utc, tz=timezone.utc)
    return dt_utc.astimezone().strftime("%H:%M")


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


def render_media_items(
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
        icon_url = item_icon(section, item.icon)
        fav_action = request.url(action="toggle_fav", section=section, stream_id=item.item_id)
        context_menu = [("Adicionar/Remover Favoritos", f"RunPlugin({fav_action})")]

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


def render_live_channels(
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
        icon_url = item_icon("live", item.icon)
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
