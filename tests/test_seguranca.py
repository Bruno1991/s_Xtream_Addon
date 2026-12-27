# -*- coding: utf-8 -*-
"""Sanitização de mensagens de erro: nunca vazar URL, credencial ou caminho local."""

import unittest

import conftest_paths  # noqa: F401  (ajusta sys.path)
from sxtream_core.notifications import sanitize_error_message


class TestSanitizeErrorMessage(unittest.TestCase):
    def test_remove_url_com_credenciais(self):
        msg = "Falha em http://painel.tv:8080/player_api.php?username=joao&password=1234"
        out = sanitize_error_message(msg)
        self.assertNotIn("painel.tv", out)
        self.assertNotIn("1234", out)
        self.assertNotIn("joao", out)
        self.assertIn("[URL]", out)

    def test_redact_par_chave_valor(self):
        out = sanitize_error_message("erro token=abcdef123 na sessao")
        self.assertNotIn("abcdef123", out)
        self.assertIn("[REDACTED]", out)

    def test_remove_caminho_local_windows(self):
        out = sanitize_error_message(r"nao abriu C:\Users\conta\segredo.txt")
        self.assertNotIn("conta", out)
        self.assertIn("[CAMINHO]", out)

    def test_fallback_para_vazio(self):
        self.assertEqual(sanitize_error_message("", "padrao"), "padrao")
        self.assertEqual(sanitize_error_message(None, "padrao"), "padrao")

    def test_limita_tamanho(self):
        out = sanitize_error_message("x" * 500)
        self.assertLessEqual(len(out), 160)


if __name__ == "__main__":
    unittest.main()
