# Atalhos do site. Rode na raiz do repositório.
#   make site                             gera o site em _site/
#   make ver                              gera e abre em http://localhost:8000
#   make checar                           regras de publicação + links (o mesmo do GitHub Actions)
#   make lattes XML=~/Downloads/cv.zip   atualiza site/dados/lattes.json a partir do Lattes

PY ?= python3
PORTA ?= 8000

.PHONY: site ver checar lattes limpar dependencias

dependencias:
	$(PY) -m pip install -r site/requirements.txt

site:
	$(PY) site/build.py --saida _site

checar: site
	$(PY) site/checar.py repo
	$(PY) site/checar.py links _site

ver: site
	@echo "Abrindo em http://localhost:$(PORTA) (Ctrl+C para parar)"
	$(PY) -m http.server $(PORTA) --directory _site

lattes:
	@test -n "$(XML)" || (echo "Informe o arquivo: make lattes XML=caminho/curriculo.zip" && exit 1)
	$(PY) site/lattes.py "$(XML)"

limpar:
	rm -rf _site
