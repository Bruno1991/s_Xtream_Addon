"""TLS do HttpClient: fallback tolerante é escopado e só para erro de certificado."""

import ssl
import unittest

import conftest_paths  # noqa: F401
from sxtream.infrastructure.http import HttpClient


class TestHttpTls(unittest.TestCase):
    def test_default_e_estrito_sem_opener_tolerante(self):
        # Padrão (ex.: Claro TV+): NUNCA cai para TLS sem verificação.
        client = HttpClient()
        self.assertFalse(client.allow_insecure_fallback)
        self.assertIsNone(client._tolerant_opener)

    def test_fallback_so_quando_permitido(self):
        # Só o cliente do painel Xtream habilita o opener tolerante.
        client = HttpClient(allow_insecure_fallback=True)
        self.assertIsNotNone(client._tolerant_opener)

    def test_is_cert_error_so_para_falha_de_certificado(self):
        cert_err = ssl.SSLCertVerificationError("bad cert")
        other_ssl = ssl.SSLError("handshake failure")
        self.assertTrue(HttpClient._is_cert_error(cert_err))
        self.assertFalse(HttpClient._is_cert_error(other_ssl))
        # Erro embrulhado em URLError (como o urllib entrega).
        from urllib.error import URLError

        self.assertTrue(HttpClient._is_cert_error(URLError(cert_err)))
        self.assertFalse(HttpClient._is_cert_error(URLError(other_ssl)))


if __name__ == "__main__":
    unittest.main()
