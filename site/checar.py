#!/usr/bin/env python3
"""Verificações do pipeline do site.

  python site/checar.py repo          regras de publicação do repositório
  python site/checar.py links _site [--base /subpasta]
                                      links internos do site gerado
  python site/checar.py csp _site     política de segurança de conteúdo (CSP) em todas as páginas

"repo" falha se algum arquivo versionado não puder ser publicado:
  - pelo NOME: resoluções de listas, protocolos de avaliação, relação de equipes,
    notas/frequências, planilhas de dados, ementas e o XML bruto do Lattes;
  - pelo CONTEÚDO (site/seguranca.py): segredos, CPF válido, matrícula com número,
    e-mail de estudante, tipo de arquivo não permitido, arquivo grande demais,
    link simbólico e SVG com conteúdo ativo.
Também confere se o lattes.json só tem os campos públicos esperados.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import seguranca  # noqa: E402

# padrão (regex, sem diferenciar maiúsculas) -> motivo
PROIBIDOS = {
    r"resolu[cç][aã]o": "resolução de lista não é publicada",
    r"protocolo": "protocolo de avaliação não é publicado",
    r"(rela[cç][aã]o|lista)[-_ ]?(de[-_ ])?equipes|equipes?\.pdf$": "relação de equipes/alunos",
    r"ordem[-_ ]de[-_ ]apresenta": "ordem de apresentação (nomes de alunos)",
    r"(^|/)notas?([-_/.]|$)|frequ[eê]ncia|di[aá]rio[-_ ]de[-_ ]classe": "notas ou frequências",
    r"ementa": "ementas não são publicadas",
    r"\.(csv|xlsx?|ods)$": "planilhas/dados não são publicados",
    r"curriculo.*\.(xml|zip)$|lattes.*\.(xml|zip)$": "XML do Lattes contém dados pessoais",
}
CAMPOS_LATTES = {"gerado_em", "atualizado_no_lattes", "id_lattes", "url_lattes", "orcid", "nome",
                 "nomes_em_citacoes", "resumo", "resumo_en", "formacao", "areas", "atuacao",
                 "projetos", "publicacoes"}
# exceções explícitas (caminhos exatos), se um dia forem necessárias
PERMITIDOS: set[str] = set()


def checar_repo() -> int:
    saida = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-s", "-z"], check=True,
                           capture_output=True, text=True).stdout.split("\0")
    modos = {}
    for linha in filter(None, saida):
        meta, caminho = linha.split("\t", 1)
        modos[caminho] = meta.split()[0]
    arquivos = list(modos) + [""]
    erros = []
    # conteúdo de todos os arquivos versionados (inclusive site/ e .github/)
    for a, modo in modos.items():
        alvo = RAIZ / a
        dados = b"" if modo == "120000" or not alvo.is_file() else alvo.read_bytes()
        for problema in seguranca.verificar_arquivo(a, dados, modo):
            erros.append(f"{a}: {problema}")
    for a in filter(None, arquivos):
        if a in PERMITIDOS or a.startswith((".github/", "site/")) and not a.startswith("site/dados/"):
            continue
        for padrao, motivo in PROIBIDOS.items():
            if re.search(padrao, a, re.I):
                erros.append(f"{a}: {motivo}")
                break

    lattes = RAIZ / "site" / "dados" / "lattes.json"
    if lattes.exists():
        dados = json.loads(lattes.read_text(encoding="utf-8"))
        extras = set(dados) - CAMPOS_LATTES
        if extras:
            erros.append(f"site/dados/lattes.json tem campos inesperados: {sorted(extras)}")
        texto = lattes.read_text(encoding="utf-8")
        if re.search(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", texto):
            erros.append("site/dados/lattes.json parece conter um CPF")

    for e in erros:
        print(f"::error::{e}" if _actions() else f"ERRO: {e}")
    print(f"Regras do repositório: {len(arquivos) - 1} arquivos verificados, {len(erros)} problema(s).")
    return 1 if erros else 0


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            self.ids.add(d["id"])
        for attr in ("href", "src"):
            if d.get(attr):
                self.links.append(d[attr])


def checar_links(pasta: Path, base: str = "") -> int:
    host = ""
    m = re.match(r"(https?://[^/]+)(/.*)?$", base)
    if m:  # --base https://usuario.github.io/repositorio
        host, base = m.group(1), (m.group(2) or "").rstrip("/")
    if not pasta.is_dir():
        print(f"ERRO: pasta {pasta} não existe (rode site/build.py antes)")
        return 1
    paginas = {}
    for html_ in pasta.rglob("*.html"):
        p = _Links()
        p.feed(html_.read_text(encoding="utf-8"))
        paginas[html_] = p

    erros = []
    total = 0
    for origem, p in paginas.items():
        for link in p.links:
            if host and link.startswith(host + "/"):
                link = link[len(host):]  # link absoluto para o próprio site
            partes = urlsplit(link)
            if partes.scheme or link.startswith(("//", "mailto:")):
                continue
            total += 1
            if origem.name == "404.html":
                continue  # a 404 usa URLs absolutas do site
            if not partes.path:  # âncora na mesma página
                if partes.fragment and partes.fragment not in p.ids:
                    erros.append(f"{origem.relative_to(pasta)}: âncora #{partes.fragment} inexistente")
                continue
            caminho = unquote(partes.path)
            if caminho.startswith("/"):
                if base and (caminho == base or caminho.startswith(base.rstrip("/") + "/")):
                    caminho = caminho[len(base.rstrip("/")):].lstrip("/")
                    alvo = (pasta / caminho).resolve()
                else:
                    erros.append(f"{origem.relative_to(pasta)}: {link} (caminho absoluto fora de {base or '/'})")
                    continue
            else:
                alvo = (origem.parent / caminho).resolve()
            if alvo.is_dir():
                alvo = alvo / "index.html"
            if not alvo.exists():
                erros.append(f"{origem.relative_to(pasta)}: {link}")
            elif partes.fragment and alvo in paginas and partes.fragment not in paginas[alvo].ids:
                erros.append(f"{origem.relative_to(pasta)}: âncora {link} inexistente")
            elif pasta.resolve() not in alvo.parents and alvo != pasta.resolve():
                erros.append(f"{origem.relative_to(pasta)}: {link} aponta para fora do site")

    for e in erros:
        print(f"::error::link quebrado — {e}" if _actions() else f"ERRO: link quebrado — {e}")
    print(f"Links: {len(paginas)} páginas, {total} links internos, {len(erros)} quebrado(s).")
    return 1 if erros else 0


def checar_csp(pasta: Path) -> int:
    """Toda página gerada precisa da CSP antes de qualquer recurso e não pode ter script/estilo embutido."""
    if not pasta.is_dir():
        print(f"ERRO: pasta {pasta} não existe (rode site/build.py antes)")
        return 1
    paginas = sorted(pasta.rglob("*.html"))
    erros = []
    for html_ in paginas:
        for problema in seguranca.verificar_csp_html(html_.read_text(encoding="utf-8")):
            erros.append(f"{html_.relative_to(pasta)}: {problema}")
    for e in erros:
        print(f"::error::CSP — {e}" if _actions() else f"ERRO: CSP — {e}")
    print(f"CSP: {len(paginas)} páginas verificadas, {len(erros)} problema(s).")
    return 1 if erros else 0


def _actions() -> bool:
    import os
    return "GITHUB_ACTIONS" in os.environ


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "repo":
        return checar_repo()
    if len(sys.argv) >= 2 and sys.argv[1] == "links":
        args = sys.argv[2:]
        base = ""
        if "--base" in args:
            i = args.index("--base")
            base = args[i + 1]
            args = args[:i] + args[i + 2:]
        return checar_links(Path(args[0] if args else RAIZ / "_site"), base)
    if len(sys.argv) >= 2 and sys.argv[1] == "csp":
        return checar_csp(Path(sys.argv[2] if len(sys.argv) > 2 else RAIZ / "_site"))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
