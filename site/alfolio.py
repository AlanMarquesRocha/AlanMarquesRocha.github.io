#!/usr/bin/env python3
"""Prepara uma cópia do tema al-folio com o conteúdo deste repositório.

O tema NÃO fica no repositório: o GitHub Actions baixa uma versão fixa do
al-folio, este script troca o conteúdo de demonstração pelo nosso e o
Jekyll gera o site.

    python site/alfolio.py --tema caminho/do/al-folio

Reaproveita a leitura feita por site/build.py (READMEs, arquivos, Lattes).
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

RAIZ = build.RAIZ

# demonstração do tema que sai antes de pôr o nosso conteúdo
REMOVER = ["_pages", "_projects", "_teachings", "_news", "_posts", "_books", "_bibliography",
           "assets/pdf", "assets/jupyter", "assets/video", "assets/audio", "assets/html",
           "assets/plotly", "assets/json"]
DADOS_VAZIOS = ["coauthors.yml", "venues.yml", "repositories.yml", "citations.yml", "cv.yml"]


def fm(dados: dict) -> str:
    return "---\n" + yaml.safe_dump(dados, allow_unicode=True, sort_keys=False, width=1000) + "---\n"


def bruto(texto: str) -> str:
    """Impede o Liquid de interpretar chaves que existam no conteúdo."""
    return "{% raw %}" + texto + "{% endraw %}"


class AlFolio:
    def __init__(self, tema: Path):
        self.tema = tema
        self.c = build.Construtor(tema / "_site-nao-usado")
        self.c.preparar()
        self.cfg = self.c.config
        url = self.cfg["site"]["url"].rstrip("/")
        m = re.match(r"(https?://[^/]+)(/.*)?$", url)
        self.host, self.base = m.group(1), (m.group(2) or "")
        self.pubs = self.c.publicacoes()
        self.lattes = self.c.lattes or {}

    # ------------------------------------------------------------------
    def url(self, caminho: str) -> str:
        return f"{self.base}/{caminho.lstrip('/')}"

    def resolver_raiz(self, texto: str) -> str:
        texto = texto.replace("{{RAIZ}}", self.base + "/")
        # páginas do nosso gerador -> páginas equivalentes no al-folio
        return texto

    # ------------------------------------------------------------------
    def limpar(self) -> None:
        for p in REMOVER:
            alvo = self.tema / p
            if alvo.is_dir():
                shutil.rmtree(alvo)
            alvo.mkdir(parents=True, exist_ok=True)
        img = self.tema / "assets" / "img"
        if img.is_dir():
            for f in img.rglob("*"):
                if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif"}:
                    f.unlink()
        for nome in DADOS_VAZIOS:
            arq = self.tema / "_data" / nome
            if arq.exists():
                arq.write_text("", encoding="utf-8")

    def configurar(self) -> None:
        base = yaml.safe_load((self.tema / "_config.yml").read_text(encoding="utf-8"))
        prof = self.cfg["professor"]
        partes = prof["nome"].split()
        nomes_cit = self.lattes.get("nomes_em_citacoes", [])
        sobrenome = partes[-1]
        sobrenomes = sorted({build.nome_legivel(n).split(",")[0].strip() for n in nomes_cit if "," in n} | {sobrenome})
        iniciais = {build.nome_legivel(n).split(",", 1)[1].strip() for n in nomes_cit if "," in n}
        iniciais |= {partes[0], f"{partes[0]} {partes[1]}", f"{partes[0][0]}.", f"{partes[0][0]}. {partes[1][0]}.",
                     f"{partes[0]} {partes[1][0]}."}
        iniciais = sorted(iniciais)
        override = {
            "title": self.cfg["site"]["titulo"],
            "first_name": partes[0],
            "middle_name": " ".join(partes[1:-1]),
            "last_name": sobrenome,
            "description": self.cfg["site"]["descricao"],
            "footer_text": (f"{prof['instituicao']}. Materiais sob licença MIT. "
                            f"<a href=\"{self.c.url_github}\">Repositório no GitHub</a>."),
            "keywords": "aprendizado de máquina, inteligência artificial, visão computacional, UFC Russas",
            "lang": "pt-BR",
            "icon": "📘",
            "url": self.host,
            "baseurl": self.base,
            "last_updated": True,
            "contact_note": "",
            "blog_name": "",
            "enable_navbar_social": False,
            "enable_project_categories": False,
            "enable_publication_thumbnails": False,
            "max_author_limit": 6,
            "search_enabled": True,
            # recursos de demonstração do tema que buscam dados externos
            "external_sources": [],
            "jekyll_get_json": [],
            "disqus_shortname": "",
            "related_blog_posts": {"enabled": False, "max_related": 0},
            "pagination": {"enabled": False},
            "exclude": list(dict.fromkeys((base.get("exclude") or []) + [
                "AGENTS.md", "CLAUDE.md", ".claude", ".codex", ".gemini", ".agents", "test/",
                ".devcontainer", "_site-nao-usado", "requirements.txt", "lighthouse_results/"])),
            "scholar": {**(base.get("scholar") or {}),
                        "last_name": sobrenomes,
                        "first_name": iniciais,
                        "locale": "pt-BR"},
        }
        (self.tema / "_config.site.yml").write_text(
            "# Gerado por site/alfolio.py a partir de site/config.yml — não edite aqui.\n"
            + yaml.safe_dump(override, allow_unicode=True, sort_keys=False, width=1000),
            encoding="utf-8")

        links = self.cfg.get("links", {})
        socials = {}
        if self.lattes.get("id_lattes"):
            socials["lattes_id"] = self.lattes["id_lattes"]
        orcid = links.get("orcid") or self.lattes.get("orcid", "")
        if orcid:
            socials["orcid_id"] = orcid.rsplit("/", 1)[-1]
        if links.get("scholar"):
            m = re.search(r"user=([\w-]+)", links["scholar"])
            if m:
                socials["scholar_userid"] = m.group(1)
        socials["github_username"] = self.cfg["repositorio"]["usuario"]
        if prof.get("email"):
            socials["email"] = prof["email"]
        (self.tema / "_data" / "socials.yml").write_text(
            yaml.safe_dump(socials, allow_unicode=True, sort_keys=False), encoding="utf-8")

    # ------------------------------------------------------------------
    def materiais(self) -> None:
        for p in self.c.versionados:
            if build.SEMESTRE_RE.match(p.split("/")[0]) and PurePosixPath(p).name not in ("README.md", ".gitkeep"):
                alvo = self.tema / p
                alvo.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(RAIZ / p, alvo)
        for p in self.c.versionados:
            if p.startswith("assets/"):
                destino = self.tema / "assets" / "img" / PurePosixPath(p).name
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(RAIZ / p, destino)
        foto = self.cfg["professor"].get("foto")
        if foto and (build.SITE / "static" / foto).exists():
            shutil.copy2(build.SITE / "static" / foto, self.tema / "assets" / "img" / foto)

    def bibliografia(self) -> None:
        bib = self.c.bibtex(self.pubs, extra_campos={
            "artigo": {"selected": "true", "bibtex_show": "true"},
            "aceito": {"bibtex_show": "true"},
            "evento": {"bibtex_show": "true"},
            "livro": {"bibtex_show": "true"},
            "capitulo": {"bibtex_show": "true"},
            "software": {"bibtex_show": "true"},
        }) if self.pubs else ""
        (self.tema / "_bibliography" / "papers.bib").write_text(bib, encoding="utf-8")
        pdf = self.tema / "assets" / "bib"
        pdf.mkdir(parents=True, exist_ok=True)
        (pdf / "publicacoes.bib").write_text(self.c.bibtex(self.pubs) if self.pubs else "", encoding="utf-8")

    # ------------------------------------------------------------------
    def pagina_sobre(self) -> None:
        prof = self.cfg["professor"]
        bio = prof.get("bio") or self.lattes.get("resumo", "")
        foto = prof.get("foto") or ""
        atual = self.cfg.get("semestre_atual", "")
        disc_atuais = [o.disciplina for o in self.c.ofertas.get(atual, [])]

        corpo = [bio, ""]
        if self.lattes.get("areas"):
            corpo += ["### Áreas de atuação", ""]
            corpo += [f"- {a}" for a in self.lattes["areas"]] + [""]
        if self.lattes.get("formacao"):
            corpo += ["### Formação acadêmica", ""]
            for f in self.lattes["formacao"]:
                periodo = f"{f['inicio'] or ''}–{f['fim'] or 'em andamento'}"
                linha = f"- **{f['nivel']}{' em ' + f['curso'] if f['curso'] else ''}**, {f['instituicao']} ({periodo})"
                if f.get("titulo"):
                    linha += f"  \n  <small><em>{html.escape(f['titulo'])}</em></small>"
                corpo.append(linha)
            corpo.append("")
        if disc_atuais:
            corpo += [f"### Disciplinas em {atual}", ""]
            for d in disc_atuais:
                corpo.append(f"- [{d.codigo} · {d.nome}]({{{{ '/disciplinas/{d.semestre}/{d.slug}/' | relative_url }}}})"
                             f" — {d.curso}")
            corpo += ["", "Todos os semestres em [disciplinas]({{ '/disciplinas/' | relative_url }}).", ""]

        dados = {
            "layout": "about",
            "title": "sobre",
            "permalink": "/",
            "subtitle": f"{prof['cargo']} · {prof['instituicao']}",
            "profile": {"align": "right", "image": foto or None, "image_circular": True},
            "selected_papers": bool(self.pubs),
            "social": True,
            "announcements": {"enabled": False},
            "latest_posts": {"enabled": False},
        }
        if not foto:
            dados.pop("profile")
        (self.tema / "_pages" / "about.md").write_text(fm(dados) + "\n".join(corpo) + "\n", encoding="utf-8")

    def pagina_publicacoes(self) -> None:
        if not self.pubs:
            return
        atualizado = build.data_br(self.lattes.get("atualizado_no_lattes", ""))
        dados = {"layout": "page", "permalink": "/publicacoes/", "title": "publicações",
                 "description": f"Produção registrada no Currículo Lattes"
                                + (f" (atualizado em {atualizado})" if atualizado else "") + ".",
                 "nav": True, "nav_order": 2}
        corpo = ("<p><a href=\"{{ '/assets/bib/publicacoes.bib' | relative_url }}\" download>"
                 "Baixar todas em BibTeX</a></p>\n\n"
                 "{% include bib_search.liquid %}\n\n<div class=\"publications\">\n\n"
                 "{% bibliography %}\n\n</div>\n")
        (self.tema / "_pages" / "publications.md").write_text(fm(dados) + corpo, encoding="utf-8")

    def tabela(self, sec: build.Secao) -> str:
        cab = "".join(f"<th scope=\"col\">{html.escape(c)}</th>" for c in sec.cabecalho)
        linhas = "".join("<tr>" + "".join(f"<td>{self.resolver_raiz(str(c))}</td>" for c in l) + "</tr>"
                         for l in sec.linhas)
        return (f"<h2 id=\"{sec.id}\">{html.escape(sec.titulo)}</h2>\n"
                f"<div class=\"table-responsive\"><table class=\"table table-sm table-hover materiais\">"
                f"<thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table></div>\n")

    def paginas_disciplinas(self) -> None:
        dados = {"layout": "page", "permalink": "/disciplinas/", "title": "disciplinas",
                 "description": "Slides, listas de exercícios, projetos práticos e códigos, por semestre letivo.",
                 "nav": True, "nav_order": 3}
        (self.tema / "_pages" / "disciplinas.md").write_text(
            fm(dados) + "{% include courses.liquid %}\n", encoding="utf-8")

        for semestre, ofertas in self.c.ofertas.items():
            for o in ofertas:
                d = o.disciplina
                meta = " · ".join(x for x in (d.codigo, d.curso, d.ch, d.carater) if x)
                fmd = {"layout": "course", "title": d.nome, "year": semestre, "term": meta,
                       "description": self.resumo_disciplina(d, o),
                       "permalink": f"/disciplinas/{semestre}/{d.slug}/",
                       "course_id": f"{semestre}-{d.slug}"}
                if o.compartilhada:
                    corpo = (f"<p>O material desta disciplina é o mesmo do semestre {d.semestre}: "
                             f"<a href=\"{self.url(d.url)}\">{html.escape(d.codigo)} · {html.escape(d.nome)} ({d.semestre})</a>.</p>")
                else:
                    ficha = "".join(f"<tr><th scope=\"row\">{html.escape(k)}</th><td>{self.resolver_raiz(str(v))}</td></tr>"
                                    for k, v in d.info.items())
                    corpo = f"<table class=\"table table-sm ficha\"><tbody>{ficha}</tbody></table>\n"
                    if d.secoes:
                        corpo += "".join(self.tabela(s) for s in d.secoes)
                    else:
                        corpo += "<p><em>Materiais em preparação: slides, listas e códigos serão publicados aqui ao longo do semestre.</em></p>"
                    corpo += (f"<p class=\"text-muted\"><a href=\"{self.c.url_github}/tree/{self.c.ramo}/{d.pasta}\">Ver pasta no GitHub</a>"
                              + (f" · última atualização em {build.data_br(d.atualizado)}" if d.atualizado else "") + "</p>")
                nome = f"{semestre}-{d.slug}.html"
                (self.tema / "_teachings" / nome).write_text(fm(fmd) + bruto(corpo) + "\n", encoding="utf-8")

    @staticmethod
    def resumo_disciplina(d, o) -> str:
        if o.compartilhada:
            return f"Material compartilhado com {d.semestre}."
        if not d.secoes:
            return "Materiais em preparação."
        n = [(d.n_aulas, "aula", "aulas"), (d.n_listas, "lista", "listas"),
             (len(d.projetos_codigo), "código", "códigos")]
        return " · ".join(f"{q} {um if q == 1 else varios}" for q, um, varios in n if q)

    def paginas_codigos(self) -> None:
        original = (self.tema / "_pages" / "projects.md")
        corpo_original = ""
        # o _pages original foi limpo; usamos o layout padrão de cartões do tema
        dados = {"layout": "page", "permalink": "/codigos/", "title": "códigos",
                 "description": "Código-base de projetos práticos e listas de programação.",
                 "nav": True, "nav_order": 4, "horizontal": False}
        corpo_original = (
            "<div class=\"projects\">\n"
            "{% assign sorted_projects = site.projects | sort: 'importance' %}\n"
            "<div class=\"row row-cols-1 row-cols-md-3\">\n"
            "{% for project in sorted_projects %}{% include projects.liquid %}{% endfor %}\n"
            "</div>\n</div>\n")
        original.write_text(fm(dados) + corpo_original, encoding="utf-8")

        destino_zip = self.tema / "assets" / "codigos"
        destino_zip.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(self.c.codigos, start=1):
            nome_zip = f"{p.slug}.zip"
            with zipfile.ZipFile(destino_zip / nome_zip, "w", zipfile.ZIP_DEFLATED) as z:
                pasta = PurePosixPath(p.caminho).name
                for a in ([p.caminho] if p.caminho in self.c.versionados_set else self.c.arquivos_em(p.caminho)):
                    z.write(RAIZ / a, f"{pasta}/{a[len(p.caminho) + 1:] or PurePosixPath(a).name}")
            tamanho = build.tamanho((destino_zip / nome_zip).stat().st_size)
            fmd = {"layout": "page", "title": re.sub(r"^[^\wÀ-ÿ]+", "", p.titulo),
                   "description": (p.resumo[:150] + ("…" if len(p.resumo) > 150 else "")) if p.resumo
                                  else ((p.disciplina.codigo + " · " + p.disciplina.nome) if p.disciplina else ""),
                   "importance": i, "category": "códigos", "permalink": f"/codigos/{p.slug}/"}
            botoes = (f"<p><a class=\"btn btn-sm btn-primary\" href=\"{self.url('assets/codigos/' + nome_zip)}\" download>Baixar .zip ({tamanho})</a> "
                      f"<a class=\"btn btn-sm btn-outline-secondary\" href=\"{self.c.url_github}/tree/{self.c.ramo}/{p.caminho}\">Ver no GitHub</a>")
            if p.disciplina:
                botoes += (f" <a class=\"btn btn-sm btn-outline-secondary\" href=\"{self.url(p.disciplina.url)}\">"
                           f"{html.escape(p.disciplina.codigo)} · {html.escape(p.disciplina.nome)}</a>")
            botoes += "</p>"
            info = []
            if p.linguagens:
                info.append(f"<strong>Linguagem:</strong> {', '.join(p.linguagens)}")
            if p.dependencias:
                info.append("<strong>Dependências:</strong> " + " ".join(f"<code>{html.escape(x)}</code>" for x in p.dependencias))
            corpo = botoes + (f"<p>{' · '.join(info)}</p>" if info else "") + self.resolver_raiz(str(p.readme_html))
            (self.tema / "_projects" / f"{p.slug}.html").write_text(fm(fmd) + bruto(corpo) + "\n", encoding="utf-8")

    def pagina_404(self) -> None:
        dados = {"layout": "page", "permalink": "/404.html", "title": "Página não encontrada",
                 "description": "O endereço pode ter mudado.", "redirect": True}
        (self.tema / "_pages" / "404.md").write_text(
            fm(dados) + "Você será levado à página inicial em instantes. Se não for, use o "
                        "[início]({{ site.baseurl | prepend: site.url }}).\n", encoding="utf-8")

    def estilo(self) -> None:
        """Cores da UFC: sobrescreve o main.scss do tema acrescentando nossas regras no fim."""
        gem = self.gem()
        if not gem:
            print("aviso: tema sem bundle instalado; cores padrão do al-folio mantidas")
            return
        original = gem / "assets" / "css" / "main.scss"
        if not original.exists():
            return
        destino = self.tema / "assets" / "css" / "main.scss"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(original.read_text(encoding="utf-8") + """

