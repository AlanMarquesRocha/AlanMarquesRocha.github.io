"""Testes do manifesto de publicação, do gate do artefato, dos ZIPs, das exceções e dos hooks.

Todos os dados são sintéticos (CPF gerado na hora, segredos montados por concatenação).
"""

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import checar  # noqa: E402
import publicacao  # noqa: E402
import seguranca  # noqa: E402
from test_seguranca import cpf_sintetico, pdf_com_texto  # noqa: E402

CSP = "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'"
PAGINA = f'<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{CSP}"></head><body>ok</body></html>'
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def manifesto_texto(arquivos: dict[str, bytes]) -> str:
    return publicacao.gerar(arquivos)


class TestManifesto(unittest.TestCase):
    def test_aprovado_e_alterado(self):
        m = publicacao.Manifesto.carregar(manifesto_texto({"2026.2/X/aula.pdf": b"%PDF-a"}))
        self.assertIsNone(m.problema("2026.2/X/aula.pdf", b"%PDF-a"))
        self.assertEqual(m.problema("2026.2/X/aula.pdf", b"%PDF-b"), "conteúdo diferente do aprovado")
        self.assertEqual(m.problema("2026.2/X/novo.pdf", b"%PDF-a"), "arquivo não aprovado para publicação")

    def test_destinos(self):
        m = publicacao.Manifesto.carregar(manifesto_texto({
            "2026.2/X/aula.pdf": b"a", "2026.2/X/README.md": b"b", "assets/logo.png": b"c",
            "site/static/site.css": b"d", "site/projetos/p/img.png": b"e"}))
        self.assertEqual(set(m.destinos()), {"2026.2/X/aula.pdf", "static/logo.png", "static/site.css",
                                             "projetos/p/img.png"})

    def test_entradas_invalidas(self):
        h = "0" * 64
        for ruim in (f"material:\n  ../segredo.pdf: {h}\n", f"material:\n  /etc/x.pdf: {h}\n",
                     f"material:\n  site/build.py: {h}\n", f"material:\n  2026.2/a.pdf: xyz\n",
                     f"outra_secao:\n  2026.2/a.pdf: {h}\n",
                     f"assets:\n  assets/a.png: {h}\nestatico:\n  site/static/a.png: {h}\n"):  # colisão de destino
            with self.assertRaises(SystemExit, msg=ruim):
                publicacao.Manifesto.carregar(ruim)


