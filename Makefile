# Atalhos do site. Rode na raiz do repositório.
#   make lattes XML=~/Downloads/cv.zip   atualiza site/dados/lattes.json a partir do Lattes
#   make alfolio                          gera o site com o tema al-folio (o mesmo do GitHub Actions)
#   make ver                              gera e abre em http://localhost:8000/ufc-russas-disciplinas/
#   make checar                           regras de publicação + links
#   make simples                          versão alternativa, sem Ruby (gerador próprio)

PY ?= python3
PORTA ?= 8000
TEMA_REPO ?= https://github.com/alshedivat/al-folio.git
TEMA_VERSAO ?= v1.2
BASE ?= /ufc-russas-disciplinas

.PHONY: alfolio ver checar lattes simples limpar dependencias

dependencias:
	$(PY) -m pip install -r site/requirements.txt

_tema:
	git clone -q --depth 1 --branch $(TEMA_VERSAO) $(TEMA_REPO) _tema
	cd _tema && bundle install

alfolio: _tema
	rm -rf _tema/_pages _tema/_teachings _tema/_projects
	cd _tema && git checkout -q -- . && git clean -qfd -e vendor -e .bundle
	cd _tema && $(PY) ../site/alfolio.py --tema .
	cd _tema && JEKYLL_ENV=production bundle exec jekyll build --config _config.yml,_config.site.yml -d ../_site

checar: alfolio
	$(PY) site/checar.py repo
	$(PY) site/checar.py links _site --base $(BASE)

ver: alfolio
	rm -rf .previa && mkdir -p .previa && ln -s ../_site .previa$(BASE)
	@echo "Abrindo em http://localhost:$(PORTA)$(BASE)/ (Ctrl+C para parar)"
	$(PY) -m http.server $(PORTA) --directory .previa

lattes:
	@test -n "$(XML)" || (echo "Informe o arquivo: make lattes XML=caminho/curriculo.zip" && exit 1)
	$(PY) site/lattes.py "$(XML)"

simples:
	$(PY) site/build.py --saida _site
	$(PY) site/checar.py links _site

limpar:
	rm -rf _site _tema .previa
