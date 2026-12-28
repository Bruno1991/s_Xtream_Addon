"""Sincronização com o app sXtream: cifra, protocolo e regras de mesclagem (sem Kodi)."""

import os
import socket
import tempfile
import unittest

import conftest_paths  # noqa: F401
from sxtream.app import lan_sync
from sxtream.app.lan_sync import Account, LanSyncServer
from sxtream.app.services import AppContainer
from sxtream.app.sync_state import apply_snapshot, build_snapshot
from sxtream.domain.models import MediaItem
from sxtream.infrastructure.aes_gcm import AesGcm
from sxtream.persistence.database import Database
from sxtream.persistence.repository import CatalogRepository

CONTA = Account("bruno", "segredo123")
# Mesmo vetor do KodiInteropTest.kt, no app.
MARCA = "5d47b0a4a323fc4f"
CIFRADO = (
    "5f091fa11b95910eb708e9dfd955fb25cd34af499649efcfcf6065208606af5369fe47ac7ba8f3a4"
    "78cc982f531de8a103b53fea2f2d3e0d880a581fc583de3e"
)
T0 = 1_798_000_000_000


class AesGcmTest(unittest.TestCase):
    def test_vetores_do_nist(self):
        zeros = AesGcm(bytes(32))
        self.assertEqual(
            zeros.encrypt(b"", b"", bytes(12))[12:].hex(), "530f8afbc74536b9a963b4f1c4cb738b"
        )
        cifra = AesGcm(bytes.fromhex("feffe9928665731c6d6a8f9467308308" * 2))
        texto = bytes.fromhex(
            "d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532f"
            "cf0e2449a6b525b16aedf5aa0de657ba637b39"
        )
        aad = bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")
        saida = cifra.encrypt(texto, aad, bytes.fromhex("cafebabefacedbaddecaf888"))
        self.assertEqual(saida[-16:].hex(), "76fc6ece0f4e1768cddf8853bb2d551b")
        self.assertEqual(cifra.decrypt(saida, aad), texto)

    def test_recusa_conteudo_alterado(self):
        cifra = AesGcm(bytes(32))
        saida = bytearray(cifra.encrypt(b"favoritos", b"marca"))
        self.assertIsNone(cifra.decrypt(bytes(saida), b"outra"))
        saida[13] ^= 1
        self.assertIsNone(cifra.decrypt(bytes(saida), b"marca"))
        self.assertIsNone(cifra.decrypt(b"curto", b"marca"))


class ProtocoloTest(unittest.TestCase):
    def test_vetor_compartilhado_com_o_app(self):
        segredo = lan_sync.derive_secret(CONTA)
        self.assertEqual(segredo.tag, MARCA)
        texto = segredo.cipher.decrypt(bytes.fromhex(CIFRADO), MARCA.encode())
        self.assertEqual(texto.decode(), '{"origem":"kodi","título":"Ação"}')

    def test_endereco_diferente_do_mesmo_painel_e_a_mesma_conta(self):
        def conta(servidor):
            return AppContainer(
                {
                    "xtream_url": servidor,
                    "xtream_username": "bruno",
                    "xtream_password": "segredo123",
                }
            ).lan_account

        self.assertEqual(conta("http://dns1.exemplo:8080"), conta("https://dns2.exemplo"))
        self.assertEqual(conta("http://dns1.exemplo:8080"), CONTA)


class Aparelho:
    """Banco temporário com o mesmo catálogo em todos os aparelhos."""

    def __init__(self, teste, nome):
        pasta = tempfile.TemporaryDirectory()
        teste.addCleanup(pasta.cleanup)
        self.nome = nome
        self.db = Database(os.path.join(pasta.name, "sxtream.db"))
        self.db.initialize()
        self.catalogo = CatalogRepository(self.db)
        self.catalogo.upsert_media_items(
            [
                MediaItem("live", "1", "Globo", icon="http://x/g.png"),
                MediaItem("vod", "10", "Matrix"),
                MediaItem("series", "20", "Dark"),
            ]
        )

    def dados(self):
        return build_snapshot(self.catalogo, self.nome)

    def aplicar(self, dados):
        return apply_snapshot(self.catalogo, dados)

    def favoritos(self):
        return {
            (t, i) for t in ("live", "vod", "series") for i in self.catalogo.get_favorite_ids(t)
        }


def favorito(chave, quando, perfil="main"):
    return {"profileId": perfil, "itemKey": chave, "addedAtMillis": quando}


