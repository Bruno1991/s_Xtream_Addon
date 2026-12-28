"""Sincronização do catálogo: resposta ruim do painel nunca apaga o que está salvo."""

import tempfile
import threading
import unittest
from unittest import mock

import conftest_paths  # noqa: F401
from sxtream.app import sync
from sxtream.app.services import AppContainer


class Painel:
    is_configured = True

    def __init__(self, respostas):
        self.respostas = respostas
        self.pedidos = []

    def request(self, action, **_params):
        self.pedidos.append(action)
        resposta = self.respostas.get(action, [])
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


def cheio():
    return {
        "get_live_categories": [{"category_id": "1", "category_name": "Abertos"}],
        "get_live_streams": [
            {"stream_id": i, "name": f"Canal {i}", "category_id": "1"} for i in range(1, 4)
        ],
        "get_vod_categories": [{"category_id": "9", "category_name": "Ação"}],
        "get_vod_streams": [{"stream_id": 7, "name": "Filme", "category_id": "9"}],
    }


class CatalogoTest(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.app = AppContainer({"profile_path": pasta.name})
        self.app._xtream_client = self.painel = Painel(cheio())

    def canais(self):
        return len(self.app.catalog.get_media_items("live", "1"))

    def test_resposta_ruim_preserva_o_catalogo(self):
        sync.sync_section_catalog(self.app, "live")
        ruins = {"auth": 0}, [], {"user_info": {"auth": 0}}, None, RuntimeError("fora")
        for ruim in ruins:
            for acao in ("get_live_streams", "get_live_categories"):
                self.painel.respostas = {**cheio(), acao: ruim}
                with self.subTest(acao=acao, ruim=ruim), self.assertRaises(
                    (ValueError, RuntimeError)
                ):
                    sync.sync_section_catalog(self.app, "live")
                self.assertEqual(self.canais(), 3)
                self.assertEqual(len(self.app.catalog.get_categories("live")), 1)
                self.assertTrue(self.app.catalog.is_cache_valid("live"))

    def test_item_que_saiu_do_painel_sai_do_catalogo(self):
        sync.sync_section_catalog(self.app, "live")
        self.painel.respostas["get_live_streams"].pop()
        with mock.patch.object(sync.time, "time", return_value=4_000_000_000):
            sync.sync_section_catalog(self.app, "live")
        self.assertEqual(self.canais(), 2)

    def test_plano_sem_series_nao_e_erro(self):
        sync.sync_section_catalog(self.app, "series")
        self.assertTrue(self.app.catalog.is_cache_valid("series"))

    def test_sincronizacao_mais_antiga_nao_apaga_a_mais_nova(self):
        novos = sync._parse_streams("live", 200, cheio()["get_live_streams"])
        antigos = sync._parse_streams("live", 100, cheio()["get_live_streams"])
        self.app.catalog.upsert_media_items(novos)
        self.app.catalog.upsert_media_items(antigos)
        self.app.catalog.clean_obsolete_items("live", 200)
        self.assertEqual(self.canais(), 3)

    def test_validade_so_conta_sincronizacao_completa(self):
        sync.ensure_categories_loaded(self.app, "live")
        self.assertEqual(len(self.app.catalog.get_categories("live")), 1)
        self.assertFalse(self.app.catalog.is_cache_valid("live"))

    def test_categorias_salvas_abrem_sem_esperar_o_painel(self):
        sync.ensure_categories_loaded(self.app, "live")
        self.painel.pedidos.clear()
        sync.ensure_categories_loaded(self.app, "live")
        self.assertEqual(self.painel.pedidos, [])

    def test_atualizacao_em_partes_e_so_do_que_venceu(self):
        sync.sync_section_catalog(self.app, "live")
        self.assertEqual(self.app.expired_catalog_sections(), ["vod", "series"])
        with mock.patch.object(threading, "Thread", side_effect=AssertionError):
            self.app.expired_catalog_sections()

    def tudo(self, cancelar=False):
        import sys

        gui = mock.MagicMock()
        gui.DialogProgress.return_value.iscanceled.return_value = cancelar
        with mock.patch.dict(sys.modules, {"xbmcgui": gui}), mock.patch.object(
            sync.time, "sleep"
        ), mock.patch("sxtream_core.notifications.notify_error") as erro:
            return sync.sync_full_catalog(self.app), erro

    def test_sincronizar_tudo_com_plano_sem_series(self):
        ok, erro = self.tudo()
        self.assertTrue(ok)
        erro.assert_not_called()
        self.assertEqual(self.app.expired_catalog_sections(), [])

    def test_sincronizar_tudo_segue_quando_uma_secao_falha(self):
        self.painel.respostas["get_live_streams"] = RuntimeError("fora")
        ok, erro = self.tudo()
        self.assertFalse(ok)
        self.assertIn("TV ao Vivo", erro.call_args.args[1])
        self.assertTrue(self.app.catalog.is_cache_valid("vod"))

    def test_cancelar(self):
        self.assertFalse(self.tudo(cancelar=True)[0])


if __name__ == "__main__":
    unittest.main()
