#!/usr/bin/env python3
"""Verificações do pipeline do site.

  python site/checar.py repo          regras de publicação do repositório
  python site/checar.py links _site [--base /subpasta]
                                      links internos do site gerado
  python site/checar.py csp _site     política de segurança de conteúdo (CSP) em todas as páginas
  python site/checar.py artefato _site
                                      o site gerado contém só páginas geradas e arquivos aprovados
                                      (manifesto), com tipos, ZIPs e conteúdo verificados
  python site/checar.py materiais [--gravar]
                                      arquivos novos/alterados em relação ao manifesto; com --gravar,
                                      registra a aprovação em site/publicacao.yml
  python site/checar.py indice        conteúdo preparado para commit (hook pre-commit)
  python site/checar.py envio <sha-local> <sha-remoto>
                                      commits que serão enviados (hook pre-push)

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
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import publicacao  # noqa: E402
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
# campos permitidos dentro de cada lista do lattes.json (esquema completo, não só o primeiro nível)
CAMPOS_LATTES_ITENS = {
    "formacao": {"nivel", "curso", "instituicao", "inicio", "fim", "situacao", "titulo", "orientador"},
    "atuacao": {"instituicao", "vinculo", "cargo", "inicio", "fim"},
    "projetos": {"nome", "natureza", "situacao", "inicio", "fim", "instituicao", "descricao"},
    "publicacoes": {"tipo", "titulo", "ano", "veiculo", "doi", "url", "idioma", "autores", "editora", "paginas",
                    "isbn", "volume", "numero", "issn", "natureza", "local"},
    "publicacoes.autores": {"nome", "id_cnpq"},
}
CHAVES_PESSOAIS = re.compile(r"cpf|rg\b|identidade|nascimento|endere[cç]o|telefone|celular|e-?mail|cep\b|"
                             r"passaporte|m[aã]e|pai\b", re.I)
EXCECOES = RAIZ / "site" / "excecoes.yml"
CAMPOS_EXCECAO = {"caminho", "sha256", "regra", "motivo", "responsavel", "revisado_em", "validade"}
# exceções explícitas (caminhos exatos), se um dia forem necessárias
PERMITIDOS: set[str] = set()


def carregar_excecoes(texto: str | None = None) -> list[dict]:
    """Exceções revisadas (site/excecoes.yml). Entrada malformada invalida o arquivo inteiro (fail closed)."""
    import yaml
    from datetime import date
    if texto is None:
        texto = EXCECOES.read_text(encoding="utf-8") if EXCECOES.exists() else "[]"
    itens = yaml.safe_load(texto)
    itens = [] if itens is None else itens
    if not isinstance(itens, list):
        raise SystemExit("site/excecoes.yml inválido: deve ser uma lista")
    for e in itens:
        if not isinstance(e, dict) or set(e) != CAMPOS_EXCECAO or not re.fullmatch(r"[0-9a-f]{64}", str(e["sha256"])) \
                or not isinstance(e["validade"], date) or len(str(e["motivo"]).strip()) < 15 or not str(e["regra"]).strip():
            raise SystemExit(f"site/excecoes.yml inválido: entrada {e!r} (todos os campos são obrigatórios)")
    return itens


def aplicar_excecoes(caminho: str, dados: bytes, problemas: list[str], excecoes: list[dict]) -> list[str]:
    from datetime import date
    if not problemas or not excecoes:
        return problemas
    h = publicacao.sha256(dados)
    validas = [e for e in excecoes if e["caminho"] == caminho and e["sha256"] == h and e["validade"] >= date.today()]
    return [p for p in problemas if not any(p.startswith(str(e["regra"])) for e in validas)]


def problemas_de_nome(caminho: str) -> list[str]:
    if caminho in PERMITIDOS or caminho.startswith((".github/", "site/")) and not caminho.startswith("site/dados/"):
        return []
    for padrao, motivo in PROIBIDOS.items():
        if re.search(padrao, caminho, re.I):
            return [motivo]
    return []


def verificar_conteudo(caminho: str, dados: bytes, modo: str, excecoes: list[dict]) -> list[str]:
    problemas = seguranca.verificar_arquivo(caminho, dados, modo) + problemas_de_nome(caminho)
    if caminho == "site/dados/lattes.json":
        problemas += problemas_lattes(dados)
    return aplicar_excecoes(caminho, dados, problemas, excecoes)


def problemas_lattes(dados: bytes) -> list[str]:
    try:
        d = json.loads(dados.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ["lattes.json ilegível"]
    erros = []
    extras = set(d) - CAMPOS_LATTES
    if extras:
        erros.append(f"lattes.json tem campos inesperados: {sorted(extras)}")
    for secao, campos in CAMPOS_LATTES_ITENS.items():
        if "." in secao:
            pai, filho = secao.split(".")
            itens = [a for x in d.get(pai) or [] if isinstance(x, dict) for a in x.get(filho) or []]
        else:
            itens = d.get(secao) or []
        for item in itens:
            if not isinstance(item, dict):
                erros.append(f"lattes.json: item inesperado em {secao}")
                break
            fora = set(item) - campos
            if fora:
                erros.append(f"lattes.json: campos inesperados em {secao}: {sorted(fora)}")
                break

    def chaves(v):
        if isinstance(v, dict):
            for k, x in v.items():
                yield k
                yield from chaves(x)
        elif isinstance(v, list):
            for x in v:
                yield from chaves(x)
    if any(CHAVES_PESSOAIS.search(k) for k in chaves(d)):
        erros.append("lattes.json tem campo de dado pessoal (CPF, endereço, telefone, e-mail...)")
    if re.search(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", dados.decode("utf-8", "ignore")):
        erros.append("lattes.json parece conter um CPF")
    return erros


def checar_repo() -> int:
    saida = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-s", "-z"], check=True,
                           capture_output=True, text=True).stdout.split("\0")
    modos = {}
    for linha in filter(None, saida):
        meta, caminho = linha.split("\t", 1)
        modos[caminho] = meta.split()[0]
    arquivos = list(modos) + [""]
    erros = []
    excecoes = carregar_excecoes()
    # conteúdo de todos os arquivos versionados (inclusive site/ e .github/)
    for a, modo in modos.items():
        alvo = RAIZ / a
        dados = b"" if modo == "120000" or not alvo.is_file() else alvo.read_bytes()
        for problema in verificar_conteudo(a, dados, modo, excecoes):
            erros.append(f"{a}: {problema}")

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


# --------------------------------------------------------------------------------------------
# manifesto: aprovar materiais
# --------------------------------------------------------------------------------------------
def _git(*args: str, entrada: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(RAIZ), *args], check=True, capture_output=True, input=entrada).stdout


def checar_materiais(gravar: bool) -> int:
    """Compara os arquivos publicáveis (versionados ou novos, não ignorados) com o manifesto."""
    nomes = [n for n in _git("ls-files", "-z", "--cached", "--others", "--exclude-standard").decode().split("\0") if n]
    atuais = {}
    for n in sorted(set(nomes)):
        alvo = RAIZ / n
        if publicacao.classe_de(n) and alvo.is_file() and not alvo.is_symlink():
            atuais[n] = alvo.read_bytes()
    try:
        aprovados = publicacao.Manifesto.carregar().aprovados
    except SystemExit:
        aprovados = {}
    novos = [n for n in atuais if n not in aprovados]
    alterados = [n for n in atuais if n in aprovados and publicacao.sha256(atuais[n]) != aprovados[n]]
    removidos = [n for n in aprovados if n not in atuais]
    excecoes = carregar_excecoes()
    com_problema = 0
    for titulo, lista in (("NOVO", novos), ("ALTERADO", alterados), ("REMOVIDO", removidos)):
        for n in lista:
            problemas = [] if titulo == "REMOVIDO" else verificar_conteudo(n, atuais[n], "100644", excecoes)
            com_problema += bool(problemas)
            print(f"{titulo:9s} {n}" + (f"  <-- {'; '.join(problemas)}" if problemas else ""))
    print(f"Materiais: {len(atuais)} publicáveis; {len(novos)} novo(s), {len(alterados)} alterado(s), "
          f"{len(removidos)} removido(s); {com_problema} com problema de conteúdo.")
    if not gravar:
        if novos or alterados or removidos:
            print("Revise os arquivos acima (abra cada um) e rode `make aprovar-materiais` para aprovar.")
        return 0
    if com_problema:
        print("Atenção: há arquivos com problema de conteúdo. A aprovação no manifesto NÃO libera a publicação:"
              " a verificação de conteúdo continua barrando até o problema ser corrigido ou ter exceção revisada.")
    publicacao.ARQUIVO.write_text(publicacao.gerar(atuais), encoding="utf-8")
    print(f"Manifesto gravado em {publicacao.ARQUIVO.relative_to(RAIZ)}. Confira com `git diff` antes do commit.")
    return 0


# --------------------------------------------------------------------------------------------
# artefato final (_site): só páginas geradas e arquivos aprovados
# --------------------------------------------------------------------------------------------
GERADOS = re.compile(r"(^|/)index\.html$|^404\.html$|^sitemap\.xml$|^robots\.txt$|^publicacoes/publicacoes\.bib$|^codigos/[a-z0-9-]+\.zip$")
LIMITES_ZIP = {"membros": 500, "total": 50 * 1024 * 1024, "razao": 100}


def problemas_zip(dados: bytes, hashes_aprovados: set[str]) -> list[str]:
    import io
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
        infos = z.infolist()
    except zipfile.BadZipFile:
        return ["ZIP ilegível"]
    erros, vistos, total = [], set(), 0
    if len(infos) > LIMITES_ZIP["membros"]:
        return [f"ZIP com mais de {LIMITES_ZIP['membros']} arquivos"]
    for i in infos:
        nome = i.filename
        if i.is_dir():
            continue
        if not publicacao.caminho_seguro(nome) or nome in vistos:
            erros.append(f"ZIP com caminho inseguro ou repetido ({nome[:60]})")
            continue
        vistos.add(nome)
        if (i.external_attr >> 16) & 0o170000 == 0o120000:
            erros.append(f"ZIP com link simbólico ({nome[:60]})")
            continue
        if i.flag_bits & 0x1:
            erros.append(f"ZIP com arquivo protegido por senha ({nome[:60]})")
            continue
        total += i.file_size
        if total > LIMITES_ZIP["total"] or (i.compress_size and i.file_size / i.compress_size > LIMITES_ZIP["razao"]):
            return erros + ["ZIP excede os limites de tamanho/expansão"]
        conteudo = z.read(i)
        if publicacao.sha256(conteudo) not in hashes_aprovados:
            erros.append(f"ZIP contém arquivo não aprovado ({nome[:60]})")
    return erros


def checar_artefato(pasta: Path) -> int:
    if not pasta.is_dir():
        print(f"ERRO: pasta {pasta} não existe (rode site/build.py antes)")
        return 1
    manifesto = publicacao.Manifesto.carregar()
    esperados = manifesto.destinos()
    erros, vistos, inventario = [], set(), []
    for alvo in sorted(pasta.rglob("*")):
        rel = alvo.relative_to(pasta).as_posix()
        if alvo.is_symlink():
            erros.append(f"{rel}: link simbólico")
            continue
        if alvo.is_dir():
            continue
        dados = alvo.read_bytes()
        h = publicacao.sha256(dados)
        inventario.append((rel, len(dados), h))
        ext = PurePosixPath(rel).suffix.lower()
        if rel in esperados:
            vistos.add(rel)
            if h != esperados[rel][1]:
                erros.append(f"{rel}: conteúdo diferente do aprovado")
            elif not seguranca.tipo_confere(ext, dados):
                erros.append(f"{rel}: conteúdo não corresponde à extensão {ext}")
            elif ext == ".svg" and seguranca.svg_ativo(dados.decode("utf-8", "ignore")):
                erros.append(f"{rel}: SVG com conteúdo ativo")
            continue
        if not GERADOS.search(rel) and not re.match(r"^ufc-russas-disciplinas/.*index\.html$", rel):
            erros.append(f"{rel}: arquivo não autorizado (não é página gerada nem está no manifesto)")
            continue
        if ext == ".zip":
            erros += [f"{rel}: {p}" for p in problemas_zip(dados, manifesto.hashes)]
            continue
        texto = dados.decode("utf-8", "replace")
        if ext == ".html":
            erros += [f"{rel}: CSP — {p}" for p in seguranca.verificar_csp_html(texto)]
        erros += [f"{rel}: possível {p}" for p in seguranca.segredos_em(texto) + seguranca.dados_pessoais_em(texto)]
    for rel in sorted(set(esperados) - vistos):
        erros.append(f"{rel}: arquivo aprovado ausente do site gerado")
    for e in erros:
        print(f"::error::artefato — {e}" if _actions() else f"ERRO: artefato — {e}")
    import hashlib
    resumo = hashlib.sha256("".join(f"{r}\0{t}\0{h}\n" for r, t, h in inventario).encode()).hexdigest()
    print(f"Artefato: {len(inventario)} arquivos ({len(vistos)} aprovados no manifesto, "
          f"{len(inventario) - len(vistos)} gerados), {len(erros)} problema(s). Resumo SHA-256: {resumo}")
    return 1 if erros else 0


# --------------------------------------------------------------------------------------------
# hooks: índice (pre-commit) e commits a enviar (pre-push)
# --------------------------------------------------------------------------------------------
def _verificar_blobs(itens: list[tuple[str, str, str]], manifesto_txt: str | None, origem: str) -> int:
    """itens = (modo, sha do blob, caminho). Verifica conteúdo, nome e manifesto, sem exibir conteúdo."""
    try:
        manifesto = publicacao.Manifesto.carregar(manifesto_txt) if manifesto_txt is not None else None
    except SystemExit as e:
        print(f"ERRO: {origem}: {e}")
        return 1
    excecoes = carregar_excecoes()
    erros = []
    for modo, blob, caminho in itens:
        if modo == "160000":
            continue  # submódulo
        dados = b"" if modo == "120000" else _git("cat-file", "blob", blob)
        problemas = verificar_conteudo(caminho, dados, modo, excecoes)
        if manifesto is not None and publicacao.classe_de(caminho):
            motivo = manifesto.problema(caminho, dados)
            if motivo:
                problemas.append(f"{motivo} (rode `make materiais` e `make aprovar-materiais`)")
        erros += [f"{caminho}: {p}" for p in problemas]
    for e in erros:
        print(f"ERRO: {origem} — {e}")
    print(f"{origem}: {len(itens)} arquivo(s) verificados, {len(erros)} problema(s).")
    return 1 if erros else 0


def checar_indice() -> int:
    """Conteúdo do índice (o que vai no commit), não da pasta de trabalho."""
    linhas = _git("diff", "--cached", "--name-status", "-z", "--no-renames", "--diff-filter=ACMRT").decode().split("\0")
    caminhos = [c for c in linhas[1::2] if c]
    itens = []
    for c in caminhos:
        meta = _git("ls-files", "-s", "-z", "--", c).decode().split("\0")[0]
        if meta:
            modo, blob, _ = meta.split(" ", 2)
            itens.append((modo, blob, c))
    try:
        manifesto_txt = _git("show", ":site/publicacao.yml").decode("utf-8")
    except subprocess.CalledProcessError:
        manifesto_txt = None
    return _verificar_blobs(itens, manifesto_txt, "pre-commit")


def checar_envio(local: str, remoto: str) -> int:
    """Todos os commits novos do envio (inclusive intermediários), não só o último."""
    if set(local) == {"0"}:
        return 0  # exclusão de branch remota
    faixa = [local, "--not", "--remotes"] if set(remoto) == {"0"} else [f"{remoto}..{local}"]
    commits = _git("rev-list", *faixa).decode().split()
    itens, vistos = [], set()
    for c in commits:
        saida = _git("diff-tree", "-r", "-z", "--no-commit-id", "--root", "--no-renames", "--diff-filter=ACMRT", c)
        partes = saida.decode().split("\0")
        for meta, caminho in zip(partes[0::2], partes[1::2]):
            if not meta:
                continue
            _, modo, _, blob, _ = meta.lstrip(":").split(" ", 4)
            if (blob, caminho) not in vistos:
                vistos.add((blob, caminho))
                itens.append((modo, blob, caminho))
    try:
        manifesto_txt = _git("show", f"{local}:site/publicacao.yml").decode("utf-8")
    except subprocess.CalledProcessError:
        manifesto_txt = None
    print(f"pre-push: {len(commits)} commit(s) novo(s) no envio.")
    return _verificar_blobs(itens, manifesto_txt, "pre-push")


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
    if len(sys.argv) >= 2 and sys.argv[1] == "artefato":
        return checar_artefato(Path(sys.argv[2] if len(sys.argv) > 2 else RAIZ / "_site"))
    if len(sys.argv) >= 2 and sys.argv[1] == "materiais":
        return checar_materiais("--gravar" in sys.argv[2:])
    if len(sys.argv) >= 2 and sys.argv[1] == "indice":
        return checar_indice()
    if len(sys.argv) == 4 and sys.argv[1] == "envio":
        return checar_envio(sys.argv[2], sys.argv[3])
    if len(sys.argv) >= 2 and sys.argv[1] == "csp":
        return checar_csp(Path(sys.argv[2] if len(sys.argv) > 2 else RAIZ / "_site"))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
