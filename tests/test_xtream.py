# -*- coding: utf-8 -*-
"""Testes do cliente Xtream e utilitários (rodam fora do Kodi).

    python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

# Importa o pacote lib do addon sem precisar do Kodi.
_RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "addons", "plugin.video.sxtream", "resources")
sys.path.insert(0, _RES)

from lib import xtream, textutil  # noqa: E402


class RedactTest(unittest.TestCase):
    def test_masks_password(self):
        self.assertEqual(xtream.redact("erro senha=segredo123", "segredo123"),
                         "erro senha=***")

    def test_ignores_short_secret(self):
        self.assertEqual(xtream.redact("x", "a"), "x")


class NormalizeServerTest(unittest.TestCase):
    def test_adds_scheme_and_strips_slash(self):
        self.assertEqual(xtream.normalize_server("host:8080/"), "http://host:8080")

    def test_keeps_https(self):
        self.assertEqual(xtream.normalize_server("https://x.com/"), "https://x.com")

    def test_empty(self):
        self.assertEqual(xtream.normalize_server("  "), "")


class AccountTest(unittest.TestCase):
    def test_all_servers_dedups(self):
        acc = xtream.Account("http://a", "u", "p",
                             backup_servers=["http://a/", "b"])
        self.assertEqual(acc.all_servers(), ["http://a", "http://b"])

    def test_default_user_agent(self):
        acc = xtream.Account("http://a", "u", "p", user_agent="  ")
        self.assertEqual(acc.effective_user_agent, xtream.DEFAULT_USER_AGENT)


class UrlTest(unittest.TestCase):
    def setUp(self):
        self.client = xtream.XtreamClient(
            xtream.Account("http://srv:80", "jo ao", "p@ss"))

    def test_live_url_ts(self):
        self.assertEqual(self.client.live_url("12", "ts"),
                         "http://srv:80/live/jo%20ao/p%40ss/12.ts")

    def test_live_url_hls(self):
        self.assertTrue(self.client.live_url("12", "m3u8").endswith("12.m3u8"))

    def test_movie_url_default_ext(self):
        self.assertTrue(self.client.movie_url("9", "").endswith("9.mp4"))

    def test_episode_url(self):
        self.assertTrue(self.client.episode_url("5", "mkv").endswith("5.mkv"))


class ParseTest(unittest.TestCase):
    def test_parse_auth_ok(self):
        data = {"user_info": {"auth": 1, "status": "Active", "exp_date": "1700000000",
                              "active_cons": "1", "max_connections": "2",
                              "allowed_output_formats": ["ts", "m3u8"]}}
        info = xtream._parse_auth(data)
        self.assertIsNotNone(info)
        self.assertEqual(info.max_connections, 2)
        self.assertEqual(info.expires_epoch, 1700000000)

    def test_parse_auth_denied(self):
        self.assertIsNone(xtream._parse_auth({"user_info": {"auth": 0}}))

    def test_parse_auth_not_dict(self):
        self.assertIsNone(xtream._parse_auth("nope"))

    def test_parse_live_item(self):
        item = xtream._parse_item(
            {"stream_id": 7, "name": "Canal", "stream_icon": "http://i/a.png",
             "epg_channel_id": "e1"}, "live")
        self.assertEqual(item.stream_id, "7")
        self.assertEqual(item.icon, "http://i/a.png")

    def test_parse_series_item(self):
        item = xtream._parse_item({"series_id": 3, "name": "Serie"}, "series")
        self.assertEqual(item.stream_id, "3")

    def test_parse_item_missing_name(self):
        self.assertIsNone(xtream._parse_item({"stream_id": 1}, "live"))


class FetchTest(unittest.TestCase):
    """Failover e tratamento de erros, com HTTP simulado."""

    def setUp(self):
        self._orig = xtream._http_get

    def tearDown(self):
        xtream._http_get = self._orig

    def test_failover_to_backup(self):
        calls = []

        def fake(url, ua):
            calls.append(url)
            if "primario" in url:
                raise OSError("timeout")
            return '{"user_info": {"auth": 1, "status": "Active"}}'

        xtream._http_get = fake
        client = xtream.XtreamClient(xtream.Account(
            "http://primario", "u", "p", backup_servers=["http://reserva"]))
        info = client.login()
        self.assertEqual(info.status, "Active")
        self.assertEqual(len(calls), 2)
        self.assertIn("reserva", calls[1])

    def test_require_json_rejects_html(self):
        xtream._http_get = lambda url, ua: "<html>manutencao</html>"
        client = xtream.XtreamClient(xtream.Account("http://a", "u", "p"))
        with self.assertRaises(xtream.XtreamError) as ctx:
            client.categories("live")
        self.assertEqual(ctx.exception.kind, "parse")

    def test_categories_parse(self):
        xtream._http_get = lambda url, ua: (
            '[{"category_id":"1","category_name":"Abertos"},'
            '{"category_id":"2","category_name":"Esportes"}]')
        client = xtream.XtreamClient(xtream.Account("http://a", "u", "p"))
        cats = client.categories("live")
        self.assertEqual([c.name for c in cats], ["Abertos", "Esportes"])


class TextUtilTest(unittest.TestCase):
    def test_quality_tag(self):
        self.assertEqual(textutil.quality_tag("SBT Full HD"), "FULL HD")
        self.assertEqual(textutil.quality_tag("HBO 4K"), "4K")
        self.assertIsNone(textutil.quality_tag("Globo"))

    def test_base_category_name(self):
        self.assertEqual(textutil.base_category_name("Canais | SBT H265"), "SBT")
        self.assertEqual(textutil.base_category_name("SBT Full HD"), "SBT")

    def test_is_adult(self):
        self.assertTrue(textutil.is_adult("Canal XXX"))
        self.assertFalse(textutil.is_adult("Jornal Nacional"))

    def test_clean_name(self):
        self.assertEqual(textutil.clean_name("  A   B |"), "A B")


if __name__ == "__main__":
    unittest.main(verbosity=2)
