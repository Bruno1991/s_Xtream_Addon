"""Busca: o teclado não pode disputar com a pasta que o Kodi ainda está abrindo.

CGUIMediaWindow descarta Container.Update recebido enquanto a janela carrega
("OnMessage - updating in progress"). Por isso "Buscar" é uma ação (item que
não é pasta, handle -1) e só ela pede Container.Update; aberta como pasta, a
busca entrega os resultados na própria chamada.
"""

import unittest
from unittest import mock
from urllib.parse import parse_qsl

import conftest_paths  # noqa: F401
from sradio import screens as sradio
from sradio.routing import Request as RadioRequest
from sxtream.routing import Request
from sxtream.screens import catalog as sxtream

VIDEO = "plugin://plugin.video.sxtream/"
RADIO = "plugin://plugin.audio.sradio/"


class BuscaTest(unittest.TestCase):
    def setUp(self):
        self.xbmc = mock.MagicMock()
        self.gui = mock.MagicMock()
        self.plugin = mock.MagicMock()
        modulos = {"xbmc": self.xbmc, "xbmcgui": self.gui, "xbmcplugin": self.plugin}
        for alvo in (
            mock.patch.dict("sys.modules", modulos),
            mock.patch("sxtream_core.views.force_infowall"),
            mock.patch.object(sxtream, "icon_path", return_value="i.png"),
            mock.patch.object(sradio, "icon_path", return_value="i.png"),
        ):
            alvo.start()
            self.addCleanup(alvo.stop)

    def digitar(self, texto):
        self.xbmc.Keyboard.return_value.isConfirmed.return_value = bool(texto)
        self.xbmc.Keyboard.return_value.getText.return_value = texto
        self.gui.Dialog.return_value.input.return_value = texto

    def buscar_video(self, handle, **params):
        app = mock.MagicMock(preferred_view_mode=54)
        app.search.return_value = []
        app.split_adult.return_value = ([], [])
        sxtream.show_search(Request(VIDEO, handle, params), app, "vod", "")
        return app.search

    def buscar_radio(self, handle, **params):
        catalogo = mock.MagicMock()
        with mock.patch.object(sradio, "show_station_list") as lista:
            sradio.handle_search(
                RadioRequest(RADIO, handle, params), catalogo, mock.MagicMock(), ""
            )
        return catalogo.search, lista

    def url_aberta(self):
        comando = self.xbmc.executebuiltin.call_args.args[0]
        self.assertTrue(comando.startswith("Container.Update("))
        return dict(parse_qsl(comando[len("Container.Update(") : -1].split("?", 1)[1]))

    def test_acao_abre_resultados_em_nova_pasta(self):
        self.digitar("ação, (2)")
        self.buscar_video(-1).assert_not_called()
        self.assertEqual(
            self.url_aberta(), {"action": "search", "section": "vod", "query": "ação, (2)"}
        )
        self.plugin.endOfDirectory.assert_not_called()

        busca, _ = self.buscar_radio(-1)
        busca.assert_not_called()
        self.assertEqual(self.url_aberta(), {"action": "search", "query": "ação, (2)"})

    def test_aberta_como_pasta_lista_na_mesma_chamada(self):
        self.digitar("matrix")
        self.buscar_video(7).assert_called_once_with("vod", "matrix")
        self.assertTrue(self.plugin.endOfDirectory.call_args.kwargs["succeeded"])
        busca, lista = self.buscar_radio(7)
        busca.assert_called_once_with("matrix")
        lista.assert_called_once()
        self.xbmc.executebuiltin.assert_not_called()

    def test_cancelar_nao_abre_nada(self):
        self.digitar("")
        self.buscar_video(-1).assert_not_called()
        self.buscar_radio(-1)[0].assert_not_called()
        self.xbmc.executebuiltin.assert_not_called()
        self.plugin.endOfDirectory.assert_not_called()

    def test_item_buscar_nao_e_pasta(self):
        app = mock.MagicMock(preferred_view_mode=54)
        app.categories.return_value = []
        with mock.patch.object(sxtream, "ensure_categories_loaded"):
            sxtream.show_section(Request(VIDEO, 7, {}), app, "vod", "")
        favoritos = mock.MagicMock()
        favoritos.get_all.return_value = []
        sradio.show_home(RadioRequest(RADIO, 7, {}), mock.MagicMock(total_count=0), favoritos, "")
        pastas = {}
        for chamada in self.plugin.addDirectoryItem.call_args_list:
            valores = {**dict(enumerate(chamada.args)), **chamada.kwargs}
            pastas[valores.get("url", valores.get(1))] = valores["isFolder"]
        self.assertFalse(pastas[f"{VIDEO}?action=search&section=vod"])
        self.assertFalse(pastas[f"{RADIO}?action=search"])
        self.assertTrue(pastas[f"{VIDEO}?action=favorites&section=vod"])


if __name__ == "__main__":
    unittest.main()
