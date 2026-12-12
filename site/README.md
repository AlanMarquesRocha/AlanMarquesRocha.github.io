# Site do repositório (GitHub Pages)

O site é gerado a partir do próprio repositório: **não há página para editar à mão**.
Basta manter os READMEs e as pastas organizados; a cada `push` na `main` o GitHub
Actions verifica, gera e publica o site.

🌐 https://alanmarquesrocha.github.io/

## De onde vem cada parte

| Página | Fonte |
|:--|:--|
| Início, Disciplinas | tabelas **Semestre AAAA.S** do `README.md` principal |
| Página de cada disciplina | `README.md` da pasta da disciplina (ficha e tabelas de aulas, listas, projetos); pastas sem tabela são listadas pelos nomes dos arquivos |
| Códigos | pastas com código (`.py`, `.ipynb`, ...) dentro das disciplinas, com o README de cada projeto e um `.zip` para download |
| Sobre, Projetos, Publicações | `site/dados/lattes.json`, gerado do Currículo Lattes (projetos extras podem ser cadastrados em `projetos:` no `site/config.yml`) |
| Textos e links fixos | `site/config.yml` |
| Traduções (inglês e espanhol) | `site/i18n/` |

Só os arquivos **versionados no git** entram no site.

## Pipeline

```
push na main ──► GitHub Actions (.github/workflows/site.yml)
                  1. checar.py repo    regras de publicação (falha se houver resolução,
                                       protocolo, relação de equipes, notas, planilhas,
                                       ementas ou o XML do Lattes)
                  2. build.py          gera _site/ (Python + Jinja2, sem Ruby)
                  3. checar.py links   falha se houver link interno quebrado
                  4. deploy            publica no GitHub Pages
```

Em pull requests o pipeline roda os passos 1 a 3, sem publicar.

## Segurança

O workflow só publica se todas as etapas passarem:

| Etapa | O que verifica |
|:--|:--|
| Dependências | instala só as versões travadas com hash (`site/requirements.lock`) e audita vulnerabilidades conhecidas (`pip-audit`) |
| Regras de publicação (`site/checar.py`, `site/seguranca.py`) | nomes proibidos (resoluções, notas, protocolos...) e o **conteúdo** dos arquivos: segredos, CPF válido, matrícula com número, e-mail `@alu.ufc.br`, tipo de arquivo, tamanho, links simbólicos, SVG com script; PDFs são lidos por dentro |
| Testes (`site/tests/`) | regras acima e filtragem de HTML, com dados sintéticos |
| Links | nenhum link interno quebrado |
| Análise estática (Bandit) e segredos no histórico (Gitleaks) | barra achados médios/altos do Bandit e qualquer segredo encontrado pelo Gitleaks em todo o histórico; versões e hash fixados |
| Artefato (`checar.py artefato`) | o site gerado só contém páginas geradas e arquivos **aprovados no manifesto** (mesmo SHA-256); tipo real conferido; ZIPs inspecionados (caminhos, links, senha, tamanho e itens aprovados) |
| CSP (`checar.py csp`) | toda página tem a política de segurança de conteúdo antes de qualquer recurso e nenhuma tem script, estilo ou evento embutido |

### Publicar um arquivo novo (manifesto)

Todo arquivo que vai para o site (PDFs, códigos, imagens, estáticos) precisa estar aprovado em
`site/publicacao.yml`, com o SHA-256 do conteúdo revisado. Arquivo novo ou alterado sem aprovação **barra o
build**. Para publicar:

1. coloque o arquivo na pasta da disciplina;
2. `make materiais` — lista o que é novo/alterado e já verifica o conteúdo;
3. abra e revise cada arquivo listado;
4. `make aprovar-materiais` — grava a aprovação; confira `git diff site/publicacao.yml`;
5. commit e push (os hooks verificam de novo).

A aprovação no manifesto não libera um arquivo com problema de conteúdo: a verificação continua barrando.
Falso positivo revisado entra em `site/excecoes.yml` (um arquivo, uma versão/sha256, uma regra, com motivo,
responsável e validade); se o arquivo mudar, a exceção deixa de valer.

### Hooks locais

`make instalar-hooks` (uma vez por cópia do repositório) liga `pre-commit` (verifica o que está no índice,
não a pasta) e `pre-push` (verifica todos os commits novos, inclusive intermediários). Hooks locais podem ser
contornados (`--no-verify`) e não substituem a Push Protection nem os gates do CI; não use `--no-verify` no
fluxo normal.

Outras proteções:
- O HTML dos READMEs de código passa por um filtro (`nh3`) que remove scripts, eventos, estilos e esquemas de URL perigosos.
- As Actions são fixadas pelo SHA do commit; o Dependabot propõe atualizações mensais para revisão.
- No GitHub estão ligados: Secret Scanning, Push Protection e alertas/correções do Dependabot.
- O formulário só mostra sucesso com confirmação explícita do serviço e desiste após 15 s.
- **CSP** (meta tag em `base.html`, texto em `build.py`): scripts, estilos, fontes e imagens só do próprio site;
  a única conexão externa permitida é o envio do formulário ao Web3Forms; sem `<object>`, `<iframe>` nem `<base>`.
  Por isso **não** coloque `<script>`, `style="..."` ou `onclick` no HTML: use `site/static/site.js` e `site.css`.
  O tema (`tema.js`) e os redirecionamentos (`redirecionar.js`) ficam em arquivos próprios pelo mesmo motivo.
