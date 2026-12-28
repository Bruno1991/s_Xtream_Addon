"""Banco local: abrir de novo não disputa a escrita com a sincronização (sem Kodi)."""

import os
import sqlite3
import tempfile
import unittest

import conftest_paths  # noqa: F401
from sxtream.persistence.database import CURRENT_SCHEMA_VERSION, Database


class BancoTest(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.caminho = os.path.join(pasta.name, "sxtream.db")
        self.banco = Database(self.caminho)
        self.banco.initialize()

    def test_abrir_pronto_nao_espera_quem_esta_gravando(self):
        gravando = sqlite3.connect(self.caminho, isolation_level=None)
        self.addCleanup(gravando.close)
        gravando.execute("BEGIN IMMEDIATE")
        comandos = []
        novo = Database(self.caminho)
        novo._create_or_migrate = comandos.append
        novo.initialize()
        self.assertEqual(comandos, [])
        self.assertEqual(novo.fts_available, self.banco.fts_available)

    def test_banco_de_versao_anterior_e_conferido_uma_vez(self):
        with self.banco.connect() as conexao:
            conexao.execute("PRAGMA user_version = 0")
            conexao.execute("DROP TABLE catalog_sync_state")
            conexao.execute("CREATE TABLE tmdb_season_cache (series_name TEXT)")  # até a 1.2.1
            conexao.execute("UPDATE schema_version SET version = 9")
        Database(self.caminho).initialize()
        with self.banco.connect() as conexao:
            conexao.execute("SELECT * FROM catalog_sync_state")
            versao = conexao.execute("PRAGMA user_version").fetchone()[0]
            sobrou = conexao.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'tmdb_season_cache'"
            ).fetchone()
        self.assertEqual(versao, CURRENT_SCHEMA_VERSION)
        self.assertIsNone(sobrou)


if __name__ == "__main__":
    unittest.main()
