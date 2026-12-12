"""Manifesto de publicação: a lista dos arquivos aprovados para ir ao site, com o SHA-256 de cada um.

O gerador (build.py) só copia ou empacota arquivos que estejam no manifesto com o mesmo conteúdo
aprovado; o verificador do artefato (checar.py artefato) recusa qualquer arquivo que não venha dele
ou que não seja uma página gerada. Arquivo novo ou alterado precisa ser revisado e aprovado:

    make materiais            # mostra o que mudou e verifica o conteúdo
    make aprovar-materiais    # grava site/publicacao.yml (revise o diff antes do commit)
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

import yaml

SITE = Path(__file__).resolve().parent
RAIZ = SITE.parent
ARQUIVO = SITE / "publicacao.yml"

CLASSES = ("material", "assets", "estatico", "imagens_projetos")
SEMESTRE = re.compile(r"^\d{4}\.\d/")
IMAGENS = {".jpg", ".jpeg", ".png", ".webp", ".svg"}
CABECALHO = """\
# Manifesto de publicação: arquivos aprovados para o site, com o SHA-256 do conteúdo aprovado.
# Não edite à mão. Para aprovar arquivos novos ou alterados, depois de revisá-los:
#   make materiais           (lista o que mudou e verifica o conteúdo)
#   make aprovar-materiais   (grava este arquivo; confira o diff antes do commit)
# Classes: material = pastas de semestre (PDFs, códigos, imagens; READMEs entram nos ZIPs),
#          assets = assets/, estatico = site/static/, imagens_projetos = imagens de site/projetos/<projeto>/
"""


def sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def classe_de(caminho: str) -> str | None:
    """Classe de publicação de um caminho do repositório (None = não é publicado como arquivo)."""
    p = PurePosixPath(caminho)
    if SEMESTRE.match(caminho):
        return "material"
    if caminho.startswith("assets/"):
        return "assets"
    if caminho.startswith("site/static/"):
        return "estatico"
    if (len(p.parts) == 4 and p.parts[:2] == ("site", "projetos") and p.suffix.lower() in IMAGENS):
        return "imagens_projetos"
    return None


def destino(caminho: str) -> str | None:
    """Caminho do arquivo dentro de _site (None = não é copiado, só entra em ZIP ou vira página)."""
    p = PurePosixPath(caminho)
    classe = classe_de(caminho)
    if classe == "material":
        return None if p.name in ("README.md", ".gitkeep") else caminho
    if classe == "assets":
        return f"static/{p.name}"
    if classe == "estatico":
        return "static/" + caminho[len("site/static/"):]
    if classe == "imagens_projetos":
        return f"projetos/{p.parts[2]}/{p.name}"
    return None


def caminho_seguro(caminho: str) -> bool:
    p = PurePosixPath(caminho)
    return bool(caminho) and not p.is_absolute() and ".." not in p.parts and "\\" not in caminho \
        and not any(parte.startswith(".git") and parte != ".gitkeep" for parte in p.parts)


class Manifesto:
    def __init__(self, aprovados: dict[str, str]):
        self.aprovados = aprovados                      # caminho -> sha256
        self.hashes = set(aprovados.values())

    @classmethod
    def carregar(cls, texto: str | None = None) -> "Manifesto":
        if texto is None:
            if not ARQUIVO.exists():
                raise SystemExit(f"Manifesto ausente: {ARQUIVO.relative_to(RAIZ)} (rode make aprovar-materiais)")
            texto = ARQUIVO.read_text(encoding="utf-8")
        dados = yaml.safe_load(texto) or {}
        aprovados: dict[str, str] = {}
        for classe in CLASSES:
            for caminho, h in (dados.get(classe) or {}).items():
                if not caminho_seguro(caminho) or classe_de(caminho) != classe \
                        or not re.fullmatch(r"[0-9a-f]{64}", str(h)):
                    raise SystemExit(f"Manifesto inválido: entrada {caminho!r} em {classe}")
                aprovados[caminho] = h
        extras = set(dados) - set(CLASSES) - {"versao"}
        if extras:
            raise SystemExit(f"Manifesto inválido: seções inesperadas {sorted(extras)}")
        destinos = [d for d in map(destino, aprovados) if d]
        if len(destinos) != len(set(destinos)):
            raise SystemExit("Manifesto inválido: dois arquivos aprovados vão para o mesmo destino")
        return cls(aprovados)

    def problema(self, caminho: str, dados: bytes) -> str | None:
        """None se o arquivo está aprovado com este conteúdo; senão, o motivo."""
        if caminho not in self.aprovados:
            return "arquivo não aprovado para publicação"
        if sha256(dados) != self.aprovados[caminho]:
            return "conteúdo diferente do aprovado"
        return None

    def destinos(self) -> dict[str, tuple[str, str]]:
        """destino em _site -> (caminho de origem, sha256)."""
        return {d: (c, h) for c, h in self.aprovados.items() if (d := destino(c))}


def gerar(arquivos: dict[str, bytes]) -> str:
    """Texto do manifesto para os arquivos dados (caminho -> conteúdo)."""
    secoes: dict[str, dict[str, str]] = {c: {} for c in CLASSES}
    for caminho in sorted(arquivos):
        classe = classe_de(caminho)
        if classe:
            secoes[classe][caminho] = sha256(arquivos[caminho])
    corpo = yaml.safe_dump({"versao": 1, **secoes}, allow_unicode=True, sort_keys=False, width=200)
    return CABECALHO + corpo
