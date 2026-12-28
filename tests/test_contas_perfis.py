"""Banco por conta, PIN de 4 dígitos e Perfil Kids, pela entrada real do add-on."""

import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import parse_qsl
from xml.etree import ElementTree

import conftest_paths
from sxtream import bootstrap, parental, ui
from sxtream.app.backup import apply_import_payload, backup_filename, build_export_payload
from sxtream.app.services import AppContainer
from sxtream.app.sync import _parse_streams
from sxtream.domain.models import KIDS_PROFILE, Category
from sxtream.persistence.database import Database, clear_catalogs, open_account_database
from sxtream.persistence.repository import CatalogRepository
from sxtream.ui import directory  # noqa: F401  (carregado antes do Kodi de mentira)


class ContaTest(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = pasta.name

    def favoritos(self, usuario, senha="s", servidor="http://um"):
        return CatalogRepository(open_account_database(self.pasta, usuario, senha, servidor))

    def test_cada_conta_tem_os_seus_favoritos(self):
        self.favoritos("ana").add_favorite("vod", "1")
        self.assertEqual(self.favoritos("bia").get_favorite_ids("vod"), [])
        self.favoritos("bia").add_favorite("vod", "2")
        self.assertEqual(self.favoritos("ana").get_favorite_ids("vod"), ["1"])
        self.assertEqual(self.favoritos("bia").get_favorite_ids("vod"), ["2"])
        self.assertEqual(self.favoritos("", "").get_favorite_ids("vod"), [])

    def test_trocar_a_senha_ou_o_endereco_nao_perde_os_favoritos(self):
        for usuario in ("ana", "bia"):  # a primeira usa sxtream.db; a segunda, outro arquivo
            self.favoritos(usuario).add_favorite("vod", usuario)
            for mudou in ({"senha": "s2"}, {"senha": "s2", "servidor": "http://dois"}):
                self.assertEqual(
                    self.favoritos(usuario, **mudou).get_favorite_ids("vod"), [usuario]
                )
        # Mesmo nome de usuário em outro provedor é outra conta.
        outra = self.favoritos("ana", "x", "http://outro-provedor")
        self.assertEqual(outra.get_favorite_ids("vod"), [])
        self.assertEqual(len(os.listdir(self.pasta)), 3)

    def test_limpar_apaga_so_o_catalogo_e_de_todas_as_contas(self):
        itens = _parse_streams("vod", 1, [{"stream_id": 1, "name": "F"}])
        for usuario in ("ana", "bia"):
            catalogo = self.favoritos(usuario)
            catalogo.upsert_media_items(itens)
            catalogo.add_favorite("vod", "1")
        clear_catalogs(self.pasta)
        for usuario in ("ana", "bia"):
            catalogo = self.favoritos(usuario)
            self.assertFalse(catalogo.has_media_items("vod"))
            self.assertEqual(catalogo.get_favorite_ids("vod"), ["1"])

    def test_backup_leva_os_dois_perfis_e_nao_entra_em_outra_conta(self):
        def app(usuario):
            return AppContainer(
                {"profile_path": self.pasta, "xtream_username": usuario, "xtream_password": "s"}
            )

        ana, bia = app("ana"), app("bia")
        ana.catalog.add_favorite("vod", "1")
        CatalogRepository(ana.database, KIDS_PROFILE).add_favorite("vod", "2")
        backup = build_export_payload(ana)
        # O arquivo sai do aparelho: nada derivado da senha, e nunca duas marcas iguais.
        self.assertNotIn(backup["account"], ("", build_export_payload(ana)["account"]))
        for impressao in ana.database.account.split("|"):
            self.assertNotIn(impressao, str(backup))
        self.assertEqual(backup_filename(bia), "stv_backup-2.json")
        self.assertNotEqual(backup_filename(ana), backup_filename(bia))
        with self.assertRaises(ValueError):
            apply_import_payload(bia, backup)
        for item_id, perfil in (("1", "main"), ("2", KIDS_PROFILE)):
            CatalogRepository(ana.database, perfil).toggle_favorite("vod", item_id)
        self.assertEqual(apply_import_payload(ana, backup), 2)
        kids = CatalogRepository(ana.database, KIDS_PROFILE)
        self.assertEqual(kids.get_favorite_ids("vod"), ["2"])
        del backup["account"]  # arquivo da 1.2.1
        self.assertEqual(apply_import_payload(bia, backup), 2)

    def test_quem_ja_tinha_o_addon_nao_perde_nada(self):
        antigo = Database(os.path.join(self.pasta, "sxtream.db"))
        antigo.initialize()
        with antigo.connect() as conexao:  # como a 1.2.1 deixava o banco
            conexao.executescript("""
                DROP TABLE favorites; DROP TABLE favorite_removals; DROP TABLE playback_progress;
                CREATE TABLE favorites (media_type TEXT NOT NULL, item_id TEXT NOT NULL,
                    created_at TEXT NOT NULL, PRIMARY KEY (media_type, item_id));
                CREATE TABLE favorite_removals (media_type TEXT NOT NULL, item_id TEXT NOT NULL,
                    removed_at TEXT NOT NULL, PRIMARY KEY (media_type, item_id));
                CREATE TABLE playback_progress (media_type TEXT NOT NULL, item_id TEXT NOT NULL,
                    position REAL NOT NULL, total REAL NOT NULL, updated_at TEXT NOT NULL,
                    PRIMARY KEY (media_type, item_id));
                INSERT INTO favorites VALUES ('vod', '7', '2026-12-01 10:00:00');
                INSERT INTO favorite_removals VALUES ('vod', '8', '2026-12-01 10:00:00');
                INSERT INTO playback_progress VALUES ('vod', '7', 5, 100, '2026-12-01 10:00:00');
                UPDATE schema_version SET version = 8;
                PRAGMA user_version = 0;
            """)
        catalogo = self.favoritos("ana")
        self.assertEqual(catalogo.get_favorite_ids("vod"), ["7"])
        self.assertEqual(len(catalogo.favorite_removals()), 1)
        self.assertEqual(catalogo.get_playback_progress("vod", "7"), {"position": 5, "total": 100})
        with sqlite3.connect(os.path.join(self.pasta, "sxtream.db")) as conexao:
            tabelas = [nome for (nome,) in conexao.execute("SELECT name FROM sqlite_master")]
        conexao.close()
        self.assertFalse([nome for nome in tabelas if nome.endswith("_v8")])

    def test_perfil_kids_nao_entra_na_sincronizacao(self):
        app = AppContainer({"profile_path": self.pasta, "active_profile": KIDS_PROFILE})
        kids, principal = app.catalog, CatalogRepository(app.database)
        principal.upsert_media_items(
            _parse_streams("vod", 1, [{"stream_id": n, "name": f"F{n}"} for n in (1, 2)])
        )
        kids.add_favorite("vod", "1")
        kids.update_playback_progress("vod", "1", 5, 100)
        enviado = app.sync_snapshot()
        self.assertEqual((enviado["favorites"], enviado["progress"]), ([], []))
        principal.add_favorite("vod", "2")
        recebido = app.sync_snapshot()
        principal.toggle_favorite("vod", "2")
        recebido["favorites"][0]["addedAtMillis"] += 60_000
        app.apply_sync_snapshot(recebido)
        self.assertEqual(kids.get_favorite_ids("vod"), ["1"])
        self.assertEqual(principal.get_favorite_ids("vod"), ["2"])


class Kodi:
    """Add-on aberto num Kodi de mentira: guarda os ajustes e o que apareceu na tela."""

    def __init__(self, pasta):
        self.ajustes = {
            "xtream_url": "http://painel.exemplo",
            "xtream_username": "ana",
            "xtream_password": "s",
            "epg_enabled": "false",
        }
        self.pasta = pasta
        self.digitar = []
        self.modulos = {
            nome: mock.MagicMock()
            for nome in ("xbmc", "xbmcgui", "xbmcplugin", "xbmcaddon", "xbmcvfs")
        }
        addon = self.modulos["xbmcaddon"].Addon.return_value
        addon.getSetting.side_effect = lambda chave: self.ajustes.get(chave, "")
        addon.setSetting.side_effect = self.ajustes.__setitem__
        addon.getAddonInfo.return_value = pasta
        self.modulos["xbmcvfs"].translatePath.side_effect = lambda caminho: caminho
        self.teclado = self.modulos["xbmcgui"].Dialog.return_value.numeric
        self.teclado.side_effect = lambda *_: self.digitar.pop(0)
        self.abrir_ajustes = addon.openSettings

    def abrir(self, **params):
        """Devolve {rótulo: link} da lista aberta e guarda se o Kodi pode pôr em cache."""
        consulta = "?" + "&".join(f"{k}={v}" for k, v in params.items())
        with mock.patch.dict(sys.modules, self.modulos), mock.patch(
            "sxtream.ui.directory.add_folder"
        ) as add, mock.patch("sxtream.ui.directory.finish_directory") as fim, mock.patch(
            "sxtream.ui.player.play_video", create=True
        ) as tocar, mock.patch("sxtream.bootstrap.show_sync_dialog") as self.sincronizar:
            bootstrap.run(["plugin://plugin.video.sxtream/", "1", consulta])
        # Some dos dois lugares, senão o Python 3.8 acha o player da chamada anterior.
        sys.modules.pop("sxtream.ui.player", None)
        vars(ui).pop("player", None)
        self.tocou = tocar.called
        self.cache = fim.call_args.kwargs.get("cache", True) if fim.called else None
        return {c.args[1]: dict(parse_qsl(c.args[2].partition("?")[2])) for c in add.call_args_list}


class NavegacaoTest(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.kodi = Kodi(pasta.name)
        catalogo = CatalogRepository(
            open_account_database(pasta.name, "ana", "s", "http://painel.exemplo")
        )
        for tipo in ("vod", "series"):
            catalogo.upsert_categories(
                [
                    Category("1", "Animação | Infantil", media_type=tipo),
                    Category("2", "Ação", media_type=tipo),
                    Category("3", "Adultos +18", media_type=tipo),
                ]
            )
            catalogo.upsert_media_items(
                _parse_streams(
                    tipo,
                    1,
                    [
                        {"stream_id": 11, "name": "Aventura Kids", "category_id": "1"},
                        {"stream_id": 12, "name": "Aventura Final", "category_id": "2"},
                        {"stream_id": 13, "name": "Aventura Noturna", "category_id": "3"},
                        {"stream_id": 14, "name": "Filme XXX", "category_id": "1"},
                    ],
                )
            )
        self.catalogo = catalogo

    def entrar_no_kids(self):
        self.kodi.ajustes["parental_pin"] = "1234"
        self.kodi.abrir(action="switch_profile")
        self.assertEqual(self.kodi.ajustes["active_profile"], "kids")

    def test_busca_e_favoritos_escondem_adulto_atras_do_pin(self):
        self.kodi.ajustes["parental_pin"] = "1234"
        self.catalogo.add_favorite("vod", "13")
        buscar = {"action": "search", "section": "vod", "query": "aventura"}
        lista = self.kodi.abrir(**buscar)
        self.assertEqual(set(lista), {"Conteúdo adulto (1)", "Aventura Kids", "Aventura Final"})
        for link in (buscar, {"action": "favorites", "section": "vod"}):
            link = self.kodi.abrir(**link)["Conteúdo adulto (1)"]
            self.kodi.digitar = ["9999"]
            self.assertEqual(self.kodi.abrir(**link), {})
            self.kodi.digitar = ["1234"]
            self.assertEqual(list(self.kodi.abrir(**link)), ["Aventura Noturna"])
            self.assertFalse(self.kodi.cache)

    def test_titulo_adulto_em_categoria_comum(self):
        self.kodi.ajustes["parental_pin"] = "1234"
        link = {"action": "category", "section": "vod", "category_id": "1"}
        lista = self.kodi.abrir(**link)
        self.assertEqual(set(lista), {"Conteúdo adulto (1)", "Aventura Kids"})
        self.kodi.digitar = ["1234"]
        self.assertEqual(list(self.kodi.abrir(**lista["Conteúdo adulto (1)"])), ["Filme XXX"])
        self.entrar_no_kids()
        self.assertEqual(list(self.kodi.abrir(**link)), ["Aventura Kids"])
        self.assertEqual(self.kodi.abrir(action="search", section="vod", query="xxx"), {})

    def test_categoria_adulta_nao_fica_no_cache(self):
        self.kodi.ajustes["parental_pin"] = "1234"
        self.kodi.digitar = ["1234"]
        link = {"action": "category", "section": "vod", "category_id": "3"}
        self.assertEqual(
            list(self.kodi.abrir(**link, category_name="Adultos +18")), ["Aventura Noturna"]
        )
        self.assertFalse(self.kodi.cache)

    def test_kids_so_mostra_conteudo_infantil(self):
        self.entrar_no_kids()
        inicio = self.kodi.abrir()
        self.assertEqual(list(inicio), ["TV ao Vivo", "VOD", "Séries", "Sair do Perfil Kids"])
        for secao in ("vod", "series"):
            lista = self.kodi.abrir(action="section", section=secao)
            self.assertEqual(set(lista), {"Buscar", "Favoritos", "Animação | Infantil"})
            # Link próprio: a lista do principal guardada pelo Kodi não serve no Kids.
            self.assertTrue(all(link["profile"] == "kids" for link in lista.values()))
            lista = self.kodi.abrir(action="search", section=secao, query="aventura")
            self.assertEqual(list(lista), ["Aventura Kids"])

    def test_link_direto_nao_fura_o_kids(self):
        self.entrar_no_kids()
        for link in (
            {"action": "category", "section": "vod", "category_id": "2"},
            {"action": "series_info", "series_id": "12"},
            {"action": "series_episodes", "series_id": "13"},
            {"action": "toggle_fav", "section": "vod", "stream_id": "12"},
        ):
            self.assertEqual(self.kodi.abrir(**link), {}, link)
        for link in (
            {"section": "vod", "stream_id": "12"},
            {"section": "vod", "stream_id": "13"},
            {"section": "vod", "stream_id": "desconhecido"},
            {"section": "series", "stream_id": "11"},  # episódio sem a série
            {"section": "series", "stream_id": "500", "series_id": "12"},
        ):
            self.kodi.abrir(action="play", **link)
            self.assertFalse(self.kodi.tocou, link)
        self.kodi.abrir(action="play", section="vod", stream_id="11")
        self.assertTrue(self.kodi.tocou)
        self.kodi.abrir(action="play", section="series", stream_id="500", series_id="11")
        self.assertTrue(self.kodi.tocou)

    def test_episodio_de_serie_adulta_pede_pin(self):
        self.kodi.ajustes["parental_pin"] = "1234"
        link = {"action": "play", "section": "series", "stream_id": "500", "title": "Episodio"}
        self.kodi.digitar = ["9999"]
        self.kodi.abrir(**link, series_id="13")
        self.assertFalse(self.kodi.tocou)
        self.kodi.abrir(**link, series_id="11")
        self.assertTrue(self.kodi.tocou)

    def test_sair_do_kids_ajustes_e_sincronizar_pedem_pin(self):
        self.entrar_no_kids()
        self.kodi.digitar = ["0000", "", "0000"]
        self.kodi.abrir(action="switch_profile")
        self.assertEqual(self.kodi.ajustes["active_profile"], "kids")
        self.kodi.abrir(action="settings")
        self.kodi.abrir_ajustes.assert_not_called()
        self.kodi.abrir(action="sync")
        self.kodi.sincronizar.assert_not_called()
        self.kodi.digitar = ["1234"]
        self.kodi.abrir(action="switch_profile")
        self.assertEqual(self.kodi.ajustes["active_profile"], "main")

    def test_entrar_no_kids_exige_criar_um_pin(self):
        self.kodi.digitar = [""]
        self.kodi.abrir(action="switch_profile")
        self.assertNotIn("active_profile", self.kodi.ajustes)
        self.kodi.digitar = ["4321", "4321"]
        self.kodi.abrir(action="switch_profile")
        self.assertEqual(self.kodi.ajustes["active_profile"], "kids")
        self.assertEqual(self.kodi.ajustes["parental_pin"], "4321")

    def test_favoritos_do_kids_sao_separados(self):
        self.catalogo.add_favorite("vod", "12")
        # Favorito do Kids cuja categoria deixou de ser infantil não aparece.
        CatalogRepository(self.catalogo.db, KIDS_PROFILE).add_favorite("vod", "12")
        self.entrar_no_kids()
        self.kodi.abrir(action="toggle_fav", section="vod", stream_id="11")
        self.assertEqual(
            list(self.kodi.abrir(action="favorites", section="vod")), ["Aventura Kids"]
        )
        self.assertEqual(self.catalogo.get_favorite_ids("vod"), ["12"])


class PinTest(unittest.TestCase):
    def executar(self, acao, salvo, *digitado):
        """Devolve o resultado da ação e o PIN que ficou salvo."""
        ajustes = {"parental_pin": salvo}
        addon = mock.Mock()
        addon.getSetting.side_effect = ajustes.get
        addon.setSetting.side_effect = ajustes.__setitem__
        gui = mock.MagicMock()
        numerico = gui.Dialog.return_value.numeric
        numerico.side_effect = list(digitado)
        with mock.patch.dict(sys.modules, {"xbmcgui": gui, "xbmc": mock.MagicMock()}):
            resultado = acao(addon)
        self.assertEqual(numerico.call_count, len(digitado))
        for chamada in numerico.call_args_list:
            self.assertIs(chamada.args[3], True)  # não mostra os números
        return resultado, ajustes["parental_pin"]

    def test_pin_novo_tem_quatro_digitos(self):
        conferir = parental.verify_parental_pin
        self.assertEqual(self.executar(conferir, "", "1234", "1234"), (True, "1234"))
        self.assertEqual(self.executar(conferir, "", "1234", "1235"), (False, ""))
        for ruim in ("123", "12345", "123456"):
            self.assertEqual(self.executar(conferir, "", ruim), (False, ""))

    def test_conferir(self):
        conferir = parental.verify_parental_pin
        self.assertEqual(self.executar(conferir, "1234", "1234"), (True, "1234"))
        self.assertEqual(self.executar(conferir, "1234", "4321"), (False, "1234"))
        self.assertEqual(self.executar(conferir, "1234", "12345"), (False, "1234"))
        self.assertEqual(self.executar(conferir, "1234", ""), (False, "1234"))

    def test_pin_antigo_abre_e_pede_um_de_quatro(self):
        conferir = parental.verify_parental_pin
        self.assertEqual(
            self.executar(conferir, "123456", "123456", "4321", "4321"), (True, "4321")
        )
        # A 1.2.1 cortava em 6 dígitos; desistir do novo não tranca ninguém.
        self.assertEqual(self.executar(conferir, "123456", "12345678", ""), (True, "123456"))
        self.assertEqual(self.executar(conferir, "123456", "654321"), (False, "123456"))

    def test_senha_antiga_com_letras_continua_valendo(self):
        gui = mock.MagicMock()
        gui.Dialog.return_value.input.return_value = "errada"
        addon = mock.Mock()
        addon.getSetting.return_value = "abc123"
        with mock.patch.dict(sys.modules, {"xbmcgui": gui, "xbmc": mock.MagicMock()}):
            self.assertFalse(parental.verify_parental_pin(addon))
            addon.setSetting.assert_not_called()
            gui.Dialog.return_value.input.return_value = "abc123"
            gui.Dialog.return_value.numeric.return_value = "4321"
            self.assertTrue(parental.verify_parental_pin(addon))
        self.assertIn(mock.call("parental_pin", "4321"), addon.setSetting.mock_calls)

    def test_trocar(self):
        trocar = parental.change_pin
        self.assertEqual(self.executar(trocar, "1234", "1234", "4321", "4321")[1], "4321")
        self.assertEqual(self.executar(trocar, "1234", "9999")[1], "1234")
        self.assertEqual(self.executar(trocar, "", "4321", "4321")[1], "4321")


class AjustesTravadosTest(unittest.TestCase):
    """O "Configurar" do Kodi abre a janela dele direto; quem esconde é o settings.xml."""

    def test_com_pin_so_aparece_o_botao_de_desbloquear(self):
        caminho = os.path.join(
            conftest_paths.ROOT, "addons/plugin.video.sxtream/resources/settings.xml"
        )
        ajustes = ElementTree.parse(caminho).getroot().iter("setting")
        visivel_quando = {}
        for ajuste in ajustes:
            if ajuste.findtext("level") == "4":  # interno: nunca aparece
                self.assertEqual(ajuste.findtext("visible"), "false")
                continue
            condicao = ajuste.find("dependencies/dependency")
            self.assertIsNotNone(condicao, ajuste.get("id"))
            self.assertEqual(condicao.attrib["type"], "visible")
            self.assertEqual(condicao.attrib["setting"], parental.SETTINGS_LOCK)
            visivel_quando[ajuste.get("id")] = condicao.text
        self.assertEqual(visivel_quando.pop("unlock_settings"), "true")
        self.assertEqual(set(visivel_quando.values()), {"false"})

    def test_abre_so_com_o_pin_e_trava_ao_fechar(self):
        with tempfile.TemporaryDirectory() as pasta:
            kodi = Kodi(pasta)
            durante = []
            kodi.abrir_ajustes.side_effect = lambda: durante.append(
                kodi.ajustes.get(parental.SETTINGS_LOCK)
            )
            kodi.abrir(action="settings")  # sem PIN não há o que travar
            self.assertEqual(durante, [None])
            kodi.digitar = ["1234", "1234"]
            kodi.abrir(action="change_pin")
            self.assertEqual(kodi.ajustes[parental.SETTINGS_LOCK], "true")
            kodi.digitar = ["9999"]
            kodi.abrir(action="settings")
            self.assertEqual(durante, [None])
            kodi.digitar = ["1234"]
            kodi.abrir(action="settings")
            self.assertEqual(durante, [None, "false"])
            self.assertEqual(kodi.ajustes[parental.SETTINGS_LOCK], "true")


class RegraDeConteudoTest(unittest.TestCase):
    def test_adulto_igual_ao_app(self):
        for nome in (
            "Adultos",
            "Canais Adultos +18",
            "18 +",
            "XXX",
            "Erótico",
            "Pornô",
            "Sexy Hot",
            "Hustler TV",
            "Penthouse HD",
        ):
            self.assertTrue(parental.is_restricted(nome), nome)
        for nome in ("Hot Wheels City", "Red Hot Chili Peppers", "Vênus", "Adult Swim"):
            self.assertFalse(parental.is_restricted(nome), nome)

    def test_categoria_kids(self):
        for nome in ("Canais | Infantil", "Animação", "DISNEY+", "Animes", "Crianças"):
            self.assertTrue(parental.is_kids_category(nome), nome)
        for nome in ("Ação", "Esportes", "Hentai Animes +18", "Adultos | Desenhos", ""):
            self.assertFalse(parental.is_kids_category(nome), nome)


if __name__ == "__main__":
    unittest.main()
