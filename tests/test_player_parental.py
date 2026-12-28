"""Progresso de reprodução e PIN, com o Kodi simulado."""

import sys
import unittest
from unittest import mock

import conftest_paths  # noqa: F401
from sxtream import parental

URL = "http://painel.exemplo/movie/u/p/1.mp4"


class Player:
    """Cada item do roteiro é (arquivo tocando ou None, posição), um por leitura."""

    def __init__(self, *roteiro):
        self.roteiro = list(roteiro)

    def passar(self):
        self.roteiro.pop(0)

    def isPlayingVideo(self):
        return bool(self.roteiro) and self.roteiro[0][0] is not None

    def getPlayingFile(self):
        if not self.isPlayingVideo():
            raise RuntimeError
        return self.roteiro[0][0]

    def getTime(self):
        return self.roteiro[0][1]

    def getTotalTime(self):
        return 1000.0


class ProgressoTest(unittest.TestCase):
    def gravados(self, *roteiro):
        kodi = {nome: mock.MagicMock() for nome in ("xbmc", "xbmcgui", "xbmcplugin")}
        player = Player(*roteiro)
        monitor = mock.Mock()
        monitor.abortRequested.return_value = False
        monitor.waitForAbort.side_effect = lambda _s: player.passar()
        app = mock.Mock()
        with mock.patch.dict(sys.modules, kodi):
            sys.modules.pop("sxtream.ui.player", None)
            self.addCleanup(sys.modules.pop, "sxtream.ui.player", None)
            from sxtream.ui.player import track_playback_progress

            track_playback_progress(app, "vod", "1", URL, player, monitor)
        return [c.args[2:] for c in app.catalog.update_playback_progress.call_args_list]

    def test_espera_o_video_anterior_terminar(self):
        self.assertEqual(
            self.gravados(("outro", 9.0), (None, 0), (URL, 10.0), (URL, 11.0), (None, 0)),
            [(11.0, 1000.0)],
        )

    def test_grava_durante_a_reproducao(self):
        segundos = [(URL, float(s)) for s in range(1, 131)]
        self.assertEqual(
            self.gravados(*segundos, (None, 0)), [(60.0, 1000.0), (120.0, 1000.0), (130.0, 1000.0)]
        )

    def test_trocar_de_video_nao_mistura_o_progresso(self):
        self.assertEqual(self.gravados((URL, 5.0), ("outro", 800.0)), [(5.0, 1000.0)])


class PinTest(unittest.TestCase):
    def conferir(self, salvo, digitado):
        gui = mock.MagicMock()
        numerico = gui.Dialog.return_value.numeric
        numerico.return_value = digitado
        addon = mock.Mock()
        addon.getSetting.return_value = salvo
        with mock.patch.dict(sys.modules, {"xbmcgui": gui}), mock.patch(
            "sxtream_core.notifications.notify_error"
        ):
            ok = parental.verify_parental_pin(addon)
        self.assertIs(numerico.call_args.args[3], True)  # digita sem mostrar os números
        return ok

    def test_pin(self):
        self.assertTrue(self.conferir("1234", "1234"))
        self.assertFalse(self.conferir("1234", "4321"))
        self.assertTrue(self.conferir("12345678", "12345678"))  # escrito nas configurações
        self.assertFalse(self.conferir("12345678", "123456"))
        self.assertTrue(self.conferir("123456", "12345678"))  # criado antes, já cortado em 6


if __name__ == "__main__":
    unittest.main()