/* ---- UFC Campus de Russas ---- */
:root { --global-theme-color: #1e5a96; --global-hover-color: #c9971c; }
html[data-theme="dark"] { --global-theme-color: #8ab8ec; --global-hover-color: #e5b42e; }
table.materiais td:first-child { font-weight: 600; white-space: nowrap; }
table.materiais td a { display: inline-block; margin: 0 .4rem .2rem 0; white-space: nowrap; }
table.ficha { max-width: 640px; }
table.ficha th { width: 35%; font-weight: 600; }
""", encoding="utf-8")

    TRADUCOES = {
        "_layouts/about.liquid": [(">selected publications<", ">publicações selecionadas<"),
                                  ("'/publications/' | relative_url", "'/publicacoes/' | relative_url"),
                                  (">news<", ">notícias<"), (">latest posts<", ">últimas postagens<")],
        "_layouts/course.liquid": [("<p><strong>Instructor:</strong> {{ page.instructor }}</p>",
                                    "<p><strong>Professor:</strong> {{ page.instructor }}</p>"),
                                   ("<p><strong>Term:</strong> {{ page.term }}</p>",
                                    "<p class=\"text-muted\">{{ page.term }}</p>"),
                                   ("<h2>Schedule</h2>", "<h2>Cronograma</h2>"), ("<th>Week</th>", "<th>Semana</th>"),
                                   ("<th>Date</th>", "<th>Data</th>"), ("<th>Topic</th>", "<th>Tema</th>"),
                                   ("<th>Materials</th>", "<th>Materiais</th>")],
        "_includes/courses.liquid": [("No courses available yet.", "Nenhuma disciplina cadastrada.")],
        "_includes/bib_search.liquid": [('placeholder="Type to filter"', 'placeholder="Filtrar por título, autor, ano…"')],
        "_includes/footer.liquid": [("Last updated: {{ 'now' | date: '%B %d, %Y' }}.",
                                     "Atualizado em {{ 'now' | date: '%d/%m/%Y' }}.")],
    }

    def gem(self) -> Path | None:
        import subprocess
        try:
            return Path(subprocess.run(["bundle", "info", "--path", "al_folio_core"], cwd=self.tema,
                                       capture_output=True, text=True, check=True).stdout.strip())
        except (OSError, subprocess.CalledProcessError):
            return None

    def traduzir(self) -> None:
        """Cópias locais dos arquivos do tema com os textos fixos em português."""
        gem = self.gem()
        if not gem:
            print("aviso: tema sem bundle instalado; textos do tema ficam em inglês")
            return
        for arquivo, trocas in self.TRADUCOES.items():
            original = gem / arquivo
            if not original.exists():
                print(f"aviso: {arquivo} não existe nesta versão do tema")
                continue
            texto = original.read_text(encoding="utf-8")
            for de, para in trocas:
                if de not in texto:
                    print(f"aviso: texto não encontrado em {arquivo}: {de[:40]}")
                texto = texto.replace(de, para)
            destino = self.tema / arquivo
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, encoding="utf-8")

    def executar(self) -> None:
        self.limpar()
        self.configurar()
        self.materiais()
        self.bibliografia()
        self.pagina_sobre()
        self.pagina_publicacoes()
        self.paginas_disciplinas()
        self.paginas_codigos()
        self.pagina_404()
        self.estilo()
        self.traduzir()
        for a in self.c.avisos:
            print(f"aviso: {a}")
        print(f"al-folio preparado em {self.tema}: {len(self.c.disciplinas)} disciplinas, "
              f"{len(self.c.codigos)} códigos, {self.pubs.get('total', 0) if self.pubs else 0} publicações")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tema", type=Path, required=True, help="cópia do al-folio (será modificada)")
    args = ap.parse_args()
    AlFolio(args.tema.resolve()).executar()


if __name__ == "__main__":
    main()
