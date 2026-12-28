"""TV ao vivo: agrupamento por canal e categoria e limite de qualidade (sem Kodi)."""

import os
import tempfile
import unittest
from unittest import mock
from urllib.parse import parse_qsl

import conftest_paths  # noqa: F401
from sxtream import playback
from sxtream.app.services import AppContainer
from sxtream.app.sync import _parse_streams
from sxtream.domain.live_channels import (
    choose_live_variant,
    display_name,
    group_variants,
    merge_live_categories,
    variant_quality,
)
from sxtream.domain.models import Category, MediaItem
from sxtream.parental import is_restricted
from sxtream.routing import Request
from sxtream.screens import catalog
from sxtream.ui import cards


def canais(*nomes, categoria="1", inicio=1):
    dados = [
        {"stream_id": inicio + i, "name": nome, "category_id": categoria}
        for i, nome in enumerate(nomes)
    ]
    return _parse_streams("live", 1, dados)


def fontes(grupos):
    return [[item.source_name for item in grupo] for grupo in grupos]


class AgrupamentoTest(unittest.TestCase):
    def test_uma_entrada_por_canal_da_melhor_para_a_menor(self):
        itens = canais("ESPN SD", "ESPN H265", "ESPN FHD", "ESPN 2 HD", "ESPN 4K", "ESPN HD¹")
        self.assertEqual(
            fontes(group_variants(itens)),
            [["ESPN 4K", "ESPN FHD", "ESPN HD¹", "ESPN H265", "ESPN SD"], ["ESPN 2 HD"]],
        )

    def test_nao_junta_transmissoes_diferentes(self):
        self.assertEqual(len(group_variants(canais("JOGO", "JOGO", "JOGO"))), 3)
        self.assertEqual(len(group_variants(canais("GLOBO SP HD", "GLOBO MINAS HD"))), 2)
        self.assertEqual(len(group_variants(canais("AXN HD", "AXN HD [LEG]"))), 2)
        self.assertEqual(len(group_variants(canais("Paramount+ HD", "Paramount HD"))), 2)
        self.assertEqual(len(group_variants(canais("4K", "HD"))), 2)

    def test_canal_unico_sem_marca_entra_no_grupo(self):
        self.assertEqual(
            fontes(group_variants(canais("Futura", "Futura HD"))), [["Futura HD", "Futura"]]
        )

    def test_qualidade_do_nome(self):
        esperado = {
            "Globo Full HD": (3, "FHD"),
            "Globo HD¹": (2, "HD"),
            "Globo H.265": (0, "H265"),
            "Globo": (0, ""),
        }
        for nome, qualidade in esperado.items():
            self.assertEqual(variant_quality(canais(nome)[0]), qualidade, nome)
        self.assertEqual(display_name(canais("GLOBO SP FHD")[0]), "Globo SP FHD")
        # O título e o agrupamento usam a mesma lista de marcas.
        self.assertEqual(display_name(canais("ESPN Full HD 60 FPS")[0]), "ESPN FHD")

    def test_limite_de_qualidade(self):
        itens = canais("X 4K", "X FHD", "X HD", "X SD")

        def escolhida(*limites, itens=itens):
            return choose_live_variant(itens, *limites).source_name

        self.assertEqual(escolhida("4k"), "X 4K")
        self.assertEqual(escolhida("auto"), "X FHD")
        self.assertEqual(escolhida("hd"), "X HD")
        self.assertEqual(escolhida("auto", 5.0), "X HD")
        self.assertEqual(escolhida("4k", 1.0), "X SD")
        # Sem marca ou só com o codec, a resolução é desconhecida: conta como HD, não como a pior.
        self.assertEqual(escolhida("auto", itens=canais("X", "X SD")), "X")
        self.assertEqual(escolhida("sd", itens=canais("X HD", "X H265")), "X HD")
        # Nada dentro do limite: a mais leve, não a mais pesada.
        self.assertEqual(escolhida("sd", itens=canais("X 4K", "X FHD")), "X FHD")

    def test_categorias_unidas_como_no_app(self):
        nomes = ["Canais | SBT", "SBT H264", "Canais | SBT Full HD", "Globo 4K", "BR | Globo [HD]"]
        nomes += ["Adultos HD", "Adultos H265", "Canais | 4K", "TV | Hot", "Hot Wheels 4K"]
        categorias = [Category(str(i), nome) for i, nome in enumerate(nomes)]
        unidas = merge_live_categories(categorias, lambda n: is_restricted(category_name=n))
        self.assertEqual(
            [(c.name, [m.category_id for m in c.members]) for c in unidas],
            [
                ("SBT", ["0", "1", "2"]),
                ("Globo", ["3", "4"]),
                ("Adultos", ["5", "6"]),
                ("4K", ["7"]),
                ("Hot", ["8"]),
                ("Hot Wheels", ["9"]),
            ],
        )


