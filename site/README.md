# Site do repositório (GitHub Pages)

O site é gerado a partir do próprio repositório: **não há página para editar à mão**.
Basta manter os READMEs e as pastas organizados; a cada `push` na `main` o GitHub
Actions verifica, gera e publica o site.

🌐 https://alanmarquesrocha.github.io/ufc-russas-disciplinas/

## De onde vem cada parte

| Página | Fonte |
|:--|:--|
| Início, Disciplinas | tabelas **Semestre AAAA.S** do `README.md` principal |
| Página de cada disciplina | `README.md` da pasta da disciplina (ficha e tabelas de aulas, listas, projetos); pastas sem tabela são listadas pelos nomes dos arquivos |
| Códigos | pastas com código (`.py`, `.ipynb`, ...) dentro das disciplinas, com o README de cada projeto e um `.zip` para download |
| Sobre, Publicações | `site/dados/lattes.json`, gerado do Currículo Lattes |
| Textos e links fixos | `site/config.yml` |

Só os arquivos **versionados no git** entram no site.

## Pipeline

O visual vem do tema **[al-folio](https://github.com/alshedivat/al-folio)** (MIT), baixado
numa versão fixa a cada execução: o tema **não** fica guardado neste repositório.

```
push na main ──► GitHub Actions (.github/workflows/site.yml)
                  1. checar.py repo    regras de publicação (falha se houver resolução,
                                       protocolo, relação de equipes, notas, planilhas,
                                       ementas ou o XML do Lattes)
                  2. baixa o al-folio  versão fixada em TEMA_VERSAO
                  3. alfolio.py        troca o conteúdo de demonstração pelo nosso:
                                       sobre, publicações (BibTeX), disciplinas, códigos
                  4. jekyll build      gera _site/
                  5. checar.py links   falha se houver link interno quebrado
                  6. deploy            publica no GitHub Pages
```

Em pull requests o pipeline roda os passos 1 a 5, sem publicar.
Para trocar a versão do tema, altere `TEMA_VERSAO` no workflow e no `Makefile`, e teste com `make ver`.

`site/build.py` lê os READMEs e o Lattes (usado pelo al-folio) e também gera, sozinho,
uma versão própria do site sem Ruby (`make simples`).

## Atualizar as publicações (Lattes)

1. Na Plataforma Lattes, entre no currículo e use **Exportar → XML**; o arquivo baixado é um `.zip`.
2. Rode:

   ```bash
   make lattes XML=~/Downloads/curriculo.zip
   ```

3. Faça commit de `site/dados/lattes.json` e envie.

O XML tem dados pessoais (CPF, endereço, nascimento): ele **não** vai para o repositório.
O script copia para o JSON apenas resumo, formação, áreas, atuação, projetos e publicações.

## Ver o site no computador

```bash
make dependencias   # uma vez (Python); o al-folio precisa também de Ruby 3.3 + bundler
make ver            # gera e abre em http://localhost:8000/ufc-russas-disciplinas/
make checar         # mesmas verificações do GitHub Actions
```

## Personalizar

- **Foto:** coloque `site/static/foto.jpg` e preencha `professor.foto: foto.jpg` em `site/config.yml`.
- **Cores e textos do tema:** `estilo()` e `TRADUCOES` em `site/alfolio.py`.
- **Apresentação:** `professor.bio` em `site/config.yml` (vazio = resumo do Lattes).
- **Semestre em destaque:** `semestre_atual` em `site/config.yml`.
- **Visual da versão simples:** `site/static/site.css` e `site/templates/`.
