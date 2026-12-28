"""Serviço do Kodi: sincroniza quando algo muda e encerra junto com o Kodi."""

import importlib
import sys
import tempfile
import threading
import unittest
from unittest import mock

import conftest_paths  # noqa: F401

CONFIG = {
    "xtream_url": "http://painel.exemplo:8080",
    "xtream_username": "bruno",
    "xtream_password": "segredo123",
    "lan_sync_enabled": "true",
    "lan_sync_auto": "true",
}


class ServicoTest(unittest.TestCase):
    def rodar(self, roteiro, tocando=False, **config):
        """Cada item do roteiro é o que o usuário faz em um segundo do Kodi."""
        passos = iter(roteiro)

        class Monitor:
            def waitForAbort(self, _segundos):
                relogio[0] += 1
                acao = next(passos, "sair")
                if acao == "mudar":
                    self.onNotification("plugin.video.sxtream", "Other.dados_alterados", "")
                return acao == "sair"

        relogio = [0.0]
        xbmc = mock.MagicMock(Monitor=Monitor)
        xbmc.Player.return_value.isPlayingVideo.return_value = tocando
        with tempfile.TemporaryDirectory() as pasta, mock.patch.dict(sys.modules, {"xbmc": xbmc}):
            sys.modules.pop("sxtream.service", None)
            servico = importlib.import_module("sxtream.service")
            self.addCleanup(sys.modules.pop, "sxtream.service", None)
            settings = {**CONFIG, "profile_path": pasta, **config}
            with mock.patch.object(
                servico, "load_settings", return_value=settings
            ), mock.patch.object(servico, "LanSyncServer") as servidor, mock.patch.object(
                servico.AppContainer, "sync_lan"
            ) as sincronizar, mock.patch.object(servico.time, "monotonic", lambda: relogio[0]):
                servico.run()
        return servidor, sincronizar

    def test_sincroniza_ao_abrir_e_quando_algo_muda(self):
        servidor, sincronizar = self.rodar(["nada"] * 15)
        self.assertEqual(sincronizar.call_count, 1)
        servidor.return_value.start.assert_called_once()
        servidor.return_value.stop.assert_called_once()
        _, sincronizar = self.rodar(["nada"] * 15 + ["mudar"] + ["nada"] * 5)
        self.assertEqual(sincronizar.call_count, 2)

    def test_nao_sincroniza_durante_video_nem_desligado(self):
        self.assertEqual(self.rodar(["nada"] * 20, tocando=True)[1].call_count, 0)
        self.assertEqual(self.rodar(["nada"] * 20, lan_sync_auto="false")[1].call_count, 0)
        servidor, sincronizar = self.rodar(["nada"] * 20, lan_sync_enabled="false")
        servidor.assert_not_called()
        sincronizar.assert_not_called()

    def test_servidor_real_encerra_a_thread(self):
        from sxtream.app.lan_sync import Account, LanSyncServer

        servidor = LanSyncServer(Account("http://a", "b", "c"), "x", dict, lambda _d: {}, port=0)
        servidor.start()
        servidor.stop()
        self.assertNotIn("sXtream-LanSync", [t.name for t in threading.enumerate()])


if __name__ == "__main__":
    unittest.main()
