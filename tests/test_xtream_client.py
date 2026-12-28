"""Cliente Xtream: normalização de host e montagem de URLs (sem rede)."""

import unittest

import conftest_paths  # noqa: F401
from sxtream.providers.xtream.client import XtreamClient


class TestXtreamClient(unittest.TestCase):
    def _cli(self, host="painel.exemplo:8080"):
        return XtreamClient(host, "usuario", "senha")

    def test_normaliza_host_sem_esquema(self):
        c = self._cli("painel.exemplo:8080/")
        self.assertEqual(c.host, "http://painel.exemplo:8080")

    def test_preserva_https(self):
        c = self._cli("https://painel.exemplo")
        self.assertEqual(c.host, "https://painel.exemplo")

    def test_is_configured(self):
        self.assertTrue(self._cli().is_configured)
        self.assertFalse(XtreamClient("", "", "").is_configured)

    def test_stream_url_live_padrao_ts(self):
        url = self._cli().stream_url("live", "55")
        self.assertEqual(url, "http://painel.exemplo:8080/live/usuario/senha/55.ts")

    def test_stream_url_com_simbolos_na_senha(self):
        url = XtreamClient("http://painel.exemplo", "a/b", "s#1?").stream_url("live", "5")
        self.assertEqual(url, "http://painel.exemplo/live/a%2Fb/s%231%3F/5.ts")

    def test_stream_url_vod_mp4(self):
        url = self._cli().stream_url("vod", "900", "mkv")
        self.assertEqual(url, "http://painel.exemplo:8080/movie/usuario/senha/900.mkv")

    def test_xmltv_url(self):
        url = self._cli().xmltv_url()
        self.assertIn("/xmltv.php?", url)
        self.assertIn("username=usuario", url)

    def test_request_sem_config_levanta(self):
        with self.assertRaises(ValueError):
            XtreamClient("", "", "").request("get_live_categories")


if __name__ == "__main__":
    unittest.main()