class MesclagemTest(unittest.TestCase):
    def setUp(self):
        self.a = Aparelho(self, "a")
        self.b = Aparelho(self, "b")

    def test_favorito_vai_e_a_remocao_tambem(self):
        self.a.catalogo.toggle_favorite("live", "1")
        self.assertEqual(self.b.aplicar(self.a.dados())["favorites_added"], 1)
        self.assertEqual(self.b.favoritos(), {("live", "1")})
        # O horário não pode mudar na ida e volta, senão os aparelhos nunca se estabilizam.
        self.assertEqual(self.a.dados()["favorites"], self.b.dados()["favorites"])

        with self.b.db.connect() as conexao:
            conexao.execute("UPDATE favorites SET created_at = '2026-12-01 10:00:00'")
        self.b.catalogo.toggle_favorite("live", "1")
        remocao = self.b.dados()["removedFavorites"][0]
        with self.a.db.connect() as conexao:
            conexao.execute("UPDATE favorites SET created_at = '2026-12-01 10:00:00'")
        self.assertEqual(self.a.aplicar(self.b.dados())["favorites_removed"], 1)
        self.assertEqual(self.a.favoritos(), set())
        # App antigo, que ainda tem o favorito, não o ressuscita; se for refeito depois, volta.
        self.a.aplicar({"favorites": [favorito("live:1", remocao["removedAtMillis"] - 1)]})
        self.assertEqual(self.a.favoritos(), set())
        self.a.aplicar({"favorites": [favorito("live:1", remocao["removedAtMillis"] + 1)]})
        self.assertEqual(self.a.favoritos(), {("live", "1")})
        self.assertEqual(self.a.dados()["removedFavorites"], [])

    def test_ignora_outros_perfis_e_dados_invalidos(self):
        invalidos = [favorito("live:1", T0, "filhos"), favorito("x:1", T0), favorito("vod:", T0)]
        invalidos += [favorito("vod:10", "ontem"), favorito("vod:10", 10**18), None, 7]
        resultado = self.a.aplicar(
            {"favorites": invalidos, "progress": [{"profileId": "main"}], "removedFavorites": {}}
        )
        self.assertEqual(set(resultado.values()), {0})
        with self.assertRaises(ValueError):
            self.a.aplicar([])

    def test_progresso_de_filme_e_episodio(self):
        self.a.catalogo.update_playback_progress("vod", "10", 600.5, 7200)
        self.a.catalogo.save_episode_ref("201", "20", 1, 3, "Passado e presente", "mkv")
        self.a.catalogo.update_playback_progress("series", "201", 60, 3000)
        dados = self.a.dados()
        episodio = next(p for p in dados["progress"] if p["kind"] == "SERIES")
        self.assertEqual((episodio["itemKey"], episodio["itemId"]), ("episode:201", "20"))
        self.assertEqual((episodio["title"], episodio["episode"]["number"]), ("Dark", 3))

        self.assertEqual(self.b.aplicar(dados)["progress_updated"], 2)
        self.assertEqual(self.b.catalogo.get_playback_progress("vod", "10")["position"], 600.5)
        self.assertEqual(self.b.dados()["progress"], dados["progress"])
        self.assertEqual(self.b.aplicar(dados)["progress_updated"], 0)

    def test_assistido_no_app_nao_oferece_retomada(self):
        filme = {
            "profileId": "main",
            "itemKey": "vod:10",
            "kind": "VOD",
            "itemId": "10",
            "positionMs": 930_000,
            "durationMs": 1_000_000,
            "completed": True,
            "updatedAtMillis": T0,
        }
        self.a.aplicar({"progress": [filme]})
        self.assertEqual(
            self.a.catalogo.get_playback_progress("vod", "10"),
            {"position": 1000.0, "total": 1000.0},
        )
        self.assertTrue(self.a.dados()["progress"][0]["completed"])


class RedeTest(unittest.TestCase):
    def setUp(self):
        self.a = Aparelho(self, "a")
        self.b = Aparelho(self, "b")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as livre:
            livre.bind(("127.0.0.1", 0))
            self.porta = livre.getsockname()[1]
        servidor = LanSyncServer(CONTA, "a", self.a.dados, self.a.aplicar, port=self.porta)
        servidor.start()
        self.addCleanup(servidor.stop)
        self.servidor = servidor

    def sincronizar(self, conta):
        return lan_sync.sync_now(
            conta, "b", self.b.dados, self.b.aplicar, port=self.porta, targets=["127.0.0.1"]
        )

    def test_troca_nos_dois_sentidos(self):
        self.a.catalogo.toggle_favorite("live", "1")
        self.b.catalogo.toggle_favorite("vod", "10")
        resultado = self.sincronizar(CONTA)
        self.assertEqual((resultado["peers_found"], resultado["peers_synced"]), (1, 1))
        self.assertEqual(self.a.favoritos(), {("live", "1"), ("vod", "10")})
        self.assertEqual(self.b.favoritos(), self.a.favoritos())

    def test_outra_conta_nao_enxerga_nem_troca(self):
        outra = CONTA._replace(password="errada")
        self.assertFalse(self.servidor.saw_other_account)
        self.assertEqual(self.sincronizar(outra)["peers_found"], 0)
        self.assertTrue(self.servidor.saw_other_account)
        segredo = lan_sync.derive_secret(outra)
        with self.assertRaises(OSError):
            lan_sync.exchange("127.0.0.1", self.servidor.tcp_port, segredo, self.b.dados())
        # Lixo na porta não derruba o serviço.
        with socket.create_connection(("127.0.0.1", self.servidor.tcp_port)) as s:
            s.sendall(b"\x7f\xff\xff\xffGET / HTTP/1.1")
        self.assertEqual(self.sincronizar(CONTA)["peers_synced"], 1)


if __name__ == "__main__":
    unittest.main()
