#!/usr/bin/env python3
"""Gera o site estático (GitHub Pages) a partir do próprio repositório.

Fontes de conteúdo
  README.md (raiz)            semestres e disciplinas (tabelas "Semestre AAAA.S")
  AAAA.S/<disciplina>/README  dados da disciplina e tabelas de aulas, listas, projetos
  arquivos versionados        PDFs e códigos (só o que está no git é publicado)
  site/dados/lattes.json      sobre o professor e publicações (gerado por site/lattes.py)
  site/config.yml             textos e links que não estão em nenhum dos anteriores

Uso
  python site/build.py                 # gera em _site/
  python site/build.py --saida pasta   # outra pasta de saída
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import markdown
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publicacao  # noqa: E402
import seguranca  # noqa: E402

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

# Política de segurança de conteúdo (CSP), aplicada por meta tag porque o GitHub Pages não aceita cabeçalhos próprios.
# Nada de script ou estilo embutido no HTML: tudo vem de arquivos do próprio site.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src https://api.web3forms.com; form-action https://api.web3forms.com; "
       "object-src 'none'; base-uri 'none'; frame-src 'none'; worker-src 'none'; manifest-src 'self'; upgrade-insecure-requests")
CSP_REDIRECIONAMENTO = "default-src 'none'; script-src 'self'; base-uri 'none'; form-action 'none'"

SITE = Path(__file__).resolve().parent
RAIZ = SITE.parent
SEMESTRE_RE = re.compile(r"^\d{4}\.\d$")

PASTAS_PADRAO = OrderedDict([
    ("aulas", "Aulas"),
    ("listas-de-exercicio", "Listas de exercícios"),
    ("projetos-praticos", "Projetos práticos"),
    ("atividades", "Atividades"),
    ("codigos", "Códigos"),
])
EXT_CODIGO = {".py", ".ipynb", ".js", ".ts", ".c", ".h", ".cpp", ".hpp", ".java",
              ".hs", ".ml", ".rs", ".go", ".r", ".jl", ".m", ".sh", ".pl", ".lisp",
              ".scm", ".rkt", ".pro", ".jff", ".kt", ".cs"}
LINGUAGENS = {".py": "Python", ".ipynb": "Jupyter", ".js": "JavaScript", ".ts": "TypeScript",
              ".c": "C", ".cpp": "C++", ".java": "Java", ".hs": "Haskell", ".ml": "OCaml",
              ".rs": "Rust", ".go": "Go", ".r": "R", ".jl": "Julia", ".sh": "Shell",
              ".pl": "Prolog", ".pro": "Prolog", ".lisp": "Lisp", ".scm": "Scheme",
              ".rkt": "Racket", ".jff": "JFLAP", ".kt": "Kotlin", ".cs": "C#"}
SECOES_IGNORADAS = {"pastas", "conteudo"}

TIPOS_PUB = ["artigo", "aceito", "evento", "livro", "capitulo", "software"]

# idiomas do site: código, prefixo da URL, atributo lang do HTML
IDIOMAS = [("pt", "", "pt-BR"), ("en", "en/", "en-US"), ("es", "es/", "es")]


def carregar_logos() -> dict:
    """Ícones das ferramentas (site/logos.yml), já prontos para entrar no HTML."""
    arq = SITE / "logos.yml"
    if not arq.exists():
        return {}
    logos = {}
    for nome, dados in (yaml.safe_load(arq.read_text(encoding="utf-8")) or {}).items():
        if dados.get("imagem"):  # logo oficial, exibido como imagem
            logos[nome.lower()] = (f'<img src="{{{{RAIZ}}}}static/logos/{dados["imagem"]}" alt="">',
                                   bool(dados.get("larga")))
            continue
        svg = (SITE / "static" / "logos" / dados["arquivo"]).read_text(encoding="utf-8")  # Simple Icons
        svg = re.sub(r"<title>.*?</title>", "", svg)
        svg = svg.replace("<svg ", f'<svg aria-hidden="true" focusable="false" fill="{dados["cor"]}" ', 1)
        svg = re.sub(r'\s(role)="[^"]*"', "", svg)
        logos[nome.lower()] = (svg, False)
    return logos


def ferramentas_html(logos: dict):
    """ferramenta(nome, foco) -> logo com o nome ao passar o mouse, ou o nome em texto."""
    def ferramenta(nome, foco=False):
        logo = logos.get(str(nome).lower())
        if not logo:
            # segurança (Bandit B704): nome escapado com html.escape
            return Markup(f'<span class="pilula ferramenta-texto">{html.escape(str(nome))}</span>')  # nosec B704
        conteudo, larga = logo
        tab = ' tabindex="0"' if foco else ""
        classe = "ferramenta-logo ferramenta-larga" if larga else "ferramenta-logo"
        # segurança (Bandit B704): texto escapado com html.escape; o logo vem de site/logos.yml, versionado e revisado
        return Markup(f'<span class="{classe}" role="img" aria-label="{html.escape(str(nome))}" '  # nosec B704
                      f'data-nome="{html.escape(str(nome))}"{tab}>{conteudo}</span>')

    def ordenar(nomes):
        """Ferramentas com logo primeiro, mantendo a ordem original dentro de cada grupo."""
        return sorted(nomes or [], key=lambda n: str(n).lower() not in logos)
    return ferramenta, ordenar


def instituicoes_html() -> "callable":
    """instituicao(nome) -> logo pequena da instituição (ou selo com a sigla), conforme site/instituicoes.yml."""
    arq = SITE / "instituicoes.yml"
    dados = yaml.safe_load(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    dados = {k.lower(): v for k, v in (dados or {}).items()}

    def instituicao(nome):
        d = dados.get(str(nome).lower())
        if not d:
            return Markup("")
        if d.get("imagem"):
            # segurança (Bandit B704): vazio, sem dado externo
            return Markup(f'<span class="inst-logo" title="{html.escape(str(nome))}">'  # nosec B704
                          f'<img src="{{{{RAIZ}}}}static/instituicoes/{html.escape(str(d["imagem"]))}" alt="{html.escape(d.get("sigla", nome))}"></span>')
        # segurança (Bandit B704): nome, sigla e arquivo escapados com html.escape; dados de site/instituicoes.yml
        return Markup(f'<span class="inst-logo inst-sigla" title="{html.escape(str(nome))}">{html.escape(d.get("sigla", ""))}</span>')  # nosec B704
    return instituicao


def localizador(codigo: str, tr: "Tradutor"):
    """Texto no idioma da página para os dados dos projetos.

    loc(dados, "campo")  -> dados["campo_en"] (ou _es); se faltar, o português traduzido por tr
    loc({"pt":..,"en":..}) -> item de lista com uma chave por idioma
    loc("texto")         -> tr("texto")
    """
    def loc(dados, campo=None):
        if isinstance(dados, str) or dados is None:
            return tr(dados or "")
        if campo is None:
            return dados.get(codigo) or (dados.get("pt") if codigo == "pt" else tr(dados.get("pt", "")))
        if codigo != "pt" and dados.get(f"{campo}_{codigo}"):
            return dados[f"{campo}_{codigo}"]
        return tr(dados.get(campo, "")) if codigo != "pt" else dados.get(campo, "")
    return loc


class Tradutor:
    """Textos da interface (chaves) e do conteúdo (frases em português) para um idioma.

    Os arquivos ficam em site/i18n/<idioma>.yml. O que não estiver traduzido
    aparece em português e é listado como aviso no build.
    """

    def __init__(self, codigo: str, lang_html: str):
        self.codigo, self.lang_html = codigo, lang_html
        base = yaml.safe_load((SITE / "i18n" / "pt.yml").read_text(encoding="utf-8")) or {}
        dados = base if codigo == "pt" else (
            yaml.safe_load((SITE / "i18n" / f"{codigo}.yml").read_text(encoding="utf-8")) or {})
        self.textos = {**(base.get("ui") or {}), **(dados.get("ui") or {})}
        self.conteudo = {k.strip(): v for k, v in (dados.get("conteudo") or {}).items()} if codigo != "pt" else {}
        self.padroes = [(re.compile(p["de"]), p["para"]) for p in (dados.get("padroes") or [])] \
            if codigo != "pt" else []
        self.faltando: set[str] = set()

    def ui(self, chave: str, **kw) -> str:
        valor = self.textos.get(chave)
        if valor is None:
            self.faltando.add(f"[ui] {chave}")
            valor = chave
        return valor.format(**kw) if kw else valor

    def __call__(self, texto) -> str:
        if self.codigo == "pt" or not texto:
            return texto
        bruto = str(texto)
        s = bruto.strip()
        if not s:
            return bruto
        if re.fullmatch(r"[\w.-]+\.(jpe?g|png|svg|webp|pdf)", s, re.I):
            return bruto  # nome de arquivo
        if s in self.conteudo:
            return bruto.replace(s, str(self.conteudo[s]))
        for rx, rep in self.padroes:
            if rx.fullmatch(s):
                return bruto.replace(s, rx.sub(rep, s))
        if re.search(r"[a-záéíóúâêôãõç]{3,}", s):
            self.faltando.add(s)
        return bruto

    def data(self, iso: str) -> str:
        try:
            d = datetime.strptime(iso, "%Y-%m-%d")
        except ValueError:
            return ""
        return d.strftime("%m/%d/%Y" if self.codigo == "en" else "%d/%m/%Y")


# --------------------------------------------------------------------------
# utilidades
# --------------------------------------------------------------------------

def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def sem_emoji(texto: str) -> str:
    return re.sub(r"^[^\wÀ-ÿ`*\[(]+", "", texto.strip()).strip()


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), *args], check=True,
                              capture_output=True, text=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def arquivos_versionados() -> list[str]:
    """Só o que está no git vai para o site; nada de arquivo solto na pasta."""
    saida = git("ls-files", "-z")
    if saida:
        return sorted(p for p in saida.split("\0") if p)
    # sem git, a única fonte confiável é o manifesto aprovado (nunca "tudo o que está na pasta")
    print("aviso: git indisponível; usando só os arquivos do manifesto de publicação", file=sys.stderr)
    aprovados = publicacao.Manifesto.carregar().aprovados
    textos = [str(p.relative_to(RAIZ)).replace("\\", "/") for p in (SITE / "disciplinas").glob("*.yml")]
    textos += [str(p.relative_to(RAIZ)).replace("\\", "/") for p in RAIZ.glob("[0-9][0-9][0-9][0-9].[0-9]/**/README.md")]
    return sorted(set(aprovados) | set(textos))


def data_git(caminho: str) -> str:
    d = git("log", "-1", "--format=%cs", "--", caminho).strip()
    return d


def data_br(iso: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return ""


def tamanho(bytes_: int) -> str:
    for unidade in ("B", "KB", "MB", "GB"):
        if bytes_ < 1024 or unidade == "GB":
            return f"{bytes_:.0f} {unidade}" if unidade == "B" else f"{bytes_:.1f} {unidade}".replace(".", ",")
        bytes_ /= 1024
    return ""


PARTICULAS = {"da", "de", "do", "das", "dos", "e", "di", "du", "van", "von", "del", "la"}


def nome_legivel(nome: str) -> str:
    """'ROCHA, ALAN MARQUES DA' -> 'Rocha, Alan Marques da' (só mexe em nomes todo em maiúsculas)."""
    if nome != nome.upper():
        return nome
    def palavra(w: str, primeira: bool) -> str:
        if w.lower() in PARTICULAS and not primeira:
            return w.lower()
        return re.sub(r"(^|[-.'])([^\W\d_])", lambda m: m.group(1) + m.group(2).upper(), w.lower())
    partes = []
    for bloco in nome.split(","):
        ws = bloco.split()
        partes.append(" ".join(palavra(w, i == 0) for i, w in enumerate(ws)))
    return ", ".join(partes)


def norm(caminho: str) -> str:
    partes: list[str] = []
    for p in PurePosixPath(caminho).parts:
        if p == "..":
            if partes:
                partes.pop()
        elif p not in (".", ""):
            partes.append(p)
    return "/".join(partes)


# --------------------------------------------------------------------------
# leitura de tabelas Markdown dos READMEs
# --------------------------------------------------------------------------

def celulas(linha: str) -> list[str]:
    linha = linha.strip()
    if linha.startswith("|"):
        linha = linha[1:]
    if linha.endswith("|"):
        linha = linha[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", linha)]


def tabelas(texto: str) -> list[list[list[str]]]:
    """Todas as tabelas (lista de linhas; a 1ª é o cabeçalho)."""
    resultado, atual = [], []
    for linha in texto.splitlines():
        if linha.strip().startswith("|"):
            atual.append(linha)
        else:
            if atual:
                resultado.append(atual)
            atual = []
    if atual:
        resultado.append(atual)
    tabs = []
    for t in resultado:
        linhas = [celulas(l) for l in t]
        if len(linhas) >= 2 and all(re.fullmatch(r":?-{2,}:?", c) for c in linhas[1] if c):
            tabs.append([linhas[0]] + linhas[2:])
        else:
            tabs.append(linhas)
    return tabs


def secoes(texto: str, nivel: int = 2) -> list[tuple[str, str]]:
    marcador = "#" * nivel + " "
    partes, titulo, corpo = [], None, []
    for linha in texto.splitlines():
        if linha.startswith(marcador):
            if titulo is not None:
                partes.append((titulo, "\n".join(corpo)))
            titulo, corpo = linha[len(marcador):].strip(), []
        elif titulo is not None:
            corpo.append(linha)
    if titulo is not None:
        partes.append((titulo, "\n".join(corpo)))
    return partes


LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def links_md(texto: str) -> list[str]:
    return [m.group(2) for m in LINK_RE.finditer(texto)]


# --------------------------------------------------------------------------
# modelo
# --------------------------------------------------------------------------

@dataclass
class Arquivo:
    caminho: str          # caminho no repositório
    rotulo: str
    tamanho: str = ""


@dataclass
class Secao:
    titulo: str
    id: str
    base: str = ""                                   # pasta da disciplina (para resolver links)
    cabecalho: list[str] = field(default_factory=list)
    linhas: list[list[str]] = field(default_factory=list)   # células em Markdown, renderizadas por idioma
    automatica: bool = False


@dataclass
class ProjetoCodigo:
    slug: str
    caminho: str
    titulo: str
    resumo: str
    disciplina: "Disciplina | None" = None
    readme_html: Markup = Markup("")
    arquivos: list[dict] = field(default_factory=list)
    linguagens: list[str] = field(default_factory=list)
    dependencias: list[str] = field(default_factory=list)
    n_arquivos: int = 0
    zip_nome: str = ""
    zip_tamanho: str = ""
    atualizado: str = ""


@dataclass
class Disciplina:
    pasta: str            # ex.: 2026.2/RUS0310-aprendizado-de-maquina
    semestre: str
    codigo: str
    nome: str
    slug: str
    icone: str = "📘"
    curso: str = ""
    ch: str = ""
    carater: str = ""
    info: "OrderedDict[str, str]" = field(default_factory=OrderedDict)
    secoes: list[Secao] = field(default_factory=list)
    projetos_codigo: list[ProjetoCodigo] = field(default_factory=list)
    plano: dict = field(default_factory=dict)   # site/disciplinas/<pasta>.yml (ementa, unidades...)
    n_aulas: int = 0
    n_listas: int = 0
    n_arquivos: int = 0
    atualizado: str = ""

    @property
    def url(self) -> str:
        return f"disciplinas/{self.semestre}/{self.slug}/"


@dataclass
class Oferta:
    """Uma linha da tabela de um semestre (pode apontar para a pasta de outro semestre)."""
    semestre: str
    disciplina: Disciplina
    compartilhada: bool


# --------------------------------------------------------------------------
# construção
# --------------------------------------------------------------------------

class Construtor:
    def __init__(self, saida: Path):
        self.saida = saida
        self.config = yaml.safe_load((SITE / "config.yml").read_text(encoding="utf-8"))
        self.versionados = arquivos_versionados()
        self.versionados_set = set(self.versionados)
        self.manifesto = publicacao.Manifesto.carregar()
        self.disciplinas: dict[str, Disciplina] = {}
        self.ofertas: "OrderedDict[str, list[Oferta]]" = OrderedDict()
        self.codigos: list[ProjetoCodigo] = []
        self.avisos: list[str] = []
        self.paginas: list[str] = []
        repo = self.config["repositorio"]
        self.url_github = f"https://github.com/{repo['usuario']}/{repo['nome']}"
        self.ramo = repo.get("ramo", "main")
        lattes = SITE / "dados" / "lattes.json"
        self.lattes = json.loads(lattes.read_text(encoding="utf-8")) if lattes.exists() else None

    # ---------- arquivos ----------
    def verificar_publicacao(self) -> None:
        """Antes de gerar: todo arquivo que vai ao site (cópia ou ZIP) precisa estar aprovado com o mesmo
        conteúdo; arquivo aprovado que sumiu também falha (o manifesto precisa ser revisto)."""
        erros = []
        publicados = [p for p in self.versionados if publicacao.classe_de(p)]
        for p in publicados:
            alvo = RAIZ / p
            if alvo.is_symlink():
                erros.append(f"{p}: link simbólico não é publicado")
            elif alvo.is_file():
                motivo = self.manifesto.problema(p, alvo.read_bytes())
                if motivo:
                    erros.append(f"{p}: {motivo}")
        for p in self.manifesto.aprovados:
            if p not in self.versionados_set or not (RAIZ / p).is_file():
                erros.append(f"{p}: aprovado no manifesto, mas ausente do repositório")
        if erros:
            for e in erros:
                print(f"ERRO: publicação — {e}", file=sys.stderr)
            raise SystemExit("Publicação bloqueada: revise os arquivos e rode `make aprovar-materiais` "
                             f"({len(erros)} problema(s)).")

    def copiar_aprovado(self, origem: str, destino_rel: str) -> None:
        dados = (RAIZ / origem).read_bytes()
        motivo = self.manifesto.problema(origem, dados)
        if motivo:  # defesa em profundidade: verificar_publicacao já deveria ter barrado
            raise SystemExit(f"Publicação bloqueada: {origem}: {motivo}")
        alvo = (self.saida / destino_rel).resolve()
        if self.saida.resolve() not in alvo.parents:
            raise SystemExit(f"Publicação bloqueada: destino fora do site ({destino_rel})")
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(dados)

    def arquivos_em(self, pasta: str) -> list[str]:
        prefixo = pasta.rstrip("/") + "/"
        return [p for p in self.versionados if p.startswith(prefixo)
                and PurePosixPath(p).name not in (".gitkeep", "README.md")]

    def existe_pasta(self, pasta: str) -> bool:
        return any(p.startswith(pasta.rstrip("/") + "/") for p in self.versionados)

    def eh_codigo(self, caminho: str) -> bool:
        return PurePosixPath(caminho).suffix.lower() in EXT_CODIGO

    # ---------- links dentro das tabelas ----------
    def resolver(self, base: str, href: str) -> tuple[str, str]:
        """(destino, tipo). destino relativo à raiz do site, ou URL absoluta."""
        if href.startswith("#") or seguranca.url_externa_permitida(href):
            return href, "externo"
        if re.match(r"^[a-z][a-z0-9+.\-]*:", href, re.I):  # javascript:, data:, etc.
            self.avisos.append(f"link com esquema não permitido em {base}/README.md: {href[:40]}")
            return "", "quebrado"
        alvo = norm(f"{base}/{href}")
        if alvo in self.versionados_set:
            tipo = "pdf" if alvo.lower().endswith(".pdf") else "arquivo"
            return alvo, tipo
        if alvo.endswith("README.md") and alvo.count("/") == 0:
            return "", "inicio"
        for proj in self.codigos:
            if alvo == proj.caminho or alvo.startswith(proj.caminho + "/"):
                return f"codigos/{proj.slug}/", "codigo"
        for d in self.disciplinas.values():
            if alvo == d.pasta:
                return d.url, "disciplina"
        if self.existe_pasta(alvo):
            return f"{self.url_github}/tree/{self.ramo}/{alvo}", "pasta"
        self.avisos.append(f"link quebrado em {base}/README.md: {href}")
        return "", "quebrado"

    def inline(self, texto: str, base: str, tr: "Tradutor | None" = None) -> Markup:
        tr = tr or (lambda x: x)

        def fmt(t: str) -> str:
            t = html.escape(tr(t), quote=False)
            t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
            t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
            t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
            return t

        partes, pos = [], 0
        for m in LINK_RE.finditer(texto):
            partes.append(fmt(texto[pos:m.start()]))
            rotulo, href = m.group(1), m.group(2)
            destino, tipo = self.resolver(base, href)
            rotulo_limpo = tr(sem_emoji(rotulo) or rotulo)
            if tipo == "quebrado":
                partes.append(f'<span class="arq arq-indisponivel">{html.escape(rotulo_limpo)}</span>')
                continue
            externo = tipo in ("externo", "pasta")
            url = destino if externo else ("{{PAG}}" if tipo in ("codigo", "disciplina", "inicio") else "{{RAIZ}}") + destino
            alvo = ' target="_blank" rel="noopener"' if externo or tipo == "pdf" else ""
            partes.append(f'<a class="arq arq-{tipo}" href="{html.escape(url)}"{alvo}>'
                          f'{html.escape(rotulo_limpo)}</a>')
            pos = m.end()
        partes.append(fmt(texto[pos:]))
        # separador "·" entre links vira espaço (os links já são botões)
        resultado = "".join(partes)
        resultado = re.sub(r"(</a>|</span>)\s*·\s*(<a|<span)", r"\1 \2", resultado)
        # segurança (Bandit B704): cada parte passa por html.escape (fmt) ou é montada com valores escapados
        return Markup(resultado)  # nosec B704

    # ---------- README principal ----------
    def ler_readme_principal(self) -> list[tuple[str, list[str], str]]:
        texto = (RAIZ / "README.md").read_text(encoding="utf-8")
        entradas = []
        for titulo, corpo in secoes(texto):
            m = re.search(r"Semestre\s+(\d{4}\.\d)", titulo)
            if not m:
                continue
            semestre = m.group(1)
            self.ofertas.setdefault(semestre, [])
            for tab in tabelas(corpo):
                cab = [slug(sem_emoji(c)) for c in tab[0]]
                for linha in tab[1:]:
                    linha = dict(zip(cab, linha))
                    hrefs = links_md(linha.get("pasta", ""))
                    if not hrefs:
                        continue
                    entradas.append((semestre, [hrefs[0].rstrip("/")], json.dumps(linha, ensure_ascii=False)))
        return entradas

    # ---------- disciplina ----------
    def ler_disciplina(self, pasta: str, linha_principal: dict) -> Disciplina:
        semestre, nome_pasta = pasta.split("/", 1)
        readme_path = RAIZ / pasta / "README.md"
        readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""

        m = re.search(r"^#\s+(.+)$", readme, re.M)
        titulo = m.group(1).strip() if m else nome_pasta
        cod_m = re.match(r"(RUS\d+)\s*[·\-–—]\s*(.+)", titulo)
        codigo = cod_m.group(1) if cod_m else nome_pasta.split("-")[0]
        nome = cod_m.group(2).strip() if cod_m else titulo

        celula_disc = linha_principal.get("disciplina", "")
        icone_m = re.match(r"^\s*([^\w\s*`]+)", celula_disc)
        d = Disciplina(
            pasta=pasta, semestre=semestre, codigo=codigo, nome=nome,
            slug=slug(nome_pasta),
            icone=(icone_m.group(1).strip() if icone_m else "📘"),
            curso=linha_principal.get("curso", "").strip(),
            ch=linha_principal.get("ch", "").strip(),
            carater=linha_principal.get("carater", "").strip(),
        )

        # tabela de informações: | **Chave** | valor |
        for tab in tabelas(readme):
            for linha in tab:
                if len(linha) >= 2 and re.fullmatch(r"\*\*[^*]+\*\*", linha[0]):
                    d.info[linha[0].strip("*")] = linha[1]
        if not d.curso:
            m = re.search(r"^\*\*([^*]+)\*\*\s*·", readme, re.M)
            d.curso = m.group(1) if m else ""
        d.ch = d.ch or re.sub(r"[`*]", "", d.info.get("Carga horária", ""))
        d.carater = d.carater or re.sub(r"[`*]", "", d.info.get("Caráter", ""))
        d.atualizado = data_git(pasta)
        plano = SITE / "disciplinas" / f"{nome_pasta}.yml"
        if plano.exists():
            d.plano = yaml.safe_load(plano.read_text(encoding="utf-8")) or {}
        return d

    def montar_secoes(self, d: Disciplina) -> None:
        readme_path = RAIZ / d.pasta / "README.md"
        readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
        cobertos: set[str] = set()
        pastas_com_secao: set[str] = set()

        for titulo, corpo in secoes(readme):
            titulo_limpo = sem_emoji(titulo)
            if slug(titulo_limpo) in SECOES_IGNORADAS:
                continue
            tabs = tabelas(corpo)
            if not tabs:
                continue
            tab = tabs[0]
            sec = Secao(titulo=titulo_limpo, id=slug(titulo_limpo), base=d.pasta,
                        cabecalho=[sem_emoji(c) for c in tab[0]])
            for linha in tab[1:]:
                sec.linhas.append(list(linha))
                for href in links_md(" ".join(linha)):
                    if re.match(r"^[a-z]+:", href):
                        continue
                    alvo = norm(f"{d.pasta}/{href}")
                    cobertos.add(alvo)
                    pastas_com_secao.add(alvo.split("/")[2] if alvo.count("/") >= 2 else "")
            d.secoes.append(sec)

        # pastas padrão sem tabela no README: seção gerada a partir dos nomes de arquivo
        for pasta, rotulo in PASTAS_PADRAO.items():
            caminho = f"{d.pasta}/{pasta}"
            arquivos = [a for a in self.arquivos_em(caminho)
                        if not any(a == c or a.startswith(c + "/") for c in cobertos)]
            arquivos = [a for a in arquivos if not any(a.startswith(p.caminho + "/") for p in self.codigos)]
            projetos = [p for p in self.codigos if p.caminho.startswith(caminho + "/") or p.caminho == caminho]
            projetos = [p for p in projetos if not any(p.caminho == c or p.caminho.startswith(c + "/") for c in cobertos)]
            if not arquivos and not projetos:
                continue
            if pasta in pastas_com_secao:
                for a in arquivos:
                    self.avisos.append(f"arquivo fora das tabelas do README: {a}")
                titulo = f"{rotulo}: outros arquivos"
            else:
                titulo = rotulo
            d.secoes.append(self.secao_automatica(titulo, d.pasta, arquivos, projetos))

        # ordem: segue a ordem das pastas padrão quando possível
        ordem = {slug(r): i for i, r in enumerate(PASTAS_PADRAO.values())}
        d.secoes.sort(key=lambda s: ordem.get(s.id.split("-outros")[0], 50))

        d.n_aulas = len([a for a in self.arquivos_em(f"{d.pasta}/aulas") if a.lower().endswith(".pdf")])
        listas = set()
        for a in self.arquivos_em(f"{d.pasta}/listas-de-exercicio"):
            m = re.search(r"lista-(\d+)", a)
            if m:
                listas.add(m.group(1))
        d.n_listas = len(listas)
        d.n_arquivos = len(self.arquivos_em(d.pasta))

    def secao_automatica(self, titulo: str, base: str, arquivos: list[str],
                         projetos: list[ProjetoCodigo]) -> Secao:
        """Tabela gerada a partir dos nomes dos arquivos, em Markdown (traduzida como as do README)."""
        grupos: "OrderedDict[str, list[tuple[str, str]]]" = OrderedDict()
        for a in arquivos:
            nome = PurePosixPath(a).stem
            m = re.search(r"(aula|unidade|lista)-(\d+(?:-\d+)?)(?:_(.+))?$", nome, re.I) \
                or re.search(r"(PP)(\d+)(?:_(.+))?$", nome)
            if m:
                tipo, num, variante = m.group(1).lower(), m.group(2), m.group(3) or ""
                if tipo == "pp":
                    chave = f"Projeto prático {num}"
                elif "-" in num:
                    chave = f"{tipo.capitalize()}s {num.replace('-', ' e ')}"
                else:
                    chave = f"{tipo.capitalize()} {num}"
                rot = variante.replace("_", " ").replace("-", " ")
                rot = {"pt br": "PT-BR", "en us": "EN-US"}.get(rot, rot.capitalize()) or "PDF"
            else:
                chave, rot = nome.replace("_", " ").replace("-", " "), PurePosixPath(a).suffix.lstrip(".").upper()
            grupos.setdefault(chave, []).append((a, rot))

        sec = Secao(titulo=titulo, id=slug(titulo), base=base, cabecalho=["Item", "Arquivos"], automatica=True)
        def ordem(kv):
            num = re.search(r"\d+", kv[0])
            return (int(num.group()) if num else 10**6, kv[0])

        for chave, itens in sorted(grupos.items(), key=ordem):
            botoes = " · ".join(f"[{rot}]({caminho[len(base) + 1:]})" for caminho, rot in itens)
            sec.linhas.append([chave, botoes])
        for p in projetos:
            sec.linhas.append([p.titulo, f"[código]({p.caminho[len(base) + 1:]})"])
        return sec

    # ---------- projetos de código ----------
    def descobrir_codigos(self) -> None:
        raizes: "OrderedDict[str, None]" = OrderedDict()
        for p in self.versionados:
            partes = p.split("/")
            if len(partes) < 4 or not SEMESTRE_RE.match(partes[0]) or not self.eh_codigo(p):
                continue
            # AAAA.S/disciplina/pasta-padrao/<projeto>/...  ou  .../codigos/arquivo.py
            raiz = "/".join(partes[:4]) if len(partes) > 4 else "/".join(partes[:3])
            raizes[raiz] = None

        for caminho in raizes:
            arquivos = [caminho] if caminho in self.versionados_set else self.arquivos_em(caminho)
            readme = RAIZ / caminho / "README.md"
            texto = readme.read_text(encoding="utf-8") if readme.exists() else ""
            m = re.search(r"^#\s+(.+)$", texto, re.M)
            titulo = m.group(1).strip() if m else PurePosixPath(caminho).name.replace("-", " ").replace("_", " ").title()
            resumo = ""
            for bloco in re.split(r"\n\s*\n", re.sub(r"^#.*$", "", texto, flags=re.M)):
                bloco = bloco.strip()
                if bloco and not bloco.startswith(("|", "```", "!", "<", "-", "*", ">")):
                    resumo = re.sub(r"\*\*|__|`", "", " ".join(bloco.split()))
                    break
            partes = caminho.split("/")
            codigo = partes[1].split("-")[0]
            nome_slug = slug(partes[-1] if partes[-1].upper().startswith(codigo) else f"{codigo}-{partes[-1]}")
            ext = Counter(LINGUAGENS[PurePosixPath(a).suffix.lower()] for a in arquivos
                          if PurePosixPath(a).suffix.lower() in LINGUAGENS)
            deps = []
            req = RAIZ / caminho / "requirements.txt"
            if req.exists():
                deps = [l.strip() for l in req.read_text(encoding="utf-8").splitlines()
                        if l.strip() and not l.startswith("#")]
            # arquivos na raiz do projeto aparecem um a um; subpastas viram uma linha só
            itens, pastas = [], OrderedDict()
            for a in arquivos:
                rel = a[len(caminho) + 1:] or PurePosixPath(a).name
                if "/" in rel:
                    sub = rel.split("/")[0]
                    n, t = pastas.get(sub, (0, 0))
                    pastas[sub] = (n + 1, t + (RAIZ / a).stat().st_size)
                else:
                    itens.append({"caminho": a, "nome": rel, "tamanho": tamanho((RAIZ / a).stat().st_size),
                                  "url": f"{self.url_github}/blob/{self.ramo}/{a}"})
            for sub, (n, t) in pastas.items():
                itens.append({"caminho": f"{caminho}/{sub}", "nome": f"{sub}/", "n": n, "tamanho": tamanho(t),
                              "url": f"{self.url_github}/tree/{self.ramo}/{caminho}/{sub}"})
            self.codigos.append(ProjetoCodigo(
                slug=nome_slug, caminho=caminho, titulo=titulo, resumo=resumo,
                linguagens=[l for l, _ in ext.most_common()], dependencias=deps,
                atualizado=data_git(caminho),
                arquivos=itens,
                n_arquivos=len(arquivos),
            ))

    def renderizar_readme_codigo(self, proj: ProjetoCodigo) -> None:
        readme = RAIZ / proj.caminho / "README.md"
        if not readme.exists():
            return
        texto = readme.read_text(encoding="utf-8")
        texto = re.sub(r"^#\s+.+$", "", texto, count=1, flags=re.M)  # o título já está no cabeçalho
        corpo = markdown.markdown(texto, extensions=["tables", "fenced_code", "sane_lists"],
                                  extension_configs={"tables": {"use_align_attribute": True}})

        def ajustar(m: re.Match) -> str:
            attr, url = m.group(1), m.group(2)
            if re.match(r"^([a-z]+:|#|/)", url):
                return m.group(0)
            alvo = norm(f"{proj.caminho}/{html.unescape(url)}")
            if alvo in self.versionados_set:
                return f'{attr}="{{{{RAIZ}}}}{html.escape(alvo)}"'
            return f'{attr}="{self.url_github}/tree/{self.ramo}/{html.escape(alvo)}"'

        corpo = re.sub(r'(href|src)="([^"]+)"', ajustar, corpo)
        # o menor nível de título do README vira h2 (a página já tem o h1), sem pular níveis
        niveis = [int(n) for n in re.findall(r"<h([1-6])>", corpo)]
        desloc = 2 - min(niveis) if niveis else 0
        corpo = re.sub(r"<(/?)h([1-6])>", lambda m: f"<{m.group(1)}h{max(2, min(int(m.group(2)) + desloc, 6))}>", corpo)
        # segurança (Bandit B704): HTML do README filtrado por nh3 (seguranca.sanitizar_html) antes de ser marcado como seguro
        proj.readme_html = Markup(seguranca.sanitizar_html(corpo))  # filtrado antes de ser marcado como seguro  # nosec B704

    # ---------- publicações ----------
    def publicacoes(self) -> dict:
        if not self.lattes:
            return {}
        nomes = {self._nome_norm(n) for n in self.lattes.get("nomes_em_citacoes", [])}
        meu_id = self.lattes.get("id_lattes", "")
        itens = []
        for p in self.lattes.get("publicacoes", []):
            autores = []
            for au in p.get("autores", []):
                eu = (meu_id and au.get("id_cnpq") == meu_id) or self._nome_norm(au["nome"]) in nomes
                autores.append({"nome": nome_legivel(au["nome"]), "eu": bool(eu)})
            itens.append({**p, "autores": autores, "bibkey": self._bibkey(p)})
        por_ano: "OrderedDict[str, list]" = OrderedDict()
        for p in itens:
            por_ano.setdefault(str(p["ano"] or ""), []).append(p)
        contagem = Counter(p["tipo"] for p in itens)
        tipos = [(k, contagem[k]) for k in TIPOS_PUB if contagem[k]]
        return {"itens": itens, "por_ano": por_ano, "tipos": tipos, "total": len(itens)}

    @staticmethod
    def _nome_norm(n: str) -> str:
        return slug(n).replace("-", "")

    @staticmethod
    def _bibkey(p: dict) -> str:
        primeiro = p["autores"][0]["nome"] if p.get("autores") else "autor"
        sobrenome = slug(primeiro.split(",")[0]).split("-")[-1] or "autor"
        palavra = next((w for w in slug(p["titulo"]).split("-") if len(w) > 3), "trabalho")
        return f"{sobrenome}{p.get('ano') or ''}{palavra}"

    @staticmethod
    def _bib_valor(campo: str, valor) -> str:
        v = str(valor).replace("{", "").replace("}", "")
        if campo in ("doi", "url"):
            return v
        return re.sub(r"(?<!\\)([&%#_$])", r"\\\1", v)

    def bibtex(self, pubs: dict, extra_campos: dict | None = None) -> str:
        tipos = {"artigo": "article", "aceito": "article", "evento": "inproceedings",
                 "livro": "book", "capitulo": "incollection", "software": "misc"}
        campo_veiculo = {"article": "journal", "inproceedings": "booktitle",
                         "book": "publisher", "incollection": "booktitle", "misc": "howpublished"}
        usadas: Counter = Counter()
        blocos = []
        for p in pubs.get("itens", []):
            tipo = tipos.get(p["tipo"], "misc")
            chave = p["bibkey"]
            usadas[chave] += 1
            if usadas[chave] > 1:
                chave += chr(ord("a") + usadas[chave] - 1)
            campos = [("title", p["titulo"]),
                      ("author", " and ".join(nome_legivel(a["nome"]) for a in p["autores"])),
                      ("year", p.get("ano") or ""),
                      (campo_veiculo[tipo], p.get("veiculo", "")),
                      ("volume", p.get("volume", "")), ("number", p.get("numero", "")),
                      ("pages", (p.get("paginas") or "").replace("-", "--")),
                      ("publisher", p.get("editora", "")), ("isbn", p.get("isbn", "")),
                      ("issn", p.get("issn", "")), ("doi", p.get("doi", "")), ("url", p.get("url", ""))]
            linhas = [f"  {k} = {{{self._bib_valor(k, v)}}}" for k, v in campos if v]
            linhas += [f"  {k} = {{{v}}}" for k, v in (extra_campos or {}).get(p["tipo"], {}).items()]
            blocos.append(f"@{tipo}{{{chave},\n" + ",\n".join(linhas) + "\n}")
        return "\n\n".join(blocos) + "\n"

    # ---------- execução ----------
    def preparar(self) -> None:
        self.verificar_publicacao()
        self.descobrir_codigos()
        entradas = self.ler_readme_principal()
        for semestre, (pasta,), linha_json in entradas:
            linha = json.loads(linha_json)
            if pasta not in self.disciplinas:
                if not (RAIZ / pasta).is_dir():
                    self.avisos.append(f"README principal aponta para pasta inexistente: {pasta}")
                    continue
                self.disciplinas[pasta] = self.ler_disciplina(pasta, linha)
            d = self.disciplinas[pasta]
            self.ofertas[semestre].append(Oferta(semestre, d, compartilhada=(d.semestre != semestre)))

        # disciplinas com pasta mas fora do README principal também entram
        for p in self.versionados:
            partes = p.split("/")
            if len(partes) >= 3 and SEMESTRE_RE.match(partes[0]):
                pasta = "/".join(partes[:2])
                if pasta not in self.disciplinas:
                    self.avisos.append(f"disciplina fora do README principal: {pasta}")
                    self.disciplinas[pasta] = self.ler_disciplina(pasta, {})
                    self.ofertas.setdefault(partes[0], []).append(
                        Oferta(partes[0], self.disciplinas[pasta], False))

        for proj in self.codigos:
            pasta = "/".join(proj.caminho.split("/")[:2])
            proj.disciplina = self.disciplinas.get(pasta)
            self.renderizar_readme_codigo(proj)
        for d in self.disciplinas.values():
            d.projetos_codigo = [p for p in self.codigos if p.disciplina is d]
            self.montar_secoes(d)

    def gerar(self) -> None:
        if self.saida.exists():
            shutil.rmtree(self.saida)
        self.saida.mkdir(parents=True)

        env = Environment(loader=FileSystemLoader(SITE / "templates"),
                          autoescape=select_autoescape(["html", "xml"]),
                          trim_blocks=True, lstrip_blocks=True)

        pubs = self.publicacoes()
        cfg = self.config
        prof = dict(cfg["professor"])
        links = dict(cfg.get("links", {}))
        if self.lattes:
            links["lattes"] = links.get("lattes") or self.lattes.get("url_lattes", "")
            orcid = links.get("orcid") or self.lattes.get("orcid", "")
            if orcid and not orcid.startswith("http"):
                orcid = "https://orcid.org/" + orcid.rsplit("/", 1)[-1]
            links["orcid"] = orcid
        def paragrafos(texto):
            return [p.strip() for p in re.split(r"\n\s*\n|(?<=\.)\s{2,}", texto or "") if p.strip()]
        bio = prof.get("bio") or (self.lattes or {}).get("resumo", "")
        paragrafos_bio = paragrafos(bio)

        semestres = sorted(self.ofertas, reverse=True)
        atual = cfg.get("semestre_atual") or (semestres[-1] if semestres else "")

        # Grupos de pesquisa e projetos: só o que está ativo aparece no site.
        # Do Lattes, o que tiver "grupo"/"group"/"laboratório" no nome é grupo; o resto é projeto.
        def ativo(p):
            situacao = str(p.get("situacao", "")).lower()
            return "andamento" in situacao or (not p.get("fim") and "conclu" not in situacao)

        def eh_grupo(p):
            return bool(re.search(r"\b(grupo|group|laborat|lab|n[uú]cleo)\b", p.get("nome", ""), re.I))

        do_lattes = [p for p in (self.lattes or {}).get("projetos", []) if ativo(p)]
        grupos = [p for p in do_lattes if eh_grupo(p)] + [p for p in (cfg.get("grupos_de_pesquisa") or []) if ativo(p)]
        andamento = [p for p in do_lattes if not eh_grupo(p)] + [p for p in (cfg.get("projetos") or []) if ativo(p)]
        # projetos com página própria: site/projetos/<pasta>/projeto.yml (+ imagens)
        for arq in sorted((SITE / "projetos").glob("*/projeto.yml")):
            dados = yaml.safe_load(arq.read_text(encoding="utf-8")) or {}
            dados["slug"] = arq.parent.name
            if ativo(dados):
                andamento.append(dados)
        grupos.sort(key=lambda p: -(p.get("inicio") or 0))
        andamento.sort(key=lambda p: -(p.get("inicio") or 0))
        totais = {
            "disciplinas": len({d.codigo for d in self.disciplinas.values()}),
            "aulas": sum(d.n_aulas for d in self.disciplinas.values()),
            "listas": sum(d.n_listas for d in self.disciplinas.values()),
            "codigos": len(self.codigos),
            "publicacoes": pubs.get("total", 0),
            "projetos": len(andamento),
            "grupos": len(grupos),
        }
        for proj in self.codigos:
            self.zipar(proj)
        self.tradutores = []
        ferramenta, ordenar_ferramentas = ferramentas_html(carregar_logos())
        instituicao = instituicoes_html()
        # formação: a do Lattes mais a de config.yml (formacao_extra), da mais recente para a mais antiga
        formacao = list((self.lattes or {}).get("formacao", [])) + list(prof.get("formacao_extra") or [])
        formacao.sort(key=lambda f: -((f.get("fim") or f.get("inicio") or 9999)
                                      if f.get("fim") or f.get("inicio") else 9999))

        for codigo, prefixo, lang_html in IDIOMAS:
            tr = Tradutor(codigo, lang_html)
            self.tradutores.append(tr)
            # biografia no idioma da página: bio_en / bio_es do config.yml; se faltar, tradução por frase
            bio_idioma = paragrafos(prof.get(f"bio_{codigo}")) if codigo != "pt" else []
            bio_idioma = bio_idioma or [tr(p) for p in paragrafos_bio]
            # disciplinas de cada semestre em ordem alfabética do nome no idioma da página (sem acentos)
            ofertas = OrderedDict((sem, sorted(ofs, key=lambda o, tr=tr: slug(tr(o.disciplina.nome))))
                                  for sem, ofs in self.ofertas.items())
            comum = dict(site=cfg["site"], prof=prof, links=links, lattes=self.lattes,
                         pubs=pubs, github=self.url_github, ramo=self.ramo,
                         tem_publicacoes=bool(pubs.get("total")), tem_grupos=bool(grupos),
                         contato=cfg.get("contato") or {},
                         hoje=date.today().isoformat(), ano=date.today().year,
                         t=tr, _=tr.ui, data=tr.data, lang=codigo, lang_html=lang_html,
                         md=lambda texto, base, tr=tr: self.inline(texto, base, tr),
                         loc=localizador(codigo, tr),
                         ferramenta=ferramenta, ordenar_ferramentas=ordenar_ferramentas,
                         instituicao=instituicao, formacao=formacao)

            def pagina(destino: str, template: str, prefixo=prefixo, comum=comum, raiz_fixa=None, **ctx):
                caminho = prefixo + destino
                # a 404 é servida em qualquer endereço, então usa caminhos a partir da raiz do domínio
                raiz = raiz_fixa if raiz_fixa is not None else "../" * caminho.count("/")
                pag = raiz + prefixo
                alternativas = [{"codigo": c, "lang": lh, "url": raiz + px + destino, "atual": c == comum["lang"],
                                 "absoluta": cfg["site"]["url"] + px + destino.removesuffix("index.html")}
                                for c, px, lh in IDIOMAS]
                html_ = env.get_template(template).render(**comum, **ctx, raiz=raiz, pag=pag, csp=CSP,
                                                          pagina_atual=destino, alternativas=alternativas)
                html_ = html_.replace("{{RAIZ}}", raiz).replace("{{PAG}}", pag)
                alvo = self.saida / caminho
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_text(html_, encoding="utf-8")
                self.paginas.append(caminho)

            pagina("index.html", "inicio.html", secao="inicio", ofertas=ofertas, semestres=semestres,
                   atual=atual, totais=totais, bio=bio_idioma,
                   codigos=self.codigos, carrossel=pubs.get("itens", []), andamento=andamento)
            pagina("sobre/index.html", "sobre.html", secao="sobre", bio=bio_idioma, totais=totais)
            pagina("disciplinas/index.html", "disciplinas.html", secao="disciplinas",
                   ofertas=ofertas, semestres=semestres, atual=atual)
            for d in self.disciplinas.values():
                ofertada_em = [s for s, ofs in self.ofertas.items() for o in ofs if o.disciplina is d]
                pagina(d.url + "index.html", "disciplina.html", secao="disciplinas", d=d,
                       ofertada_em=sorted(ofertada_em))
            pagina("projetos/index.html", "projetos.html", secao="projetos", andamento=andamento)
            for proj in [p for p in andamento if p.get("slug")]:
                pagina(f"projetos/{proj['slug']}/index.html", "projeto.html", secao="projetos", p=proj)
            if grupos:
                pagina("grupos/index.html", "grupos.html", secao="grupos", grupos=grupos)
            pagina("codigos/index.html", "codigos.html", secao="codigos", codigos=self.codigos)
            for proj in self.codigos:
                pagina(f"codigos/{proj.slug}/index.html", "codigo.html", secao="codigos", p=proj)
            if pubs:
                pagina("publicacoes/index.html", "publicacoes.html", secao="publicacoes")
            pagina("privacidade/index.html", "privacidade.html", secao="privacidade")
            if codigo == "pt":
                pagina("404.html", "404.html", secao="", raiz_fixa=urlparse(cfg["site"]["url"]).path or "/")

        if pubs:
            (self.saida / "publicacoes" / "publicacoes.bib").write_text(self.bibtex(pubs), encoding="utf-8")

        # arquivos das disciplinas, estáticos, assets e imagens dos projetos: só os aprovados no manifesto
        # (site/publicacao.yml), com o conteúdo aprovado; nada de cópia de pasta inteira
        for destino_rel, (origem, _h) in sorted(self.manifesto.destinos().items()):
            if origem in self.versionados_set:
                self.copiar_aprovado(origem, destino_rel)
        self.sitemap()
        self.redirecionamentos()
        for tr in self.tradutores:
            for f in sorted(tr.faltando):
                self.avisos.append(f"sem tradução ({tr.codigo}): {f[:90]}")

    def redirecionamentos(self) -> None:
        """Páginas nos endereços antigos (ex.: /ufc-russas-disciplinas/...) que levam ao atual."""
        base = self.config["site"]["url"].rstrip("/") + "/"
        for antigo in self.config.get("redirecionar_de") or []:
            antigo = antigo.strip("/")
            for pagina in [p for p in self.paginas if not p.endswith("404.html")]:
                raiz_rel = "../" * (antigo.count("/") + 1 + pagina.count("/"))
                destino_rel = raiz_rel + pagina
                absoluto = base + pagina.removesuffix("index.html")
                alvo = self.saida / antigo / pagina
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_text(
                    "<!DOCTYPE html>\n<html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
                    f"<meta http-equiv=\"Content-Security-Policy\" content=\"{CSP_REDIRECIONAMENTO}\">"
                    f"<title>Página movida</title><link rel=\"canonical\" href=\"{absoluto}\">"
                    "<meta name=\"robots\" content=\"noindex\">"
                    f"<meta http-equiv=\"refresh\" content=\"0; url={destino_rel}\">"
                    f"<script src=\"{raiz_rel}static/redirecionar.js\" data-destino=\"{html.escape(destino_rel)}\"></script></head>"
                    f"<body><p>Esta página mudou para <a href=\"{destino_rel}\">{absoluto}</a>.</p></body></html>\n",
                    encoding="utf-8")

    def zipar(self, proj: ProjetoCodigo) -> None:
        nome = f"{proj.slug}.zip"
        destino = self.saida / "codigos" / nome
        destino.parent.mkdir(parents=True, exist_ok=True)  # o .zip fica só na raiz; os idiomas apontam para ele
        pasta_zip = PurePosixPath(proj.caminho).name
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
            for a in ([proj.caminho] if proj.caminho in self.versionados_set else self.arquivos_em(proj.caminho)):
                rel = a[len(proj.caminho) + 1:] or PurePosixPath(a).name
                dados = (RAIZ / a).read_bytes()
                motivo = self.manifesto.problema(a, dados)
                if motivo:
                    raise SystemExit(f"Publicação bloqueada: {a} (ZIP {nome}): {motivo}")
                z.writestr(zipfile.ZipInfo(f"{pasta_zip}/{rel}", date_time=(2020, 1, 1, 0, 0, 0)), dados,
                           compress_type=zipfile.ZIP_DEFLATED)
        proj.zip_nome = nome
        proj.zip_tamanho = tamanho(destino.stat().st_size)

    def sitemap(self) -> None:
        base = self.config["site"]["url"].rstrip("/") + "/"
        urls = [base + p.removesuffix("index.html") for p in self.paginas if not p.endswith("404.html")]
        corpo = "\n".join(f"  <url><loc>{html.escape(u)}</loc></url>" for u in urls)
        (self.saida / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{corpo}\n</urlset>\n", encoding="utf-8")
        (self.saida / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n",
                                               encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", type=Path, default=RAIZ / "_site")
    ap.add_argument("--estrito", action="store_true", help="falha se houver avisos")
    args = ap.parse_args()

    c = Construtor(args.saida.resolve())
    c.preparar()
    c.gerar()
    print(f"Site gerado em {c.saida}: {len(c.paginas)} páginas, "
          f"{len(c.disciplinas)} disciplinas, {len(c.codigos)} projetos de código, "
          f"{'sem' if not c.lattes else len(c.lattes.get('publicacoes', []))} publicações do Lattes")
    for a in c.avisos:
        print(f"::warning::{a}" if "GITHUB_ACTIONS" in __import__("os").environ else f"aviso: {a}")
    return 1 if (args.estrito and c.avisos) else 0


if __name__ == "__main__":
    sys.exit(main())