def zip_com(membros: list[tuple[str, bytes]], symlink: str | None = None, cifrado: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dados in membros:
            info = zipfile.ZipInfo(nome)
            if nome == symlink:
                info.external_attr = (0o120777 << 16)
            z.writestr(info, dados, compress_type=zipfile.ZIP_DEFLATED)
    saida = bytearray(buf.getvalue())
    if cifrado:  # marca o bit "criptografado" no cabeçalho local e no diretório central
        for assinatura, deslocamento in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            i = saida.find(assinatura)
            saida[i + deslocamento] |= 0x1
    return bytes(saida)


class TestZip(unittest.TestCase):
    def setUp(self):
        self.ok = publicacao.sha256(b"print('ola')\n")

    def test_zip_valido(self):
        self.assertEqual(checar.problemas_zip(zip_com([("proj/main.py", b"print('ola')\n")]), {self.ok}), [])

    def test_zip_negativos(self):
        casos = {
            "caminho inseguro": zip_com([("../fora.py", b"print('ola')\n")]),
            "caminho absoluto": zip_com([("/abs.py", b"print('ola')\n")]),
            "não aprovado": zip_com([("proj/extra.py", b"x = 1\n")]),
            "link simbólico": zip_com([("proj/link", b"/etc/passwd")], symlink="proj/link"),
            "senha": zip_com([("proj/main.py", b"print('ola')\n")], cifrado="proj/main.py"),
            "repetido": zip_com([("proj/main.py", b"print('ola')\n"), ("proj/main.py", b"print('ola')\n")]),
            "expansão": zip_com([("proj/grande.txt", b"0" * 5_000_000)]),
        }
        for nome, dados in casos.items():
            with self.subTest(nome):
                self.assertTrue(checar.problemas_zip(dados, {self.ok, publicacao.sha256(b"0" * 5_000_000)}), nome)

    def test_zip_corrompido(self):
        self.assertEqual(checar.problemas_zip(b"PK\x03\x04lixo", {self.ok}), ["ZIP ilegível"])


class TestArtefato(unittest.TestCase):
    """Monta um _site sintético e um manifesto temporário."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.site = self.tmp / "_site"
        (self.site / "static").mkdir(parents=True)
        (self.site / "2026.2/X").mkdir(parents=True)
        (self.site / "codigos").mkdir()
        self.pdf = pdf_com_texto("Material didatico de exemplo com texto suficiente para leitura.")
        arquivos = {"2026.2/X/aula.pdf": self.pdf, "site/static/logo.png": PNG,
                    "2026.2/X/proj/main.py": b"print('ola')\n"}
        (self.site / "2026.2/X/aula.pdf").write_bytes(self.pdf)
        (self.site / "2026.2/X/proj").mkdir()
        (self.site / "2026.2/X/proj/main.py").write_bytes(b"print('ola')\n")
        (self.site / "static/logo.png").write_bytes(PNG)
        (self.site / "index.html").write_text(PAGINA, encoding="utf-8")
        (self.site / "codigos/proj.zip").write_bytes(zip_com([("proj/main.py", b"print('ola')\n")]))
        self.manifesto = self.tmp / "publicacao.yml"
        self.manifesto.write_text(manifesto_texto(arquivos), encoding="utf-8")
        self.p = mock.patch.object(publicacao, "ARQUIVO", self.manifesto)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        shutil.rmtree(self.tmp)

    def rodar(self) -> int:
        with mock.patch("sys.stdout", new=io.StringIO()):
            return checar.checar_artefato(self.site)

    def test_artefato_valido(self):
        self.assertEqual(self.rodar(), 0)

    def test_arquivo_extra(self):
        (self.site / "static/intruso.js").write_text("alert(1)")
        self.assertEqual(self.rodar(), 1)

    def test_aprovado_ausente(self):
        (self.site / "static/logo.png").unlink()
        self.assertEqual(self.rodar(), 1)

    def test_conteudo_trocado(self):
        (self.site / "2026.2/X/aula.pdf").write_bytes(pdf_com_texto("Outro conteudo que nao foi aprovado para publicar."))
        self.assertEqual(self.rodar(), 1)

    def test_link_simbolico(self):
        os.symlink("/etc/hostname", self.site / "static/link.txt")
        self.assertEqual(self.rodar(), 1)

    def test_pagina_sem_csp(self):
        (self.site / "sobre").mkdir()
        (self.site / "sobre/index.html").write_text("<html><body><script>x()</script></body></html>")
        self.assertEqual(self.rodar(), 1)

    def test_pagina_com_dado_pessoal(self):
        (self.site / "index.html").write_text(PAGINA.replace("ok", f"CPF {cpf_sintetico('529982247')}"))
        self.assertEqual(self.rodar(), 1)

    def test_zip_com_item_nao_aprovado(self):
        (self.site / "codigos/proj.zip").write_bytes(zip_com([("proj/main.py", b"print('ola')\n"),
                                                               ("proj/notas.txt", b"x")]))
        self.assertEqual(self.rodar(), 1)


class TestExcecoes(unittest.TestCase):
    def excecao(self, dados: bytes, **mudar) -> list[dict]:
        e = {"caminho": "2026.2/X/a.pdf", "sha256": publicacao.sha256(dados), "regra": "PDF com 1 página",
             "motivo": "diagrama didático revisado visualmente", "responsavel": "Responsável",
             "revisado_em": date.today(), "validade": date.today() + timedelta(days=30)}
        e.update(mudar)
        return [e]

    def test_aplica_so_na_versao_e_regra(self):
        dados, problemas = b"v1", ["PDF com 1 página(s) só com imagem", "possível CPF"]
        self.assertEqual(checar.aplicar_excecoes("2026.2/X/a.pdf", dados, problemas, self.excecao(dados)),
                         ["possível CPF"])
        self.assertEqual(checar.aplicar_excecoes("2026.2/X/a.pdf", b"v2", problemas, self.excecao(dados)), problemas)
        vencida = self.excecao(dados, validade=date.today() - timedelta(days=1))
        self.assertEqual(checar.aplicar_excecoes("2026.2/X/a.pdf", dados, problemas, vencida), problemas)

    def test_excecao_malformada_falha(self):
        for ruim in ("- caminho: x\n", "{}", f"- caminho: a\n  sha256: {'0' * 64}\n  regra: r\n  motivo: curto\n"
                     "  responsavel: r\n  revisado_em: 2026-01-01\n  validade: 2027-01-01\n"):
            with self.assertRaises(SystemExit, msg=ruim):
                checar.carregar_excecoes(ruim)

    def test_arquivo_do_repositorio_e_valido(self):
        self.assertIsInstance(checar.carregar_excecoes(), list)


class TestConteudoAmpliado(unittest.TestCase):
    def test_cpf_sem_pontuacao_com_contexto(self):
        cpf = cpf_sintetico("529982247").replace(".", "").replace("-", "")
        self.assertIn("CPF", seguranca.dados_pessoais_em(f"CPF: {cpf}"))
        self.assertNotIn("CPF", seguranca.dados_pessoais_em(f"Processo {cpf}"))  # sem contexto, não acusa

    def test_texto_grande_e_lido_por_inteiro(self):
        segredo = "gh" + "p_" + "A" * 36
        dados = (b"x" * (3 * 1024 * 1024)) + b"\ntoken=" + segredo.encode()
        self.assertTrue(any("token do GitHub" in p for p in seguranca.verificar_arquivo("site/x.txt", dados)))

    def test_svg(self):
        bom = '<svg xmlns="http://www.w3.org/2000/svg"><defs><marker id="m"><path d="M0 0"/></marker></defs>' \
              '<line x1="0" y1="0" x2="1" y2="1" marker-end="url(#m)"/></svg>'
        self.assertFalse(seguranca.svg_ativo(bom))
        for ruim in ('<svg xmlns="http://www.w3.org/2000/svg"><script>x</script></svg>',
                     '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://exemplo.invalid/a.png"/></svg>',
                     '<svg xmlns="http://www.w3.org/2000/svg"><foreignObject/></svg>',
                     '<!DOCTYPE svg [<!ENTITY a "b">]><svg xmlns="http://www.w3.org/2000/svg"/>',
                     '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(https://exemplo.invalid/x)"/></svg>',
                     '<svg xmlns="http://www.w3.org/2000/svg"><rect',  # malformado
                     '<svg xmlns="http://www.w3.org/2000/svg"><animate attributeName="href"/></svg>'):
            self.assertTrue(seguranca.svg_ativo(ruim), ruim)

    def test_tipo_real(self):
        self.assertIn("conteúdo não corresponde à extensão .png",
                      seguranca.verificar_arquivo("2026.2/x/a.png", b"<html>nao e imagem</html>"))
        self.assertEqual(seguranca.verificar_arquivo("2026.2/x/a.png", PNG), [])

    def test_imagem_com_gps(self):
        exif = b"\xff\xd8\xff\xe1\x00\x20Exif\x00\x00MM\x00\x2a\x00\x00\x00\x08\x00\x01\x88\x25\x00\x04"
        self.assertIn("imagem com localização GPS nos metadados", seguranca.verificar_arquivo("2026.2/x/f.jpg", exif))

    def test_pdf_com_javascript(self):
        pdf = pdf_com_texto("Material com texto suficiente para a leitura do verificador.")
        pdf = pdf.replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /S /JavaScript /JS (app.alert(1)) >>")
        self.assertTrue(any("ativo" in p or "JavaScript" in p for p in seguranca.verificar_arquivo("2026.2/x/a.pdf", pdf)))


class TestLattes(unittest.TestCase):
    def test_campo_aninhado_inesperado(self):
        dados = b'{"nome": "X", "formacao": [{"curso": "C", "cpf_orientador": "1"}]}'
        self.assertTrue(checar.problemas_lattes(dados))

    def test_campo_pessoal(self):
        self.assertTrue(checar.problemas_lattes(b'{"nome": "X", "publicacoes": [{"titulo": "T", "autores": [{"nome": "A", "email": "a"}]}]}'))

    def test_arquivo_real_passa(self):
        real = Path(__file__).resolve().parents[1] / "dados" / "lattes.json"
        if real.exists():
            self.assertEqual(checar.problemas_lattes(real.read_bytes()), [])


class TestHooks(unittest.TestCase):
    """Repositório git temporário (com remoto local) para os modos indice (pre-commit) e envio (pre-push)."""

    def git(self, *a, cwd=None):
        return subprocess.run(["git", *a], cwd=cwd or self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.remoto = self.tmp / "remoto.git"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "teste@example.invalid")
        self.git("config", "user.name", "Teste")
        self.git("config", "commit.gpgsign", "false")
        self.pdf = pdf_com_texto("Material didatico aprovado com texto suficiente para a leitura.")
        (self.repo / "2026.2/X").mkdir(parents=True)
        (self.repo / "site").mkdir()
        (self.repo / "2026.2/X/aula.pdf").write_bytes(self.pdf)
        (self.repo / "site/publicacao.yml").write_text(manifesto_texto({"2026.2/X/aula.pdf": self.pdf}))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        subprocess.run(["git", "init", "-q", "--bare", str(self.remoto)], check=True)
        self.git("remote", "add", "origin", str(self.remoto))
        self.git("push", "-q", "origin", "main")
        self.p = [mock.patch.object(checar, "RAIZ", self.repo),
                  mock.patch.object(checar, "EXCECOES", self.repo / "site/excecoes.yml")]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()
        shutil.rmtree(self.tmp)

    def indice(self) -> int:
        with mock.patch("sys.stdout", new=io.StringIO()):
            return checar.checar_indice()

    def envio(self) -> int:
        with mock.patch("sys.stdout", new=io.StringIO()):
            return checar.checar_envio(self.git("rev-parse", "HEAD"), self.git("rev-parse", "origin/main"))

    def test_commit_legitimo(self):
        (self.repo / "site/notas_de_versao.md").write_text("Ajuste no texto.\n")
        self.git("add", "site/notas_de_versao.md")
        self.assertEqual(self.indice(), 0)

    def test_commit_com_dado_pessoal(self):
        (self.repo / "2026.2/X/lista.txt").write_text(f"Aluno: CPF {cpf_sintetico('529982247')}\n")
        self.git("add", "2026.2/X/lista.txt")
        self.assertEqual(self.indice(), 1)

    def test_indice_diferente_da_pasta(self):
        """O hook olha o que vai no commit: arquivo corrigido só na pasta continua barrado."""
        arq = self.repo / "2026.2/X/lista.txt"
        arq.write_text(f"CPF {cpf_sintetico('111444777')}\n")
        self.git("add", "2026.2/X/lista.txt")
        arq.write_text("conteúdo corrigido, mas não adicionado\n")
        self.assertEqual(self.indice(), 1)

    def test_material_nao_aprovado(self):
        (self.repo / "2026.2/X/nova.pdf").write_bytes(pdf_com_texto("Nova aula ainda nao aprovada no manifesto."))
        self.git("add", "2026.2/X/nova.pdf")
        self.assertEqual(self.indice(), 1)

    def test_envio_com_commit_intermediario_proibido(self):
        segredo = "gh" + "p_" + "B" * 36
        (self.repo / "site/config_local.txt").write_text(f"token={segredo}\n")
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "intermediário com segredo")
        (self.repo / "site/config_local.txt").unlink()
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", "remove o segredo")
        self.assertEqual(self.envio(), 1)

    def test_envio_legitimo(self):
        (self.repo / "site/notas_de_versao.md").write_text("Ajuste.\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "ajuste")
        self.assertEqual(self.envio(), 0)


if __name__ == "__main__":
    unittest.main()
