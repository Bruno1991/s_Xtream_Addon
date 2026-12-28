"""A página do Pages precisa ser navegável como fonte HTTP dentro do Kodi.

Reproduz a regra de xbmc/filesystem/HTTPDirectory.cpp: um link só vira item da
lista quando o texto visível é igual ao destino. No Kodi 19 o link também não
pode ter outro atributo além de href.

O feed também precisa estar na lista: o Kodi guarda a listagem da fonte em
memória e CFile::Open recusa, sem ir à rede, arquivo dessa pasta que não
apareceu nela (o repositório instalado abria vazio até reiniciar o Kodi).
"""

import html
import importlib.util
import os
import re
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FIM = r"\s*(.*?)\s*</a>(.+?)(?=<a|</tr|$)"
REGRAS = {
    "Kodi 19": r'<a href="(.*?)">' + _FIM,
    "Kodi 20+": r'<a href="([^"]*)"[^>]*>' + _FIM,
}


def listar_como_kodi(pagina, regra):
    itens = []
    for m in re.finditer(regra, pagina, re.IGNORECASE | re.DOTALL):
        link = re.split(r"[?#]", m.group(1).removeprefix("/"))[0]
        nome = html.unescape(m.group(2).strip()).rstrip("/")
        alvo = unquote(html.unescape(link)).rstrip("/")
        if alvo and alvo != ".." and nome == alvo:
            itens.append(link)
    return itens


def _carregar_build():
    caminho = os.path.join(ROOT, "scripts", "build.py")
    spec = importlib.util.spec_from_file_location("build_kodi", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class FonteKodiTest(unittest.TestCase):
    def test_raiz_lista_repositorio_zips_e_feed(self):
        build = _carregar_build()
        catalogo = [
            ("plugin.video.sxtream", "sXtream", "9.9.9", ""),
            ("repository.sxtream", "sXtream Repo", "1.2.3", ""),
        ]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "REPO_DIR", tmp):
            build.write_landing(catalogo)
            with open(os.path.join(tmp, "index.html"), encoding="utf-8") as fh:
                pagina = fh.read()
        for versao, regra in REGRAS.items():
            with self.subTest(versao):
                self.assertEqual(
                    listar_como_kodi(pagina, regra),
                    [
                        "repository.sxtream-1.2.3.zip",
                        "zips/",
                        "addons.xml",
                        "addons.xml.md5",
                    ],
                )


if __name__ == "__main__":
    unittest.main()
