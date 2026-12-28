"""O Kodi 19 usa Python 3.8, onde tipos genéricos só podem aparecer em anotações."""

import ast
import os
import unittest

from conftest_paths import ADDONS

NATIVOS = {"dict", "frozenset", "list", "set", "tuple", "type"}


class Python38Test(unittest.TestCase):
    def test_sem_tipo_generico_em_tempo_de_execucao(self):
        for pasta, _, arquivos in os.walk(ADDONS):
            for arquivo in arquivos:
                if not arquivo.endswith(".py"):
                    continue
                caminho = os.path.join(pasta, arquivo)
                with open(caminho, encoding="utf-8") as fonte:
                    arvore = ast.parse(fonte.read(), feature_version=(3, 8))
                proibidos = NATIVOS | {
                    nome.asname or nome.name
                    for no in ast.walk(arvore)
                    if isinstance(no, ast.ImportFrom) and no.module == "collections.abc"
                    for nome in no.names
                }
                for atribuicao in (no for no in ast.walk(arvore) if isinstance(no, ast.Assign)):
                    for no in ast.walk(atribuicao.value):
                        if isinstance(no, ast.Subscript) and isinstance(no.value, ast.Name):
                            self.assertNotIn(no.value.id, proibidos, f"{caminho}:{no.lineno}")


if __name__ == "__main__":
    unittest.main()