- `Referrer-Policy` por meta tag: outros sites recebem só a origem, não o endereço completo da página.
- Vulnerabilidades são relatadas pelo relato privado do GitHub (ver `SECURITY.md`).
- O CI roda toda segunda-feira, mesmo sem alterações, para pegar vulnerabilidades novas (sem publicar).

Limitações do GitHub Pages (risco residual aceito): não é possível definir cabeçalhos HTTP próprios. Ficam de fora
`frame-ancestors`/`X-Frame-Options` (o site pode ser exibido dentro de outro site), `Permissions-Policy`,
`X-Content-Type-Options` e HSTS próprio. O site não tem login nem ações sensíveis, o que reduz o impacto. Se esses
cabeçalhos passarem a ser exigidos, será preciso outra hospedagem (por exemplo, Cloudflare Pages ou Netlify).

A verificação de conteúdo é uma rede de segurança, não uma garantia: um arquivo com dados de alunos fica
público no repositório no momento em que é enviado, mesmo que a publicação no site seja barrada.
Resoluções, notas e listas de alunos devem continuar **fora** do repositório.

Se um arquivo legítimo for barrado por engano, revise-o; sendo mesmo seguro, inclua o caminho exato em
`PERMITIDOS` no `site/checar.py`.

## Atualizar as publicações (Lattes)

1. Na Plataforma Lattes, entre no currículo e use **Exportar → XML**; o arquivo baixado é um `.zip`.
2. Rode:

   ```bash
   make lattes XML=~/Downloads/curriculo.zip
   ```

3. Faça commit de `site/dados/lattes.json` e envie.

O XML tem dados pessoais (CPF, endereço, nascimento): ele **não** vai para o repositório.
O script copia para o JSON apenas resumo, formação, áreas, atuação, projetos e publicações.

## Projetos em desenvolvimento

Cada projeto da aba "Projetos" tem uma pasta em `site/projetos/<nome>/` com:

- `projeto.yml`: título, resumo, ideia, pergunta, hipóteses, método, ferramentas, áreas e imagens,
  com versões `_en` e `_es` dos textos;
- as imagens (capa e figuras). Só imagens saem dessa pasta para o site; o `projeto.yml` não é publicado.

As ferramentas listadas em `ferramentas:` aparecem como logos quando houver ícone em `site/logos.yml`
(ícones do [Simple Icons](https://simpleicons.org), licença CC0, e logos oficiais dos repositórios de cada
ferramenta, marcas de seus donos usadas só para identificá-las; todos guardados em `site/static/logos/`);
as demais aparecem como texto. Para incluir um logo, baixe o `.svg` do Simple Icons para essa pasta e
acrescente o nome, o arquivo e a cor da marca em `site/logos.yml`.

Os repositórios dos projetos são privados: nenhum código ou resultado deles vai para o site.
Quando o projeto terminar, mude `situacao` para `concluido` e ele sai da aba.

## Idiomas (português, inglês e espanhol)

O site sai em três versões: português na raiz, inglês em `/en/` e espanhol em `/es/`.
As bandeiras no topo levam à mesma página no outro idioma.

- `site/i18n/pt.yml`: textos da interface (menus, botões, rótulos).
- `site/i18n/en.yml` e `site/i18n/es.yml`: os mesmos textos traduzidos (`ui`), as traduções
  das frases que vêm dos READMEs e do Lattes (`conteudo`) e regras para rótulos repetitivos
  como "Aula 01" e "lista-02" (`padroes`).

Ao acrescentar uma aula, lista ou disciplina nova, o que ainda não tiver tradução aparece
em português nas versões em inglês e espanhol, e o build avisa (`sem tradução (en): ...`).
Basta acrescentar a frase em `conteudo` nos dois arquivos. Títulos de publicações e de
teses ficam no idioma original.

## Ver o site no computador

```bash
make dependencias   # uma vez: cria .venv/ com as versões travadas
make ver            # gera e abre em http://localhost:8000
make checar         # mesmas verificações do GitHub Actions
make seguranca      # checar + auditoria de vulnerabilidades das dependências
```

## Personalizar

- **Foto:** coloque `site/static/foto.jpg` e preencha `professor.foto: foto.jpg` em `site/config.yml`.
- **Apresentação:** `professor.bio` em `site/config.yml`, com as traduções em `bio_en` e `bio_es` logo abaixo.
  Ao editar o texto em português, ajuste também as duas traduções.
- **Semestre em destaque:** `semestre_atual` em `site/config.yml`.
- **Visual:** `site/static/site.css` e `site/templates/`.
- **Fonte:** Segoe UI quando instalada (Windows); nos demais sistemas, Selawik, a versão livre da Microsoft com as mesmas medidas (`site/static/fonts/`, licença OFL).
