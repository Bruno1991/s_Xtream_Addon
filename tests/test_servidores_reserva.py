"""Servidores reserva: troca automática com servidores HTTP locais de verdade."""

import http.server
import socket
import tempfile
import threading
import unittest

import conftest_paths  # noqa: F401
from sxtream.app import services
from sxtream.app.services import AppContainer
from sxtream.providers.xtream.client import XtreamClient


class ServidoresReservaTest(unittest.TestCase):
    def painel(self, status=200, corpo=b'[{"ok": 1}]', cortar=False):
        pedidos = []

        class Painel(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                pedidos.append(self.path)
                self.send_response(status)
                self.send_header("Content-Length", str(len(corpo) + (50 if cortar else 0)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *_args):
                pass

        servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Painel)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        return f"http://127.0.0.1:{servidor.server_port}", pedidos

    def fora_do_ar(self):
        with socket.socket() as livre:
            livre.bind(("127.0.0.1", 0))
            return f"http://127.0.0.1:{livre.getsockname()[1]}"

    def test_lista_de_servidores(self):
        cliente = XtreamClient(
            "a.com/", "u", "s", backup_servers="b.com, a.com; https://c.com\nb.com"
        )
        self.assertEqual(cliente.servers, ("http://a.com", "http://b.com", "https://c.com"))
        self.assertEqual(
            XtreamClient("a.com", "u", "s", active_server="http://x.com").host, "http://a.com"
        )
        # Reserva mal digitado é ignorado, sem derrubar o add-on.
        torto = XtreamClient("a.com", "u", "s", backup_servers="http://[abc, b.com")
        self.assertEqual(torto.servers, ("http://a.com", "http://b.com"))
        self.assertFalse(XtreamClient("", "u", "s", backup_servers="b.com").is_configured)

    def test_troca_quando_o_principal_falha(self):
        ruins = [self.fora_do_ar(), self.painel(503)[0]]
        ruins += [self.painel(corpo=c)[0] for c in (b"<html>", b"")]
        ruins += [self.painel(corpo=b'[{"ok"', cortar=True)[0]]
        for ruim in ruins:
            bom, _ = self.painel()
            trocas = []
            cliente = XtreamClient(
                ruim, "u", "s", backup_servers=bom, on_server_change=trocas.append
            )
            self.assertEqual(cliente.request("get_live_streams"), [{"ok": 1}])
            self.assertEqual((cliente.host, trocas), (bom, [bom]))
            self.assertTrue(cliente.stream_url("live", "5").startswith(bom))

    def test_conta_recusada_nao_tenta_o_reserva(self):
        reserva, pedidos = self.painel()
        cliente = XtreamClient(self.painel(403)[0], "u", "s", backup_servers=reserva)
        with self.assertRaises(RuntimeError):
            cliente.request("get_live_streams")
        self.assertEqual(pedidos, [])

    def test_todos_fora_do_ar_levanta_erro_sem_credencial(self):
        cliente = XtreamClient(
            self.fora_do_ar(), "usuario1", "segredo1", backup_servers=self.fora_do_ar()
        )
        with self.assertRaises(RuntimeError) as erro:
            cliente.request("get_live_streams")
        self.assertNotIn("segredo1", str(erro.exception))
        cliente.ensure_reachable()  # mantém o principal e deixa o player mostrar a falha

    def test_reproducao_troca_quando_o_principal_abre_mas_esta_quebrado(self):
        bom, _ = self.painel()
        for ruim in (self.fora_do_ar(), self.painel(502)[0]):
            cliente = XtreamClient(ruim, "u", "s", backup_servers=bom)
            cliente.ensure_reachable()
            self.assertEqual(cliente.host, bom)

    def test_sem_reserva_reproduzir_nao_consulta_o_painel(self):
        unico, pedidos = self.painel()
        XtreamClient(unico, "u", "s").ensure_reachable()
        self.assertEqual(pedidos, [])

    def test_lista_vazia_de_verdade_continua_vazia(self):
        cliente = XtreamClient(
            self.painel(corpo=b"[]")[0], "u", "s", backup_servers=self.painel(corpo=b"[]")[0]
        )
        self.assertEqual(cliente.request("get_live_streams"), [])
        self.assertEqual(cliente.host, cliente.servers[0])

    def test_reserva_em_uso_e_lembrado_por_um_tempo(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        principal, reserva = self.fora_do_ar(), self.painel()[0]
        ajustes = {
            "xtream_url": principal,
            "xtream_username": "u",
            "xtream_password": "s",
            "xtream_backup_servers": reserva,
            "profile_path": pasta.name,
        }
        AppContainer(ajustes).xtream.ensure_reachable()
        self.assertEqual(AppContainer(ajustes).xtream.host, reserva)
        # Tirou o reserva das configurações: não continua usando.
        self.assertEqual(
            AppContainer({**ajustes, "xtream_backup_servers": ""}).xtream.host, principal
        )
        original = services._ACTIVE_SERVER_TTL_S
        self.addCleanup(setattr, services, "_ACTIVE_SERVER_TTL_S", original)
        services._ACTIVE_SERVER_TTL_S = 0
        self.assertEqual(AppContainer(ajustes).xtream.host, principal)


if __name__ == "__main__":
    unittest.main()
