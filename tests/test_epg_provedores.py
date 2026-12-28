"""Guia de programação: datas, falha do provedor e validade do cache (sem Kodi)."""

import tempfile
import time
import unittest
from unittest import mock

import conftest_paths  # noqa: F401
from sxtream.app.services import AppContainer
from sxtream_epg import EpgSyncError
from sxtream_epg.models import EpgChannel, EpgProgram, EpgSnapshot
from sxtream_epg.providers import claro
from sxtream_epg.providers.xmltv import parse_xmltv_timestamp
from sxtream_epg.providers.xtream import _timestamp


def guia(provedor, quando):
    return EpgSnapshot(
        provider_id=provedor,
        channels=(EpgChannel(provedor, "c1", "c1", "Canal", "canal", ""),),
        programs=(EpgProgram(provedor, "c1", "Jornal", quando, quando + 3600, ""),),
        fetched_at_utc=quando,
    )


class DatasTest(unittest.TestCase):
    def test_xmltv(self):
        self.assertEqual(parse_xmltv_timestamp("20261228120000 -0400"), 1798473600)
        self.assertEqual(parse_xmltv_timestamp("202612281600"), 1798473600)
        for ruim in ("2026", "2026xx28120000", "20261328120000"):
            with self.assertRaises(ValueError):
                parse_xmltv_timestamp(ruim)

    def test_xtream(self):
        for texto in ("2026-12-28 16:00:00", "2026-12-28T16:00:00"):
            self.assertEqual(_timestamp({"start": texto}, "start_timestamp", "start"), 1798473600)
        self.assertEqual(_timestamp({"start": "ontem"}, "start_timestamp", "start"), 0)


class GuiaTest(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.app = AppContainer(
            {
                "profile_path": pasta.name,
                "epg_profile_path": pasta.name,
                "xtream_url": "http://painel.exemplo",
                "xtream_username": "u",
                "xtream_password": "p",
            }
        )

    def test_claro_fora_do_ar_preserva_o_guia_e_usa_o_provedor(self):
        epg = self.app.epg
        epg.repository.replace_snapshot(guia("claro", int(time.time())))
        with mock.patch.object(
            claro, "_fetch_claro_dynamic", side_effect=OSError
        ), mock.patch.object(claro, "_fetch_claro_chunk", side_effect=OSError):
            with self.assertRaises(EpgSyncError):
                epg.sync_claro()
            self.assertEqual(len(epg.list_channels()), 1)
            with mock.patch.object(epg, "sync_xmltv", return_value={"source": "XMLTV"}):
                self.assertEqual(self.app.sync_epg()["source"], "XMLTV")

    def test_validade_vale_para_qualquer_provedor(self):
        self.assertFalse(self.app.is_epg_cache_valid())
        self.app.epg.repository.replace_snapshot(guia("xmltv", int(time.time())))
        self.assertTrue(self.app.is_epg_cache_valid())
        self.app.epg.repository.replace_snapshot(guia("xmltv", int(time.time()) - 7 * 3600))
        self.assertFalse(self.app.is_epg_cache_valid())


if __name__ == "__main__":
    unittest.main()
