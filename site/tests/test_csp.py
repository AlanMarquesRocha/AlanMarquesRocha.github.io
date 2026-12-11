"""Testes da verificação de CSP das páginas geradas (site/seguranca.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build  # noqa: E402
import seguranca  # noqa: E402

CSP_OK = "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'"


def pagina(corpo="", cabeca="", csp=CSP_OK):
    meta = f'<meta http-equiv="Content-Security-Policy" content="{csp}">' if csp is not None else ""
    return f'<!DOCTYPE html><html><head><meta charset="utf-8">{meta}{cabeca}</head><body>{corpo}</body></html>'


class TestCSP(unittest.TestCase):
    def test_pagina_correta(self):
        self.assertEqual(seguranca.verificar_csp_html(pagina(
            '<a href="x/index.html">x</a><script src="static/site.js" defer></script>',
            '<link rel="stylesheet" href="static/site.css"><script src="static/tema.js"></script>')), [])

    def test_sem_csp(self):
        self.assertIn("sem meta Content-Security-Policy", seguranca.verificar_csp_html(pagina(csp=None)))

    def test_recurso_antes_da_csp(self):
        html_ = '<html><head><link rel="stylesheet" href="a.css">' \
                f'<meta http-equiv="Content-Security-Policy" content="{CSP_OK}"></head></html>'
        self.assertIn("recurso carregado antes da CSP", seguranca.verificar_csp_html(html_))

    def test_script_embutido(self):
        self.assertIn("script embutido", seguranca.verificar_csp_html(pagina("<script>alert(1)</script>")))

    def test_evento_estilo_e_javascript(self):
        p = seguranca.verificar_csp_html(pagina(
            '<img src="a.png" onerror="x()"><p style="color:red">t</p><a href=" JavaScript:x()">a</a><style>p{}</style>'))
        self.assertIn("evento embutido (onerror)", p)
        self.assertIn("atributo style embutido", p)
        self.assertIn("URL javascript: em href", p)
        self.assertIn("bloco <style> embutido", p)

    def test_script_de_outra_origem(self):
        self.assertIn("script de outra origem",
                      seguranca.verificar_csp_html(pagina('<script src="https://cdn.exemplo.org/x.js"></script>')))
        self.assertIn("script de outra origem",
                      seguranca.verificar_csp_html(pagina('<script src="//cdn.exemplo.org/x.js"></script>')))

    def test_politica_permissiva(self):
        for ruim in ("script-src 'self' 'unsafe-inline'", "script-src *", "script-src 'unsafe-eval'"):
            p = seguranca.verificar_csp_html(pagina(csp=f"{ruim}; object-src 'none'; base-uri 'none'"))
            self.assertIn("script-src permissivo demais", p, ruim)

    def test_diretivas_obrigatorias(self):
        p = seguranca.verificar_csp_html(pagina(csp="script-src 'self'"))
        self.assertIn("CSP sem object-src 'none'", p)
        self.assertIn("CSP sem base-uri 'none'", p)

    def test_politicas_do_site_passam(self):
        for csp in (build.CSP, build.CSP_REDIRECIONAMENTO):
            self.assertEqual(seguranca.verificar_csp_html(pagina(csp=csp)), [], csp)
        self.assertNotIn("unsafe", build.CSP)


if __name__ == "__main__":
    unittest.main()
