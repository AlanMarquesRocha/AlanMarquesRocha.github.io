#!/usr/bin/env python3
"""Converte o currículo Lattes (XML exportado da Plataforma Lattes) em
site/dados/lattes.json, usado pelas páginas "Sobre" e "Publicações".

Uso:
    python site/lattes.py ~/Downloads/curriculo.zip
    python site/lattes.py ~/Downloads/curriculo.xml

Rode no seu computador. O XML do Lattes traz dados pessoais (CPF,
endereço, data de nascimento...) e por isso NÃO deve ir para o
repositório: este script copia apenas uma lista fechada de campos
públicos (resumo, formação, áreas, atuação, projetos e produção
bibliográfica) para o JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

SAIDA_PADRAO = Path(__file__).resolve().parent / "dados" / "lattes.json"


def ler_xml(caminho: Path) -> ET.Element:
    if zipfile.is_zipfile(caminho):
        with zipfile.ZipFile(caminho) as z:
            nomes = [n for n in z.namelist() if n.lower().endswith(".xml")]
            if not nomes:
                sys.exit(f"Nenhum .xml dentro de {caminho}")
            dados = z.read(nomes[0])
    else:
        dados = caminho.read_bytes()
    # o Lattes não usa DTD nem entidades; recusá-los evita expansão maliciosa de entidades (XML bomb)
    if re.search(rb"<!(?:DOCTYPE|ENTITY)", dados[:4096], re.I) or b"<!ENTITY" in dados.upper():
        sys.exit("XML recusado: contém DOCTYPE/ENTITY, o que um currículo Lattes não usa.")
    # segurança (Bandit B314): DOCTYPE/ENTITY recusados antes do parse; expat atual limita expansão de entidades
    raiz = ET.fromstring(dados)  # o encoding declarado no XML (ISO-8859-1) é respeitado  # nosec B314
    if raiz.tag != "CURRICULO-VITAE":
        sys.exit("O arquivo não parece ser um currículo Lattes (raiz CURRICULO-VITAE ausente).")
    return raiz


def a(el: ET.Element | None, nome: str) -> str:
    """Atributo limpo (string vazia se não existir)."""
    if el is None:
        return ""
    valor = el.get(nome, "").replace("\u00bf", "–")  # o Lattes troca o travessão por "¿"
    return re.sub(r"\s+", " ", valor).strip()


def ano(valor: str) -> int | None:
    return int(valor) if valor.isdigit() else None


def data_lattes(valor: str) -> str:
    """DDMMAAAA -> AAAA-MM-DD."""
    if len(valor) == 8 and valor.isdigit():
        return f"{valor[4:]}-{valor[2:4]}-{valor[:2]}"
    return ""


def doi_limpo(valor: str) -> str:
    valor = valor.strip()
    valor = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", valor, flags=re.I)
    return valor


def url_limpa(valor: str) -> str:
    valor = valor.strip().strip("[]")
    if valor and not re.match(r"^https?://", valor):
        valor = "http://" + valor
    return valor if re.match(r"^https?://[^\s]+$", valor) else ""


def autores(el: ET.Element) -> list[dict]:
    lista = []
    for au in el.findall("AUTORES"):
        lista.append({
            "nome": a(au, "NOME-PARA-CITACAO").split(";")[0].strip() or a(au, "NOME-COMPLETO-DO-AUTOR"),
            "id_cnpq": a(au, "NRO-ID-CNPQ"),
            "ordem": int(a(au, "ORDEM-DE-AUTORIA") or 0),
        })
    lista.sort(key=lambda x: x["ordem"])
    return [{"nome": x["nome"], "id_cnpq": x["id_cnpq"]} for x in lista]


def pub(tipo, titulo, ano_, veiculo, basicos, extra=None, el=None):
    item = {
        "tipo": tipo,
        "titulo": titulo,
        "ano": ano(ano_),
        "veiculo": veiculo,
        "doi": doi_limpo(a(basicos, "DOI")),
        "url": url_limpa(a(basicos, "HOME-PAGE-DO-TRABALHO")),
        "idioma": a(basicos, "IDIOMA"),
        "autores": autores(el) if el is not None else [],
    }
    item.update(extra or {})
    return item


def paginas(det: ET.Element | None) -> str:
    ini, fim = a(det, "PAGINA-INICIAL"), a(det, "PAGINA-FINAL")
    return f"{ini}-{fim}" if ini and fim else ini


def producao(cv: ET.Element) -> list[dict]:
    itens: list[dict] = []
    pb = cv.find("PRODUCAO-BIBLIOGRAFICA")
    if pb is None:
        return itens

    for el in pb.iterfind("ARTIGOS-PUBLICADOS/ARTIGO-PUBLICADO"):
        b, d = el.find("DADOS-BASICOS-DO-ARTIGO"), el.find("DETALHAMENTO-DO-ARTIGO")
        itens.append(pub("artigo", a(b, "TITULO-DO-ARTIGO"), a(b, "ANO-DO-ARTIGO"),
                         a(d, "TITULO-DO-PERIODICO-OU-REVISTA"), b,
                         {"volume": a(d, "VOLUME"), "numero": a(d, "FASCICULO"),
                          "paginas": paginas(d), "issn": a(d, "ISSN")}, el))

    for el in pb.iterfind("ARTIGOS-ACEITOS-PARA-PUBLICACAO/ARTIGO-ACEITO-PARA-PUBLICACAO"):
        b, d = el.find("DADOS-BASICOS-DO-ARTIGO"), el.find("DETALHAMENTO-DO-ARTIGO")
        itens.append(pub("aceito", a(b, "TITULO-DO-ARTIGO"), a(b, "ANO-DO-ARTIGO"),
                         a(d, "TITULO-DO-PERIODICO-OU-REVISTA"), b, None, el))

    for el in pb.iterfind("TRABALHOS-EM-EVENTOS/TRABALHO-EM-EVENTOS"):
        b, d = el.find("DADOS-BASICOS-DO-TRABALHO"), el.find("DETALHAMENTO-DO-TRABALHO")
        natureza = a(b, "NATUREZA")  # COMPLETO, RESUMO, RESUMO_EXPANDIDO
        itens.append(pub("evento", a(b, "TITULO-DO-TRABALHO"), a(b, "ANO-DO-TRABALHO"),
                         a(d, "NOME-DO-EVENTO") or a(d, "TITULO-DOS-ANAIS-OU-PROCEEDINGS"), b,
                         {"natureza": natureza.replace("_", " ").lower(),
                          "local": a(d, "CIDADE-DO-EVENTO"), "paginas": paginas(d)}, el))

    for el in pb.iterfind("LIVROS-E-CAPITULOS/LIVROS-PUBLICADOS-OU-ORGANIZADOS/LIVRO-PUBLICADO-OU-ORGANIZADO"):
        b, d = el.find("DADOS-BASICOS-DO-LIVRO"), el.find("DETALHAMENTO-DO-LIVRO")
        itens.append(pub("livro", a(b, "TITULO-DO-LIVRO"), a(b, "ANO"), a(d, "NOME-DA-EDITORA"), b,
                         {"isbn": a(d, "ISBN")}, el))

    for el in pb.iterfind("LIVROS-E-CAPITULOS/CAPITULOS-DE-LIVROS-PUBLICADOS/CAPITULO-DE-LIVRO-PUBLICADO"):
        b, d = el.find("DADOS-BASICOS-DO-CAPITULO"), el.find("DETALHAMENTO-DO-CAPITULO")
        itens.append(pub("capitulo", a(b, "TITULO-DO-CAPITULO-DO-LIVRO"), a(b, "ANO"),
                         a(d, "TITULO-DO-LIVRO"), b,
                         {"editora": a(d, "NOME-DA-EDITORA"), "paginas": paginas(d),
                          "isbn": a(d, "ISBN")}, el))

    pt = cv.find("PRODUCAO-TECNICA")
    if pt is not None:
        for el in pt.iterfind("SOFTWARE"):
            b = el.find("DADOS-BASICOS-DO-SOFTWARE")
            itens.append(pub("software", a(b, "TITULO-DO-SOFTWARE"), a(b, "ANO"), "", b, None, el))

    itens = [i for i in itens if i["titulo"]]
    itens.sort(key=lambda i: (-(i["ano"] or 0), i["titulo"].lower()))
    return itens


NIVEIS = [
    ("POS-DOUTORADO", "Pós-doutorado"),
    ("DOUTORADO", "Doutorado"),
    ("MESTRADO", "Mestrado"),
    ("MESTRADO-PROFISSIONALIZANTE", "Mestrado profissional"),
    ("ESPECIALIZACAO", "Especialização"),
    ("GRADUACAO", "Graduação"),
]


def formacao(dg: ET.Element) -> list[dict]:
    fa = dg.find("FORMACAO-ACADEMICA-TITULACAO")
    lista = []
    if fa is None:
        return lista
    for tag, rotulo in NIVEIS:
        for el in fa.findall(tag):
            lista.append({
                "nivel": rotulo,
                "curso": a(el, "NOME-CURSO"),
                "instituicao": a(el, "NOME-INSTITUICAO"),
                "inicio": ano(a(el, "ANO-DE-INICIO")),
                "fim": ano(a(el, "ANO-DE-CONCLUSAO") or a(el, "ANO-DE-TERMINO")),
                "situacao": a(el, "STATUS-DO-CURSO").replace("_", " ").lower(),
                "titulo": a(el, "TITULO-DA-DISSERTACAO-TESE")
                          or a(el, "TITULO-DO-TRABALHO-DE-CONCLUSAO-DE-CURSO")
                          or a(el, "TITULO-DO-TRABALHO"),
                "orientador": a(el, "NOME-COMPLETO-DO-ORIENTADOR") or a(el, "NOME-DO-ORIENTADOR"),
            })
    lista.sort(key=lambda f: -(f["fim"] or f["inicio"] or 9999))
    return lista


def areas(dg: ET.Element) -> list[str]:
    vistas, lista = set(), []
    for el in dg.iterfind("AREAS-DE-ATUACAO/AREA-DE-ATUACAO"):
        partes = [a(el, k) for k in ("NOME-DA-AREA-DO-CONHECIMENTO",
                                     "NOME-DA-SUB-AREA-DO-CONHECIMENTO",
                                     "NOME-DA-ESPECIALIDADE")]
        texto = " › ".join(p for p in partes if p)
        if texto and texto not in vistas:
            vistas.add(texto)
            lista.append(texto)
    return lista


def atuacao_e_projetos(dg: ET.Element) -> tuple[list[dict], list[dict]]:
    atuacoes, projetos = [], []
    for ap in dg.iterfind("ATUACOES-PROFISSIONAIS/ATUACAO-PROFISSIONAL"):
        inst = a(ap, "NOME-INSTITUICAO")
        for v in ap.findall("VINCULOS"):
            atuacoes.append({
                "instituicao": inst,
                "vinculo": (a(v, "OUTRO-VINCULO-INFORMADO") or a(v, "TIPO-DE-VINCULO").replace("_", " ").title()),
                "cargo": a(v, "OUTRO-ENQUADRAMENTO-FUNCIONAL-INFORMADO") or a(v, "ENQUADRAMENTO-FUNCIONAL").replace("_", " ").title(),
                "inicio": ano(a(v, "ANO-INICIO")),
                "fim": ano(a(v, "ANO-FIM")),
            })
        for pp in ap.iterfind(".//PARTICIPACAO-EM-PROJETO/PROJETO-DE-PESQUISA"):
            projetos.append({
                "nome": a(pp, "NOME-DO-PROJETO"),
                "natureza": a(pp, "NATUREZA").replace("_", " ").lower(),
                "situacao": a(pp, "SITUACAO").replace("_", " ").lower(),
                "inicio": ano(a(pp, "ANO-INICIO")),
                "fim": ano(a(pp, "ANO-FIM")),
                "instituicao": inst,
                "descricao": a(pp, "DESCRICAO-DO-PROJETO"),
            })
    atuacoes.sort(key=lambda x: (x["fim"] is not None, -(x["fim"] or 0), -(x["inicio"] or 0)))
    projetos.sort(key=lambda x: (x["fim"] is not None, -(x["inicio"] or 0)))
    # remove projetos repetidos (o Lattes repete o projeto em cada vínculo)
    unicos, vistos = [], set()
    for p in projetos:
        if p["nome"] and p["nome"] not in vistos:
            vistos.add(p["nome"])
            unicos.append(p)
    return atuacoes, unicos


def converter(raiz: ET.Element) -> dict:
    dg = raiz.find("DADOS-GERAIS")
    if dg is None:
        sys.exit("Currículo sem DADOS-GERAIS.")
    resumo = dg.find("RESUMO-CV")
    atuacoes, projetos = atuacao_e_projetos(dg)
    id_lattes = a(raiz, "NUMERO-IDENTIFICADOR")
    return {
        "gerado_em": date.today().isoformat(),
        "atualizado_no_lattes": data_lattes(a(raiz, "DATA-ATUALIZACAO")),
        "id_lattes": id_lattes,
        "url_lattes": f"https://lattes.cnpq.br/{id_lattes}" if id_lattes else "",
        "orcid": a(dg, "ORCID-ID"),
        "nome": a(dg, "NOME-COMPLETO"),
        "nomes_em_citacoes": [n.strip() for n in a(dg, "NOME-EM-CITACOES-BIBLIOGRAFICAS").split(";") if n.strip()],
        "resumo": a(resumo, "TEXTO-RESUMO-CV-RH"),
        "resumo_en": a(resumo, "TEXTO-RESUMO-CV-RH-EN"),
        "formacao": formacao(dg),
        "areas": areas(dg),
        "atuacao": atuacoes,
        "projetos": projetos,
        "publicacoes": producao(raiz),
    }


def aplicar_ajustes(dados: dict) -> list[str]:
    """Correções definidas em site/config.yml (lattes_ajustes) sem alterar o Lattes."""
    import yaml
    cfg = yaml.safe_load((Path(__file__).resolve().parent / "config.yml").read_text(encoding="utf-8"))
    feitos = []
    for aj in (cfg.get("lattes_ajustes") or {}).get("formacao", []):
        campo = aj.get("campo", "titulo")
        for f in dados.get("formacao", []):
            if f.get(campo) == aj.get("de"):
                f[campo] = aj["para"]
                feitos.append(f"formação ({campo}): {aj['de']} -> {aj['para']}")
    for aj in (cfg.get("lattes_ajustes") or {}).get("atuacao", []):
        for v in dados.get("atuacao", []):
            if v.get("instituicao") == aj.get("instituicao") and v.get("cargo") == aj.get("de"):
                v["cargo"] = aj["para"]
                feitos.append(f"{v['instituicao']}: {aj['de']} -> {aj['para']}")
    return feitos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arquivo", type=Path, nargs="?", help="XML ou ZIP exportado do Lattes")
    ap.add_argument("--so-ajustes", action="store_true",
                    help="só reaplica lattes_ajustes do config.yml no lattes.json existente")
    ap.add_argument("-o", "--saida", type=Path, default=SAIDA_PADRAO)
    args = ap.parse_args()

    if args.so_ajustes:
        dados = json.loads(args.saida.read_text(encoding="utf-8"))
        feitos = aplicar_ajustes(dados)
        args.saida.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Ajustes aplicados: " + ("; ".join(feitos) or "nenhum"))
        return
    if not args.arquivo:
        ap.error("informe o XML/ZIP do Lattes (ou use --so-ajustes)")
    dados = converter(ler_xml(args.arquivo.expanduser()))
    for f in aplicar_ajustes(dados):
        print(f"  ajuste: {f}")
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    contagem: dict[str, int] = {}
    for p in dados["publicacoes"]:
        contagem[p["tipo"]] = contagem.get(p["tipo"], 0) + 1
    print(f"Gerado {args.saida}")
    print(f"  {dados['nome']} · Lattes atualizado em {dados['atualizado_no_lattes'] or '?'}")
    print(f"  formação: {len(dados['formacao'])} · áreas: {len(dados['areas'])} · projetos: {len(dados['projetos'])}")
    print("  publicações: " + (", ".join(f"{k}={v}" for k, v in sorted(contagem.items())) or "nenhuma"))


if __name__ == "__main__":
    main()
