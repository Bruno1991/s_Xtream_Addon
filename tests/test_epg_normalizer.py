# -*- coding: utf-8 -*-
"""Normalizador de EPG: limpeza de nomes de canais e títulos de mídia."""

import unittest

import conftest_paths  # noqa: F401
from sxtream_epg import normalizer


class TestNormalizer(unittest.TestCase):
    def test_strip_accents(self):
        self.assertEqual(normalizer.strip_accents("São João"), "Sao Joao")

    def test_clean_channel_title_remove_qualidade(self):
        out = normalizer.clean_channel_title("BR: Globo HD")
        self.assertNotIn("HD", out.upper().split())
        self.assertIn("GLOBO", out.upper())

    def test_normalize_channel_name_consistente(self):
        a = normalizer.normalize_channel_name("[BR] SPORTV 2 FHD")
        b = normalizer.normalize_channel_name("sportv 2")
        self.assertTrue(a)
        self.assertEqual(a, b)

    def test_clean_media_title_separa_ano(self):
        titulo, ano = normalizer.clean_media_title("Matrix (1999)")
        self.assertIn("MATRIX", titulo.upper())
        self.assertEqual(ano, "1999")

    def test_normalize_search_term(self):
        self.assertEqual(
            normalizer.normalize_search_term("  Família  Addams "),
            normalizer.normalize_search_term("familia addams"),
        )


if __name__ == "__main__":
    unittest.main()
