"""API pública do módulo sXtream EPG local do ecossistema sXtream."""

from sxtream_epg.errors import EpgSyncError
from sxtream_epg.media_titles import clean_media_title
from sxtream_epg.models import EpgChannel, EpgProgram, EpgSnapshot
from sxtream_epg.normalizer import (
    clean_channel_title,
    get_canonical_channel_name,
    normalize_channel_name,
    normalize_search_term,
    strip_accents,
)
from sxtream_epg.service import EpgService

__all__ = [
    "EpgChannel",
    "EpgProgram",
    "EpgService",
    "EpgSnapshot",
    "EpgSyncError",
    "clean_channel_title",
    "clean_media_title",
    "get_canonical_channel_name",
    "normalize_channel_name",
    "normalize_search_term",
    "strip_accents",
]
__version__ = "1.4.7"