class NavegacaoTest(unittest.TestCase):
    """Lista, menu de qualidade e favoritos sobre um banco de verdade."""

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        aviso = mock.patch.object(catalog, "notify_addon_in_use")
        aviso.start()
        self.addCleanup(aviso.stop)
        self.app = AppContainer(
            {"profile_path": pasta.name, "epg_enabled": "false", "live_max_quality": "hd"}
        )
        self.app.catalog.upsert_categories(
            [Category("1", "Canais | SBT"), Category("2", "SBT H265"), Category("3", "Esportes")]
        )
        self.app.catalog.upsert_media_items(
            canais("SBT FHD", "SBT HD")
            + canais("SBT", categoria="2", inicio=10)
            + canais("ESPN HD", categoria="3", inicio=20)
        )
        self.assertTrue(os.path.exists(os.path.join(pasta.name, "sxtream.db")))

    def listar(self, canais, **opcoes):
        with mock.patch("sxtream.ui.directory.add_folder") as add, mock.patch.object(
            cards, "icon_path", return_value="i.png"
        ):
            cards.render_live_channels(
                Request("plugin://x/", 1, {}), self.app, canais, "", **opcoes
            )
        return [
            (
                c.args[1],
                dict(parse_qsl(c.args[2].split("?")[1]))["stream_id"],
                [rotulo for rotulo, _acao in c.kwargs["context_menu"]],
            )
            for c in add.call_args_list
        ]

    def test_categoria_unida_mostra_um_card_na_qualidade_do_limite(self):
        lista = self.listar(self.app.live_channels_in(self.app.live_category("1")))
        self.assertEqual(
            lista, [("SBT", "2", ["Escolher qualidade", "Adicionar/Remover Favoritos"])]
        )
        self.assertEqual(
            [display_name(v) for v in self.app.live_variants("10")],
            ["SBT FHD", "SBT HD", "SBT H265"],
        )

    def test_busca_agrupa_e_favoritos_mostram_o_canal_exato(self):
        self.assertEqual(
            [
                c[0]
                for c in self.listar(
                    self.app.live_channels(self.app.catalog.search_media("live", "sbt"))
                )
            ],
            ["SBT"],
        )
        self.app.catalog.add_favorite("live", "1")
        favoritos = self.listar(
            [(item,) for item in self.app.catalog.get_favorites("live")], exact=True
        )
        self.assertEqual([c[:2] for c in favoritos], [("SBT FHD", "1")])

    def test_favorito_vale_para_o_canal_em_qualquer_qualidade(self):
        self.app.catalog.add_favorite("live", "1")
        self.app.catalog.add_favorite("live", "20")
        self.assertFalse(self.app.toggle_favorite("live", "2"))
        self.assertEqual(self.app.catalog.get_favorite_ids("live"), ["20"])
        self.assertTrue(self.app.toggle_favorite("live", "2"))
        self.assertIn("2", self.app.catalog.get_favorite_ids("live"))

    def test_escolher_qualidade_toca_a_transmissao_marcada(self):
        gui = mock.MagicMock()
        gui.Dialog.return_value.select.return_value = 0
        with mock.patch.dict("sys.modules", {"xbmcgui": gui}), mock.patch.object(
            playback, "play_item"
        ) as tocar:
            playback.choose_quality(Request("plugin://x/", -1, {}), self.app, "2")
            self.assertEqual(tocar.call_args.args[3], "1")
            tocar.reset_mock()
            gui.Dialog.return_value.select.return_value = -1
            playback.choose_quality(Request("plugin://x/", -1, {}), self.app, "2")
            tocar.assert_not_called()

    def test_categoria_com_marca_no_nome_nao_junta_jogos_diferentes(self):
        self.app.catalog.upsert_categories([Category("9", "Jogos FHD")])
        self.app.catalog.upsert_media_items(
            canais("JOGO", "JOGO", "JOGO", categoria="9", inicio=90)
        )
        self.assertEqual(
            len(self.listar(self.app.live_channels_in(self.app.live_category("9")))), 3
        )

    def test_atalho_antigo_para_categoria_unida(self):
        self.assertEqual(self.app.live_category("2").category_id, "1")
        with mock.patch.object(catalog, "ensure_streams_loaded") as carregar, mock.patch(
            "sxtream.ui.directory.finish_directory"
        ), mock.patch("sxtream.ui.directory.init_directory"), mock.patch(
            "sxtream.ui.directory.add_folder"
        ) as add, mock.patch.object(cards, "icon_path", return_value="i.png"):
            catalog.show_category(Request("plugin://x/", 1, {}), self.app, "live", "2", "")
            self.assertEqual([c.args[2] for c in carregar.call_args_list], ["1", "2"])
            self.assertEqual([c.args[1] for c in add.call_args_list], ["SBT"])
            carregar.reset_mock()
            catalog.show_category(Request("plugin://x/", 1, {}), self.app, "live", "404", "")
            self.assertEqual([c.args[2] for c in carregar.call_args_list], ["404"])

    def test_busca_respeita_o_limite_mesmo_com_resultado_cortado(self):
        achado = self.app.catalog.get_media_item("live", "1")  # só o FHD veio na busca
        self.assertEqual([c[1] for c in self.listar(self.app.live_channels([achado]))], ["2"])

    def test_canal_fora_do_catalogo_nao_quebra(self):
        self.assertEqual(self.app.live_variants("999"), ())
        orfao = MediaItem("live", "50", "Solto", category_id="77", source_name="Solto HD")
        self.app.catalog.upsert_media_items([orfao])
        self.assertEqual(len(self.app.live_variants("50")), 1)


if __name__ == "__main__":
    unittest.main()
