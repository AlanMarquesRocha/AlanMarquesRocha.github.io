# Atalhos do site. Rode na raiz do repositório.
#   make dependencias                     cria .venv/ com as versões travadas (com hash) — uma vez
#   make site                             gera o site em _site/
#   make ver                              gera e abre em http://localhost:8000
#   make checar                           regras de publicação + testes + links (o mesmo do GitHub Actions)
#   make seguranca                        checar + auditoria de vulnerabilidades das dependências
#   make lattes XML=~/Downloads/cv.zip   atualiza site/dados/lattes.json a partir do Lattes

VENV ?= .venv
PY ?= $(if $(wildcard $(VENV)/bin/python),$(VENV)/bin/python,python3)
PORTA ?= 8000

.PHONY: site ver checar seguranca testes lattes limpar dependencias

dependencias:
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install --require-hashes -r site/requirements.lock

site:
	$(PY) site/build.py --saida _site

testes:
	$(PY) -m unittest discover -s site/tests

checar: testes site
	$(PY) site/checar.py repo
	$(PY) site/checar.py links _site
	$(PY) site/checar.py csp _site

seguranca: checar
	python3 -m venv $(VENV)-auditoria
	$(VENV)-auditoria/bin/pip install -q --require-hashes -r site/requirements-audit.lock
	$(VENV)-auditoria/bin/pip-audit -r site/requirements.lock --require-hashes --disable-pip

ver: site
	@echo "Abrindo em http://localhost:$(PORTA) (Ctrl+C para parar)"
	$(PY) -m http.server $(PORTA) --directory _site

lattes:
	@test -n "$(XML)" || (echo "Informe o arquivo: make lattes XML=caminho/curriculo.zip" && exit 1)
	$(PY) site/lattes.py "$(XML)"

limpar:
	rm -rf _site
