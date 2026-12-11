"""Regras de segurança do conteúdo publicado (usadas por checar.py e pelos testes).

Verifica o CONTEÚDO dos arquivos versionados, não só os nomes:
  - segredos (chaves privadas e tokens de serviços conhecidos) em qualquer arquivo de texto;
  - dados pessoais de estudantes em textos e PDFs: CPF válido, matrícula com número, e-mail @alu.ufc.br;
  - tipos de arquivo permitidos nas pastas públicas, tamanho máximo e links simbólicos;
  - SVGs com script, atributos de evento ou referências externas.

Os relatórios mostram só o arquivo e o tipo de problema, nunca o valor encontrado.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

# extensões aceitas nas pastas de conteúdo (semestres e assets); o resto bloqueia a publicação
EXTENSOES_PERMITIDAS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".py", ".md", ".txt",
                        ".ttf", ".otf", ".woff", ".woff2", ".gitkeep"}
TAMANHO_MAXIMO = 25 * 1024 * 1024          # 25 MB por arquivo
TAMANHO_TEXTO = 2 * 1024 * 1024            # arquivos de texto maiores que isso não são lidos como texto

SEGREDOS = {
    "chave privada": re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"),
    "token do GitHub": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b"),
    "chave da AWS": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "chave do Google": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "token do Slack": re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b"),
    "chave da OpenAI/Anthropic": re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32,}\b"),
}

CPF = re.compile(r"\b(\d{3})\.(\d{3})\.(\d{3})-(\d{2})\b")
MATRICULA = re.compile(r"matr[ií]cula\s*(?:n[º°o.]*\s*)?[:\-]?\s*\d{5,}", re.I)
EMAIL_ALUNO = re.compile(r"[A-Za-z0-9._%+\-]+@alu\.ufc\.br\b", re.I)

SVG_ATIVO = re.compile(r"<script|\son[a-z]+\s*=|(?:xlink:)?href\s*=\s*[\"']\s*(?:https?:|javascript:|data:)|<foreignObject", re.I)


def cpf_valido(digitos: str) -> bool:
    """CPF com dígitos verificadores corretos (evita falso positivo com números quaisquer)."""
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False
    nums = [int(d) for d in digitos]
    for n in (9, 10):
        soma = sum(nums[i] * (n + 1 - i) for i in range(n))
        dv = (soma * 10) % 11 % 10
        if dv != nums[n]:
            return False
    return True


def segredos_em(texto: str) -> list[str]:
    return [nome for nome, rx in SEGREDOS.items() if rx.search(texto)]


def dados_pessoais_em(texto: str) -> list[str]:
    achados = []
    if any(cpf_valido("".join(m.groups())) for m in CPF.finditer(texto)):
        achados.append("CPF")
    if MATRICULA.search(texto):
        achados.append("matrícula de estudante")
    if EMAIL_ALUNO.search(texto):
        achados.append("e-mail institucional de estudante")
    return achados


def svg_ativo(texto: str) -> bool:
    return bool(SVG_ATIVO.search(texto))


def texto_de_pdf(dados: bytes) -> str:
    """Texto de um PDF (pypdf). Falha de leitura vira exceção: quem chama decide bloquear."""
    import io
    import logging
    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # avisos de PDFs malformados não poluem o relatório
    leitor = PdfReader(io.BytesIO(dados))
    partes = [pagina.extract_text() or "" for pagina in leitor.pages]
    meta = leitor.metadata or {}
    partes += [str(v) for v in meta.values() if v]
    return "\n".join(partes)


def e_conteudo_publico(caminho: str) -> bool:
    """Arquivos das pastas de semestre e de assets (os que vão para o site)."""
    primeiro = caminho.split("/")[0]
    return bool(re.fullmatch(r"\d{4}\.\d", primeiro)) or primeiro == "assets"


def verificar_arquivo(caminho: str, dados: bytes, modo_git: str = "100644") -> list[str]:
    """Problemas de um arquivo versionado (lista vazia = ok). Nunca inclui o conteúdo encontrado."""
    problemas = []
    nome = PurePosixPath(caminho).name
    ext = PurePosixPath(caminho).suffix.lower() or ("." + nome.lstrip(".") if nome.startswith(".") else "")

    if modo_git == "120000":
        return ["link simbólico não é permitido"]
    if len(dados) > TAMANHO_MAXIMO:
        problemas.append(f"arquivo maior que {TAMANHO_MAXIMO // (1024 * 1024)} MB")
    if e_conteudo_publico(caminho) and ext not in EXTENSOES_PERMITIDAS:
        problemas.append(f"tipo de arquivo não permitido no conteúdo público ({ext or 'sem extensão'})")

    if ext == ".pdf":
        try:
            texto = texto_de_pdf(dados)
        except Exception:  # PDF que não pode ser lido não pode ser verificado
            return problemas + ["PDF ilegível: revise manualmente antes de publicar"]
        if len(texto.strip()) < 50:
            problemas.append("PDF sem texto legível (imagem escaneada?): revise manualmente antes de publicar")
        problemas += [f"possível {d}" for d in dados_pessoais_em(texto)]
        problemas += [f"possível {s}" for s in segredos_em(texto)]
        return problemas

    if len(dados) <= TAMANHO_TEXTO and b"\x00" not in dados[:4096]:
        texto = dados.decode("utf-8", errors="ignore")
        problemas += [f"possível {s}" for s in segredos_em(texto)]
        if e_conteudo_publico(caminho):
            problemas += [f"possível {d}" for d in dados_pessoais_em(texto)]
        if ext == ".svg" and svg_ativo(texto):
            problemas.append("SVG com script, evento ou referência externa")
    return problemas


# ---------------------------------------------------------------------------
# HTML vindo de Markdown (READMEs dos projetos de código): só elementos e atributos necessários
# ---------------------------------------------------------------------------
TAGS_PERMITIDAS = {"h2", "h3", "h4", "h5", "h6", "p", "br", "hr", "ul", "ol", "li", "strong", "em", "b", "i",
                   "code", "pre", "blockquote", "table", "thead", "tbody", "tr", "th", "td", "a", "img", "del", "sup", "sub"}
ATRIBUTOS_PERMITIDOS = {"a": {"href", "title"}, "img": {"src", "alt", "title", "width", "height"},
                        "th": {"align"}, "td": {"align"}, "ol": {"start"}}
ESQUEMAS_PERMITIDOS = {"http", "https", "mailto"}


def sanitizar_html(html_texto: str) -> str:
    """Remove scripts, atributos de evento, estilos e esquemas de URL não permitidos (nh3/ammonia)."""
    import nh3
    return nh3.clean(html_texto, tags=TAGS_PERMITIDAS, attributes=ATRIBUTOS_PERMITIDOS,
                     url_schemes=ESQUEMAS_PERMITIDOS, link_rel="noopener noreferrer", strip_comments=True)


def url_externa_permitida(href: str) -> bool:
    return bool(re.match(r"^(https?:|mailto:)", href, re.I))
