"""Testes das regras de segurança (site/seguranca.py), só com dados sintéticos.

Valores que imitam segredos e documentos são montados em tempo de execução, para que o próprio
arquivo de teste não contenha nada que pareça uma credencial real.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import seguranca  # noqa: E402


def cpf_sintetico(base9: str) -> str:
    """Completa 9 dígitos com os verificadores corretos e formata (CPF fictício, válido só na conta)."""
    nums = [int(d) for d in base9]
    for n in (9, 10):
        soma = sum(nums[i] * (n + 1 - i) for i in range(n))
        nums.append((soma * 10) % 11 % 10)
    d = "".join(map(str, nums))
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"


def pdf_com_texto(texto: str) -> bytes:
    """PDF mínimo, de uma página, com o texto informado (para testar a leitura de PDFs)."""
    conteudo = f"BT /F1 12 Tf 72 720 Td ({texto}) Tj ET".encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(conteudo)).encode() + b" >>\nstream\n" + conteudo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    saida, posicoes = bytearray(b"%PDF-1.4\n"), []
    for i, obj in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    saida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posicoes)
    saida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(saida)


AULA = "2026.2/RUS0000-disciplina-teste/aulas/RUS0000_TESTE_aula-01"


class TestSegredos(unittest.TestCase):
    def test_tokens_e_chaves_sao_detectados(self):
        exemplos = {
            "token do GitHub": "gh" + "p_" + "A1b2C3d4" * 5,
            "chave da AWS": "AK" + "IA" + "ABCDEFGHIJKLMNOP",
            "chave privada": "-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n",
            "chave do Google": "AI" + "za" + "x" * 35,
        }
        for tipo, valor in exemplos.items():
            with self.subTest(tipo=tipo):
                problemas = seguranca.verificar_arquivo("site/config.yml", f"token: {valor}\n".encode())
                self.assertTrue(any(tipo in p for p in problemas), problemas)

    def test_relatorio_nao_exibe_o_valor(self):
        valor = "gh" + "p_" + "Z9y8X7w6" * 5
        problemas = seguranca.verificar_arquivo("README.md", valor.encode())
        self.assertTrue(problemas)
        self.assertFalse(any(valor in p for p in problemas))

    def test_chave_publica_do_formulario_nao_e_segredo(self):
        texto = 'contato:\n  chave: "00000000-1111-2222-3333-444444444444"\n'
        self.assertEqual(seguranca.verificar_arquivo("site/config.yml", texto.encode()), [])


class TestDadosPessoais(unittest.TestCase):
    def test_cpf_valido_em_texto_e_bloqueado(self):
        texto = f"Aluno fictício, CPF {cpf_sintetico('123456789')}"
        problemas = seguranca.verificar_arquivo(AULA + ".md", texto.encode())
        self.assertIn("possível CPF", problemas)

    def test_numero_com_formato_de_cpf_mas_invalido_passa(self):
        texto = "Código 123.456.789-00 no exemplo"  # dígitos verificadores errados
        self.assertEqual(seguranca.verificar_arquivo(AULA + ".md", texto.encode()), [])

    def test_matricula_e_email_de_aluno(self):
        texto = "Matrícula: 512345 — contato: fulano.teste@alu.ufc.br"
        problemas = seguranca.verificar_arquivo(AULA + ".txt", texto.encode())
        self.assertIn("possível matrícula de estudante", problemas)
        self.assertIn("possível e-mail institucional de estudante", problemas)

    def test_palavra_matricula_sem_numero_passa(self):
        texto = "Campo de matrícula: ______ (preencher)"
        self.assertEqual(seguranca.verificar_arquivo(AULA + ".txt", texto.encode()), [])

    def test_pdf_com_dados_pessoais_e_bloqueado(self):
        pdf = pdf_com_texto(f"Lista de presenca - CPF {cpf_sintetico('987654321')} - Matricula 498765")
        problemas = seguranca.verificar_arquivo(AULA + ".pdf", pdf)
        self.assertIn("possível CPF", problemas)
        self.assertIn("possível matrícula de estudante", problemas)

    def test_pdf_didatico_passa(self):
        pdf = pdf_com_texto("Unidade 1 - Introducao ao Aprendizado de Maquina: conceitos, tipos e etapas")
        self.assertEqual(seguranca.verificar_arquivo(AULA + ".pdf", pdf), [])

    def test_pdf_sem_texto_pede_revisao(self):
        problemas = seguranca.verificar_arquivo(AULA + ".pdf", pdf_com_texto(""))
        self.assertTrue(any("sem texto" in p for p in problemas), problemas)

    def test_pdf_ilegivel_pede_revisao(self):
        problemas = seguranca.verificar_arquivo(AULA + ".pdf", b"%PDF-1.4 arquivo corrompido")
        self.assertTrue(any("ilegível" in p for p in problemas), problemas)


class TestArquivos(unittest.TestCase):
    def test_tipo_nao_permitido_no_conteudo_publico(self):
        problemas = seguranca.verificar_arquivo(AULA + ".exe", b"MZ")
        self.assertTrue(any("tipo de arquivo" in p for p in problemas))

    def test_tipo_permitido_passa(self):
        self.assertEqual(seguranca.verificar_arquivo(AULA + ".py", b"print('ok')\n"), [])

    def test_link_simbolico_e_bloqueado(self):
        self.assertEqual(seguranca.verificar_arquivo(AULA + ".pdf", b"", modo_git="120000"),
                         ["link simbólico não é permitido"])

    def test_arquivo_grande_demais(self):
        grande = b"0" * (seguranca.TAMANHO_MAXIMO + 1)
        problemas = seguranca.verificar_arquivo("2026.2/x/aulas/video.png", grande)
        self.assertTrue(any("maior que" in p for p in problemas))

    def test_svg_ativo_e_bloqueado(self):
        for svg in ['<svg><script>alert(1)</script></svg>', '<svg onload="x()"></svg>',
                    '<svg><image href="https://exemplo.invalido/a.png"/></svg>']:
            with self.subTest(svg=svg):
                problemas = seguranca.verificar_arquivo("assets/logo.svg", svg.encode())
                self.assertIn("SVG com script, evento ou referência externa", problemas)

    def test_svg_estatico_passa(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M0 0h24v24H0z"/></svg>'
        self.assertEqual(seguranca.verificar_arquivo("assets/logo.svg", svg.encode()), [])


class TestSanitizacao(unittest.TestCase):
    def test_remove_conteudo_ativo(self):
        sujo = ('<p onclick="x()">texto</p><script>alert(1)</script>'
                '<a href="javascript:alert(1)">link</a><img src="x.png" onerror="y()">'
                '<iframe src="https://exemplo.invalido"></iframe><p style="color:red">estilo</p>')
        limpo = seguranca.sanitizar_html(sujo)
        for proibido in ("onclick", "<script", "javascript:", "onerror", "<iframe", "style="):
            with self.subTest(proibido=proibido):
                self.assertNotIn(proibido, limpo)
        self.assertIn("texto", limpo)

    def test_preserva_markdown_academico(self):
        html = ('<h2>Arquivos</h2><table><thead><tr><th align="left">Arquivo</th></tr></thead>'
                '<tbody><tr><td><code>main.py</code></td></tr></tbody></table>'
                '<pre><code>pip install -r requirements.txt</code></pre>'
                '<p><a href="{{RAIZ}}2026.2/a.pdf">especificação</a> e '
                '<a href="https://github.com/exemplo">GitHub</a></p><img src="{{RAIZ}}img/a.png" alt="figura">')
        limpo = seguranca.sanitizar_html(html)
        for esperado in ("<table>", '<th align="left">', "<code>main.py</code>", "<pre><code>",
                         'href="{{RAIZ}}2026.2/a.pdf"', 'href="https://github.com/exemplo"',
                         'src="{{RAIZ}}img/a.png"', 'rel="noopener noreferrer"'):
            with self.subTest(esperado=esperado):
                self.assertIn(esperado, limpo)

    def test_esquemas_de_url(self):
        self.assertTrue(seguranca.url_externa_permitida("https://ufc.br"))
        self.assertTrue(seguranca.url_externa_permitida("mailto:a@b.c"))
        for ruim in ("javascript:alert(1)", "data:text/html,x", "vbscript:x", "file:///etc/passwd"):
            with self.subTest(url=ruim):
                self.assertFalse(seguranca.url_externa_permitida(ruim))


if __name__ == "__main__":
    unittest.main()
