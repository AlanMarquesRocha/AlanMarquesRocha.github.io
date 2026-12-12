# Atalhos do site. Rode na raiz do repositório.
#   make dependencias                     cria .venv/ com as versões travadas (com hash) — uma vez
#   make site                             gera o site em _site/
#   make ver                              gera e abre em http://localhost:8000
#   make checar                           regras de publicação + testes + links + CSP + artefato
#   make seguranca                        checar + vulnerabilidades (pip-audit) + Bandit + Gitleaks
#   make materiais                        lista arquivos novos/alterados para revisão (manifesto)
#   make aprovar-materiais                aprova os arquivos revisados (grava site/publicacao.yml)
#   make instalar-hooks                   liga os hooks pre-commit/pre-push deste repositório
#   make lattes XML=~/Downloads/cv.zip   atualiza site/dados/lattes.json a partir do Lattes

VENV ?= .venv
PY ?= $(if $(wildcard $(VENV)/bin/python),$(VENV)/bin/python,python3)
PORTA ?= 8000

GITLEAKS_VERSAO ?= 8.30.1
GITLEAKS_SHA256 ?= 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
GITLEAKS = $(VENV)-auditoria/gitleaks

.PHONY: site ver checar seguranca testes lattes limpar dependencias materiais aprovar-materiais instalar-hooks auditoria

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
	$(PY) site/checar.py artefato _site

auditoria:
	python3 -m venv $(VENV)-auditoria
	$(VENV)-auditoria/bin/pip install -q --require-hashes -r site/requirements-audit.lock
	$(VENV)-auditoria/bin/pip-audit -r site/requirements.lock --require-hashes --disable-pip
	$(VENV)-auditoria/bin/bandit -q -r site -x site/tests --severity-level medium --confidence-level medium
	@test -x $(GITLEAKS) || ( curl -sSfL -o $(VENV)-auditoria/gitleaks.tar.gz \
	  "https://github.com/gitleaks/gitleaks/releases/download/v$(GITLEAKS_VERSAO)/gitleaks_$(GITLEAKS_VERSAO)_linux_x64.tar.gz" \
	  && echo "$(GITLEAKS_SHA256)  $(VENV)-auditoria/gitleaks.tar.gz" | sha256sum -c - \
	  && tar -xzf $(VENV)-auditoria/gitleaks.tar.gz -C $(VENV)-auditoria gitleaks )
	$(GITLEAKS) git --redact --no-banner --exit-code 1 .

seguranca: checar auditoria

materiais:
	$(PY) site/checar.py materiais

aprovar-materiais:
	$(PY) site/checar.py materiais --gravar

# só neste repositório (git config local); não altera a configuração global do git
instalar-hooks:
	git config --local core.hooksPath .githooks
	@echo "Hooks ligados: pre-commit (índice) e pre-push (commits enviados)."

ver: site
	@echo "Abrindo em http://localhost:$(PORTA) (Ctrl+C para parar)"
	$(PY) -m http.server $(PORTA) --directory _site

lattes:
	@test -n "$(XML)" || (echo "Informe o arquivo: make lattes XML=caminho/curriculo.zip" && exit 1)
	$(PY) site/lattes.py "$(XML)"

limpar:
	rm -rf _site
