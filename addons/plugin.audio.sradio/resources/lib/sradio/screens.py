"""Telas do sRadio: início, pastas, estações e busca."""

from __future__ import annotations

from typing import Any

from .cards import (
    add_directory_item,
    finish_directory,
    folder_icon_for,
    icon_path,
    render_station_item,
)
from .catalog import RadioCatalog
from .favorites import FavoritesManager
from .routing import Request

HOME_BROWSE_ENTRIES: tuple[tuple[str, str, str, str], ...] = (
    (
        "Rádios Locais",
        "Browse.ashx?c=local",
        "local.png",
        "Emissoras locais sintonizadas na sua região.",
    ),
    (
        "Melhores & Em Alta",
        "Browse.ashx?c=best",
        "alta.png",
        "As estações mais populares e recomendadas pela rede TuneIn.",
    ),
    (
        "Brasil (Cidades & Estados)",
        "Browse.ashx?id=r101223",
        "brasil.png",
        "Todas as estações do Brasil organizadas por estados, capitais e cidades do interior.",
    ),
    (
        "Música por Gênero",
        "Browse.ashx?c=music",
        "musica.png",
        "Rock, Pop, Sertanejo, Pagode, Jazz, Hip Hop, Eletrônica, Clássica e muito mais.",
    ),
    (
        "Notícias & Conversas",
        "Browse.ashx?c=talk",
        "noticias.png",
        "Jornalismo, debates, economia e notícias do Brasil e do mundo.",
    ),
    (
        "Esportes ao Vivo",
        "Browse.ashx?c=sports",
        "esportes.png",
        "Transmissões de futebol, automobilismo e programas esportivos.",
    ),
    (
        "Por Localização (Mundo Inteiro)",
        "Browse.ashx?id=r0",
        "mundo.png",
        "Emissoras da América do Sul, América do Norte, Europa, Ásia, África e Oceania.",
    ),
    (
        "Por Idioma",
        "Browse.ashx?c=lang",
        "idioma.png",
        "Estações de rádio transmitindo em Português, Inglês, Espanhol e outros idiomas.",
    ),
    (
        "Podcasts & Programas",
        "Browse.ashx?c=podcast",
        "podcast.png",
        "Podcasts, entrevistas e episódios gravados dos principais programas de rádio.",
    ),
)


def show_home(
    request: Request,
    catalog: RadioCatalog,
    favorites: FavoritesManager,
    fanart: str,
) -> None:
    total = catalog.total_count

    add_directory_item(
        request.handle,
        "Buscar Rádio (Global)",
        request.url(action="search"),
        icon=icon_path("common", "search.png"),
        fanart=fanart,
        plot=(
            "Pesquise em tempo real em mais de 100.000 rádios de todo o planeta "
            "por nome, cidade ou frequência."
        ),
        # Ação: como pasta, o Kodi descartaria o Container.Update dos resultados.
        is_folder=False,
    )

    fav_count = len(favorites.get_all())
    add_directory_item(
        request.handle,
        f"Favoritos ({fav_count})",
        request.url(action="favorites"),
        icon=icon_path("common", "favoritos.png"),
        fanart=fanart,
        plot="Suas emissoras de rádio favoritas salvas.",
    )

    for label, browse_url, icon_name, plot in HOME_BROWSE_ENTRIES:
        add_directory_item(
            request.handle,
            label,
            request.url(action="browse", url=browse_url),
            icon=icon_path("common", icon_name),
            fanart=fanart,
            plot=plot,
        )

    add_directory_item(
        request.handle,
        f"Catálogo em Cache Offline ({total})",
        request.url(action="all_stations"),
        icon=icon_path("common", "radio.png"),
        fanart=fanart,
        plot=f"Lista completa pré-sincronizada com {total} estações para reprodução instantânea.",
    )

    finish_directory(request.handle, content="videos")


def show_browse_directory(
    request: Request,
    catalog: RadioCatalog,
    favorites: FavoritesManager,
    fanart: str,
) -> None:
    """Navega dinamicamente pelas pastas e estações da API TuneIn."""
    browse_url = request.params.get("url", "Browse.ashx")
    items = catalog.api.browse(browse_url)

    if not items:
        from sxtream_core.notifications import notify_error

        notify_error("sRadio", "Nenhum conteúdo retornado para esta categoria")
        show_home(request, catalog, favorites, fanart)
        return

    for item in items:
        if item.get("is_folder"):
            sub_url = item.get("url", "")
            title = item.get("title", "Pasta")
            logo = item.get("logo") or folder_icon_for(sub_url, title)
            subtext = item.get("subtext", "")
            add_directory_item(
                request.handle,
                title,
                request.url(action="browse", url=sub_url),
                icon=logo,
                thumb=logo,
                fanart=fanart,
                plot=subtext or f"Explorar {title}.",
            )
        else:
            render_station_item(request, item, favorites, fanart)

    finish_directory(request.handle, content="videos")


def show_station_list(
    request: Request,
    stations: list[dict[str, Any]],
    favorites: FavoritesManager,
    fanart: str,
) -> None:
    for station in stations:
        render_station_item(request, station, favorites, fanart)
    finish_directory(request.handle, content="videos")


def handle_search(
    request: Request,
    catalog: RadioCatalog,
    favorites: FavoritesManager,
    fanart: str,
) -> None:
    query = request.params.get("query", "").strip()
    if not query:
        import xbmcgui

        dialog = xbmcgui.Dialog()
        query = dialog.input(
            "Buscar Rádio (Nome, Cidade ou Frequência):",
            type=xbmcgui.INPUT_ALPHANUM,
        ).strip()
    if not query:
        if request.handle >= 0:
            import xbmcplugin

            xbmcplugin.endOfDirectory(request.handle, succeeded=False)
        return

    if request.handle < 0:
        import xbmc

        xbmc.executebuiltin(f"Container.Update({request.url(action='search', query=query)})")
        return

    results = catalog.search(query)
    if not results:
        from sxtream_core.notifications import notify_error

        notify_error("sRadio", f"Nenhuma rádio encontrada para '{query}'")
        show_home(request, catalog, favorites, fanart)
        return

    show_station_list(request, results, favorites, fanart)
