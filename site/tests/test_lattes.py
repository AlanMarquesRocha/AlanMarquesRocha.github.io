"""Testes da leitura do XML do Lattes (site/lattes.py), com arquivos sintéticos."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lattes  # noqa: E402


class TestLerXML(unittest.TestCase):
    def ler(self, conteudo: bytes):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cv.xml"
            p.write_bytes(conteudo)
            return lattes.ler_xml(p)

    def test_xml_valido(self):
        raiz = self.ler(b'<?xml version="1.0" encoding="ISO-8859-1"?><CURRICULO-VITAE><DADOS-GERAIS/></CURRICULO-VITAE>')
        self.assertEqual(raiz.tag, "CURRICULO-VITAE")

    def test_recusa_entidades(self):
        bomba = (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;">]>'
                 b'<CURRICULO-VITAE>&b;</CURRICULO-VITAE>')
        with self.assertRaises(SystemExit):
            self.ler(bomba)

    def test_recusa_outra_raiz(self):
        with self.assertRaises(SystemExit):
            self.ler(b"<outro/>")


if __name__ == "__main__":
    unittest.main()
