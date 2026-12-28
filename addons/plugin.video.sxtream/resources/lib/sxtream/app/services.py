"""Application services coordinate providers, persistence and UI ports.

Keep Kodi imports out of this package so services remain unit-testable.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from contextlib import suppress
from typing import TYPE_CHECKING

from sxtream.domain.models import KIDS_PROFILE, MAIN_PROFILE, Category
from sxtream.parental import is_kids_category, is_restricted
from sxtream.persistence.database import Database, open_account_database
from sxtream.persistence.repository import CatalogRepository
from sxtream.providers.xtream.client import XtreamClient

if TYPE_CHECKING:
    from sxtream_epg import EpgService
    from sxtream_epg.models import EpgProgram

    from sxtream.app.lan_sync import Account
    from sxtream.domain.live_channels import LiveCategory
    from sxtream.domain.models import MediaItem
    from sxtream.providers.tmdb.client import TmdbClient

_ACTIVE_SERVER_KEY = "active_server"
_ACTIVE_SERVER_TTL_S = 1800


class AppContainer:
    """Dependency injection container for the application."""

    def __init__(self, settings: dict[str, str]) -> None:
        self.settings = settings
        self._xtream_client: XtreamClient | None = None
        self._database: Database | None = None
        self._catalog_repo: CatalogRepository | None = None
        self._tmdb_client: TmdbClient | None = None
        self._epg_service: EpgService | None = None

    @property
    def xtream(self) -> XtreamClient:
        if self._xtream_client is None:
            backups = self.settings.get("xtream_backup_servers", "")
            self._xtream_client = XtreamClient(
                host=self.settings.get("xtream_url", ""),
                username=self.settings.get("xtream_username", ""),
                password=self.settings.get("xtream_password", ""),
                backup_servers=backups,
                active_server=self._saved_active_server() if backups else "",
                on_server_change=self._save_active_server,
            )
        return self._xtream_client

    def _saved_active_server(self) -> str:
        """Endereço reserva em uso; depois de um tempo o principal volta a ser tentado."""
        saved_at, _, server = self.catalog.get_preference(_ACTIVE_SERVER_KEY).partition("|")
        fresh = saved_at.isdigit() and 0 <= time.time() - int(saved_at) < _ACTIVE_SERVER_TTL_S
        return server if fresh else ""

    def _save_active_server(self, server: str) -> None:
        self.catalog.set_preference(_ACTIVE_SERVER_KEY, f"{int(time.time())}|{server}")

    @property
    def database(self) -> Database:
        if self._database is None:
            self._database = open_account_database(
                self.settings.get("profile_path", ""),
                self.settings.get("xtream_username", "").strip(),
                self.settings.get("xtream_password", "").strip(),
                XtreamClient.normalize_host(self.settings.get("xtream_url", "")),
            )
        return self._database

    @property
    def catalog(self) -> CatalogRepository:
        if self._catalog_repo is None:
            self._catalog_repo = CatalogRepository(self.database, self.profile)
        return self._catalog_repo

    @property
    def profile(self) -> str:
        return KIDS_PROFILE if self.is_kids else MAIN_PROFILE

    @property
    def is_kids(self) -> bool:
        return self.settings.get("active_profile") == KIDS_PROFILE

    def categories(self, section: str) -> list[Category]:
        """Categorias que o perfil ativo pode ver; no Kids, só as infantis."""
        categories = self.catalog.get_categories(section)
        if self.is_kids:
            return [category for category in categories if is_kids_category(category.name)]
        return categories

    def _category_ids(self, section: str) -> set[str]:
        return {category.category_id for category in self.categories(section)}

    def kids_can_open_category(self, section: str, category_id: str) -> bool:
        return category_id in self._category_ids(section)

    def kids_can_open_item(self, section: str, item_id: str) -> bool:
        item = self.catalog.get_media_item(section, item_id)
        return item is not None and bool(self.split_adult(section, [item])[0])

    def search(self, section: str, query: str) -> list[MediaItem]:
        allowed = self._category_ids(section) if self.is_kids else None
        limit = 300 if section == "live" else 100  # ao vivo junta as qualidades depois
        return self.catalog.search_media(section, query, limit, category_ids=allowed)

    def split_adult(
        self, section: str, items: Sequence[MediaItem]
    ) -> tuple[list[MediaItem], list[MediaItem]]:
        """Separa o que o perfil vê direto do conteúdo adulto, que só aparece com o PIN.

        No Kids sobra só o infantil, e o conteúdo adulto nem é citado.
        """
        if self.is_kids:
            allowed = self._category_ids(section)
            return [
                item
                for item in items
                if item.category_id in allowed and not is_restricted(name=item.name)
            ], []
        adult_categories = {
            category.category_id
            for category in self.catalog.get_categories(section)
            if is_restricted(category_name=category.name)
        }
        open_items: list[MediaItem] = []
        adult_items: list[MediaItem] = []
        for item in items:
            adult = item.category_id in adult_categories or is_restricted(name=item.name)
            (adult_items if adult else open_items).append(item)
        return open_items, adult_items

    @property
    def preferred_view_mode(self) -> int:
        """Retorna o modo de visualização configurado (padrão: 54 - InfoWall)."""
        mode_str = self.settings.get("preferred_view_mode")
        if not mode_str:
            try:
                mode_str = self.catalog.get_preference("view_mode", "54")
            except Exception:
                mode_str = "54"
        try:
            return int(mode_str)
        except Exception:
            return 54

    @property
    def tmdb(self) -> TmdbClient:
        from sxtream.providers.tmdb.client import TmdbClient

        if self._tmdb_client is None:
            lang = self.settings.get("tmdb_language", "pt-BR")
            self._tmdb_client = TmdbClient(language=lang)
        return self._tmdb_client

    @property
    def epg(self) -> EpgService:
        from sxtream_epg import EpgService

        if self._epg_service is None:
            profile_path = self.settings.get("epg_profile_path", "")
            self._epg_service = (
                EpgService.for_profile(profile_path) if profile_path else EpgService.for_kodi()
            )
        return self._epg_service

    def is_epg_cache_valid(self, ttl_hours: int | None = None) -> bool:
        """Verifica se o cache do EPG ainda está dentro do período de validade configurado."""
        if ttl_hours is None:
            try:
                ttl_hours = int(self.settings.get("epg_ttl_hours", "6") or 6)
            except (ValueError, TypeError):
                ttl_hours = 6
        status = self.epg.status()
        if not status or not status.get("synced_at_utc"):
            return False
        age_seconds = int(time.time()) - int(status["synced_at_utc"])
        return age_seconds < (ttl_hours * 3600)

    def expired_catalog_sections(self) -> list[str]:
        """Seções que nunca foram sincronizadas por inteiro ou cuja validade passou."""
        from sxtream.app.sync import SECTION_TITLES

        if not self.xtream.is_configured:
            return []
        try:
            ttl_hours = int(self.settings.get("cache_ttl_hours", "12") or 12)
        except (ValueError, TypeError):
            ttl_hours = 12
        return [
            section
            for section in SECTION_TITLES
            if not self.catalog.is_cache_valid(section, ttl_hours)
        ]

    def is_epg_expired(self) -> bool:
        enabled = self.settings.get("epg_enabled", "true").lower() != "false"
        return enabled and not self.is_epg_cache_valid()

    @property
    def lan_account(self) -> Account | None:
        """Conta usada na sincronização local; ``None`` se desligada ou sem login."""
        from sxtream.app.lan_sync import Account

        if self.settings.get("lan_sync_enabled") == "false" or not self.xtream.is_configured:
            return None
        return Account(self.xtream.username, self.xtream.password)

    @property
    def device_id(self) -> str:
        from sxtream.app.lan_sync import get_device_id

        return get_device_id(self.settings.get("profile_path", ""))

    @property
    def _synced_catalog(self) -> CatalogRepository:
        """Só o perfil principal é sincronizado; o Kids fica no aparelho."""
        return CatalogRepository(self.database, MAIN_PROFILE)

    def sync_snapshot(self) -> dict[str, object]:
        from sxtream.app.sync_state import build_snapshot

        return build_snapshot(self._synced_catalog, self.device_id)

    def apply_sync_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
        from sxtream.app.sync_state import apply_snapshot

        return apply_snapshot(self._synced_catalog, snapshot)

    def sync_lan(self) -> dict[str, int]:
        """Troca favoritos e progresso com os aparelhos da mesma conta na rede local."""
        from sxtream.app.lan_sync import sync_now

        account = self.lan_account
        if account is None:
            raise ValueError("Ative a sincronização LAN e configure a conta Xtream")
        return sync_now(account, self.device_id, self.sync_snapshot, self.apply_sync_snapshot)

    def get_items_epg_schedule(
        self,
        items: Sequence[MediaItem],
    ) -> dict[str, tuple[EpgProgram | None, EpgProgram | None]]:
        """Resolve Agora/Próximo em lote para uma lista de itens/canais sem N+1."""
        if self.settings.get("epg_enabled", "true").lower() == "false" or not items:
            return {}
        item_to_key: dict[str, str] = {}
        resolved_map = (
            self.epg.resolve_channels_many([(item.epg_id, item.name) for item in items])
            if hasattr(self.epg, "resolve_channels_many")
            else None
        )
        if isinstance(resolved_map, dict):
            for item in items:
                ch = resolved_map.get((item.epg_id, item.name))
                if ch and ch.channel_key:
                    item_to_key[item.item_id] = ch.channel_key
        else:
            for item in items:
                ch = self.epg.resolve_channel(item.epg_id, item.name)
                if ch and ch.channel_key:
                    item_to_key[item.item_id] = ch.channel_key
        unique_keys = tuple(dict.fromkeys(item_to_key.values()))
        if not unique_keys:
            return {}
        key_schedule = self.epg.get_now_next_many(unique_keys)
        return {
            item_id: key_schedule.get(key, (None, None)) for item_id, key in item_to_key.items()
        }

    def sync_epg(self, refresh_live_catalog: bool = False) -> dict[str, object]:
        """Sincroniza o guia oficial da Claro TV+ com fallback para XMLTV e Xtream API."""
        live_streams: object | None = None
        if refresh_live_catalog:
            from sxtream.app.sync import sync_section_catalog

            live_streams = self.xtream.request("get_live_streams")
            sync_section_catalog(self, "live", raw_streams=live_streams)

        if hasattr(self.epg, "sync_claro"):
            with suppress(Exception):
                return self.epg.sync_claro()

        if hasattr(self.epg, "sync_xmltv") and hasattr(self.xtream, "xmltv_url"):
            with suppress(Exception):
                self.xtream.ensure_reachable()
                xmltv_url = self.xtream.xmltv_url()
                if live_streams is None:
                    return self.epg.sync_xmltv(xmltv_url)
                return self.epg.sync_xmltv(xmltv_url, live_streams=live_streams)

        if hasattr(self.epg, "sync_xtream") and hasattr(self.xtream, "request"):
            if live_streams is None:
                live_streams = self.xtream.request("get_live_streams")
            return self.epg.sync_xtream(self.xtream.request, live_streams)

        return {"channel_count": 0, "program_count": 0, "source": "Indisponível"}

    def live_categories(self) -> list[LiveCategory]:
        from sxtream.domain.live_channels import merge_live_categories

        return merge_live_categories(
            self.categories("live"),
            is_adult=lambda name: is_restricted(category_name=name),
        )

    def live_category(
        self, category_id: str, categories: Sequence[LiveCategory] | None = None
    ) -> LiveCategory:
        """Categoria exibida que contém ``category_id``, mesmo que ele tenha sido unido a outro."""
        from sxtream.domain.live_channels import LiveCategory

        for category in self.live_categories() if categories is None else categories:
            if any(member.category_id == category_id for member in category.members):
                return category
        return LiveCategory("", (Category(category_id, ""),))

    def live_channels_in(self, category: LiveCategory) -> list[tuple[MediaItem, ...]]:
        """Canais salvos da categoria exibida, cada um com todas as suas qualidades."""
        from sxtream.domain.live_channels import group_variants, inherit_quality

        items = [
            item
            for member in category.members
            for item in inherit_quality(
                self.catalog.get_media_items("live", member.category_id), member.name
            )
        ]
        return group_variants(sorted(items, key=lambda item: item.name.casefold()))

    def live_channels(self, items: Sequence[MediaItem]) -> list[tuple[MediaItem, ...]]:
        """Canais a que os itens pertencem, com todas as qualidades e na ordem recebida."""
        by_item: dict[str, tuple[MediaItem, ...]] = {}
        loaded: set[str] = set()
        categories = self.live_categories()
        for item in items:
            if item.category_id not in loaded:
                category = self.live_category(item.category_id, categories)
                loaded.update(member.category_id for member in category.members)
                for variants in self.live_channels_in(category):
                    by_item.update((variant.item_id, variants) for variant in variants)
        channels = {
            variants[0].item_id: variants
            for variants in (by_item.get(item.item_id, (item,)) for item in items)
        }
        return list(channels.values())

    def live_variants(self, item_id: str) -> tuple[MediaItem, ...]:
        """Todas as qualidades do canal a que ``item_id`` pertence."""
        item = self.catalog.get_media_item("live", item_id)
        return self.live_channels([item])[0] if item else ()

    def choose_live_variant(self, variants: Sequence[MediaItem]) -> MediaItem:
        """Qualidade a tocar conforme os limites das configurações."""
        from sxtream.domain.live_channels import choose_live_variant

        try:
            bandwidth_limit = float(self.settings.get("live_bandwidth_limit_mbps", "0") or 0)
        except (TypeError, ValueError):
            bandwidth_limit = 0.0
        return choose_live_variant(
            variants, self.settings.get("live_max_quality", "auto"), bandwidth_limit
        )

    def toggle_favorite(self, section: str, item_id: str) -> bool:
        """Favorita ou desfavorita; no ao vivo vale para o canal, em qualquer qualidade."""
        if section == "live":
            saved = set(self.catalog.get_favorite_ids("live"))
            variants = self.live_variants(item_id) if saved else ()
            favorites = [v.item_id for v in variants if v.item_id in saved]
            if favorites:
                for favorite_id in favorites:
                    self.catalog.toggle_favorite("live", favorite_id)
                return False
        return self.catalog.toggle_favorite(section, item_id)

    def get_season_episodes_metadata(
        self,
        series_name: str,
        season_num: int | str,
        tmdb_id: str | int | None = None,
    ) -> dict[int, dict[str, object]]:
        """Busca metadados enriquecidos e frames 16:9 dos episódios com cache SQLite."""
        try:
            season_int = int(season_num)
        except (ValueError, TypeError):
            season_int = 1

        cached = self.catalog.get_tmdb_season_cache(series_name, season_int)
        if cached:
            return cached

        episodes_meta: dict[int, dict[str, object]] = {}
        try:
            target_id = tmdb_id
            if not target_id:
                show = self.tmdb.search_tv(series_name)
                if show:
                    target_id = show.get("id")

            if target_id:
                episodes_meta = self.tmdb.get_season_episodes(target_id, season_int)
                if episodes_meta:
                    self.catalog.set_tmdb_season_cache(series_name, season_int, episodes_meta)
        except Exception:
            episodes_meta = {}

        return episodes_meta
