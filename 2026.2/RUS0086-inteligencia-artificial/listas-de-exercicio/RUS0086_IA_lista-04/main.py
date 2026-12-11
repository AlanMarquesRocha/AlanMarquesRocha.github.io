"""
Visualizador interativo do algoritmo A* (Pygame).

Controles:
  Botão esquerdo  : 1º clique = início, 2º = objetivo, depois desenha paredes
  Botão direito   : apaga célula
  ESPAÇO          : inicia / pausa a busca
  N               : avança um único passo
  H               : troca a heurística
  D               : liga/desliga movimento diagonal
  M               : gera obstáculos aleatórios
  + / -           : velocidade
  R               : limpa só o resultado da busca
  C               : limpa tudo
"""
import random
import sys

import pygame

from astar import HEURISTICAS, a_estrela

# ------------------------------- Configuração ------------------------------ #
LINHAS, COLUNAS = 40, 40
TAM_CELULA = 18
LARGURA_GRADE, ALTURA_GRADE = COLUNAS * TAM_CELULA, LINHAS * TAM_CELULA
LARGURA_PAINEL = 320
LARGURA, ALTURA = LARGURA_GRADE + LARGURA_PAINEL, ALTURA_GRADE
FPS = 60
VELOCIDADES = [0.1, 0.25, 0.5, 1, 2, 5, 20, 100]   # passos do A* por quadro

# --------------------------------- Cores ----------------------------------- #
COR_FUNDO = (24, 26, 33)
COR_VAZIA = (236, 239, 244)
COR_LINHA = (205, 210, 220)
COR_PAREDE = (46, 52, 64)
COR_INICIO = (46, 160, 67)
COR_OBJETIVO = (214, 69, 65)
COR_ABERTA = (129, 199, 245)
COR_FECHADA = (255, 205, 130)
COR_ATUAL = (156, 39, 176)
COR_CAMINHO = (255, 235, 59)
COR_TEXTO = (230, 233, 240)
COR_SUAVE = (150, 156, 170)
COR_DESTAQUE = (129, 199, 245)


class Aplicacao:
    def __init__(self):
        pygame.init()
        self.tela = pygame.display.set_mode((LARGURA, ALTURA))
        pygame.display.set_caption("Visualizador do Algoritmo A*")
        self.relogio = pygame.time.Clock()
        self.fonte = pygame.font.SysFont("consolas,dejavusansmono,monospace", 15)
        self.fonte_titulo = pygame.font.SysFont("consolas,dejavusansmono,monospace", 22, bold=True)

        self.paredes = set()
        self.inicio = None
        self.objetivo = None
        self.nomes_heuristicas = list(HEURISTICAS)
        self.indice_heuristica = 0
        self.diagonal = False
        self.indice_velocidade = 3
        self.reiniciar_busca()

    # ------------------------------ Estado ------------------------------- #
    def reiniciar_busca(self):
        self.busca = None           # gerador do A*
        self.rodando = False
        self.estado = None          # último EstadoBusca
        self.acumulador = 0.0
        self.status = "Posicione início e objetivo"
        self.passos = 0

    def limpar_tudo(self):
        self.paredes.clear()
        self.inicio = self.objetivo = None
        self.reiniciar_busca()

    def eh_livre(self, celula):
        linha, coluna = celula
        return (0 <= linha < LINHAS and 0 <= coluna < COLUNAS
                and celula not in self.paredes)

    @property
    def nome_heuristica(self):
        return self.nomes_heuristicas[self.indice_heuristica]

    def iniciar_busca(self):
        if not (self.inicio and self.objetivo):
            self.status = "Defina início e objetivo!"
            return
        self.reiniciar_busca()
        self.busca = a_estrela(self.inicio, self.objetivo, self.eh_livre,
                               HEURISTICAS[self.nome_heuristica], self.diagonal)
        self.rodando = True
        self.status = "Buscando..."

    def avancar(self):
        """Executa um passo do A*."""
        if not self.busca:
            return
        try:
            self.estado = next(self.busca)
            self.passos += 1
        except StopIteration:
            self.busca = None
            return
        if self.estado.terminou:
            self.rodando = False
            self.busca = None
            if self.estado.encontrou:
                self.status = "Caminho encontrado!"
            else:
                self.status = "Não existe caminho."

    def gerar_obstaculos(self, densidade=0.28):
        self.reiniciar_busca()
        self.paredes = {
            (l, c) for l in range(LINHAS) for c in range(COLUNAS)
            if random.random() <= densidade and (l, c) not in (self.inicio, self.objetivo)
        }

    # ------------------------------ Entrada ------------------------------ #
    def celula_em(self, posicao):
        x, y = posicao
        if x < 0 or y < 0 or x >= LARGURA_GRADE or y >= ALTURA_GRADE:
            return None
        return y // TAM_CELULA, x // TAM_CELULA

    def tratar_mouse(self):
        if self.rodando:
            return
        botoes = pygame.mouse.get_pressed()
        celula = self.celula_em(pygame.mouse.get_pos())
        if celula is None or not any(botoes):
            return

        mudou = False
        if botoes[0]:                                   # botão esquerdo
            if self.inicio is None and celula != self.objetivo:
                self.inicio = celula
                self.paredes.discard(celula)
                mudou = True
            elif self.objetivo is None and celula != self.inicio:
                self.objetivo = celula
                self.paredes.discard(celula)
                mudou = True
            elif celula not in (self.inicio, self.objetivo) and celula not in self.paredes:
                self.paredes.add(celula)
                mudou = True
        elif botoes[2]:                                 # botão direito
            if celula == self.inicio:
                self.inicio = None
            elif celula == self.objetivo:
                self.objetivo = None
            else:
                self.paredes.discard(celula)
            mudou = True

        if mudou and self.estado:
            self.reiniciar_busca()
        if mudou:
            self.status = ("Pronto (ESPAÇO para iniciar)" if self.inicio and self.objetivo
                           else "Posicione início e objetivo")

    def tratar_tecla(self, tecla):
        if tecla == pygame.K_SPACE:
            if self.busca:
                self.rodando = not self.rodando
                self.status = "Buscando..." if self.rodando else "Pausado"
            else:
                self.iniciar_busca()
        elif tecla == pygame.K_n:
            if not self.busca:
                self.iniciar_busca()
            self.rodando = False
            self.avancar()
            if self.busca:
                self.status = "Passo a passo (N)"
        elif tecla == pygame.K_h and not self.rodando:
            self.indice_heuristica = (self.indice_heuristica + 1) % len(self.nomes_heuristicas)
            self.reiniciar_busca()
        elif tecla == pygame.K_d and not self.rodando:
            self.diagonal = not self.diagonal
            self.reiniciar_busca()
        elif tecla == pygame.K_m and not self.rodando:
            self.gerar_obstaculos()
        elif tecla in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.indice_velocidade = min(self.indice_velocidade + 1, len(VELOCIDADES) - 1)
        elif tecla in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.indice_velocidade = max(self.indice_velocidade - 1, 0)
        elif tecla == pygame.K_r:
            self.reiniciar_busca()
        elif tecla == pygame.K_c:
            self.limpar_tudo()
        elif tecla == pygame.K_ESCAPE:
            self.sair()

    # ------------------------------ Desenho ------------------------------ #
    def desenhar_grade(self):
        estado = self.estado
        caminho = set(estado.caminho) if estado else set()
        for l in range(LINHAS):
            for c in range(COLUNAS):
                celula = (l, c)
                cor = COR_VAZIA
                if celula in self.paredes:
                    cor = COR_PAREDE
                elif estado:
                    if celula in caminho:
                        cor = COR_CAMINHO
                    elif celula == estado.atual:
                        cor = COR_ATUAL
                    elif celula in estado.lista_fechada:
                        cor = COR_FECHADA
                    elif celula in estado.lista_aberta:
                        cor = COR_ABERTA
                if celula == self.inicio:
                    cor = COR_INICIO
                elif celula == self.objetivo:
                    cor = COR_OBJETIVO
                pygame.draw.rect(self.tela, cor,
                                 (c * TAM_CELULA, l * TAM_CELULA, TAM_CELULA, TAM_CELULA))

        for i in range(LINHAS + 1):
            pygame.draw.line(self.tela, COR_LINHA, (0, i * TAM_CELULA), (LARGURA_GRADE, i * TAM_CELULA))
        for j in range(COLUNAS + 1):
            pygame.draw.line(self.tela, COR_LINHA, (j * TAM_CELULA, 0), (j * TAM_CELULA, ALTURA_GRADE))

        # Linha ligando as células do caminho final
        if estado and len(estado.caminho) > 1:
            meio = TAM_CELULA // 2
            pontos = [(c * TAM_CELULA + meio, l * TAM_CELULA + meio) for l, c in estado.caminho]
            pygame.draw.lines(self.tela, COR_OBJETIVO, False, pontos, 3)

    def escrever(self, texto, x, y, cor=COR_TEXTO, fonte=None):
        superficie = (fonte or self.fonte).render(texto, True, cor)
        self.tela.blit(superficie, (x, y))
        return y + superficie.get_height() + 4

    def desenhar_painel(self):
        x0 = LARGURA_GRADE + 18
        pygame.draw.rect(self.tela, COR_FUNDO, (LARGURA_GRADE, 0, LARGURA_PAINEL, ALTURA))
        y = self.escrever("Algoritmo A*", x0, 16, COR_DESTAQUE, self.fonte_titulo)
        y = self.escrever("f(n) = g(n) + h(n)", x0, y + 2, COR_SUAVE)

        y += 12
        y = self.escrever(f"Status: {self.status}", x0, y)
        y = self.escrever(f"Heurística [H]: {self.nome_heuristica}", x0, y)
        y = self.escrever(f"Diagonal   [D]: {'Sim' if self.diagonal else 'Não'}", x0, y)
        y = self.escrever(f"Velocidade[+-]: {VELOCIDADES[self.indice_velocidade]} passo/quadro", x0, y)

        estado = self.estado
        y += 10
        y = self.escrever("Estatísticas", x0, y, COR_DESTAQUE)
        y = self.escrever(f"Passos executados : {self.passos}", x0, y)
        y = self.escrever(f"Nós na lista aberta: {len(estado.lista_aberta) if estado else 0}", x0, y)
        y = self.escrever(f"Nós expandidos    : {len(estado.lista_fechada) if estado else 0}", x0, y)
        if estado and estado.encontrou:
            y = self.escrever(f"Tamanho do caminho: {len(estado.caminho)} células", x0, y)
            y = self.escrever(f"Custo do caminho  : {estado.custo:.2f}", x0, y)

        # Valores g, h e f da célula sob o cursor
        y += 10
        y = self.escrever("Célula sob o cursor", x0, y, COR_DESTAQUE)
        celula = self.celula_em(pygame.mouse.get_pos())
        if celula:
            y = self.escrever(f"(linha {celula[0]}, coluna {celula[1]})", x0, y, COR_SUAVE)
            if estado and celula in estado.g and self.objetivo:
                g = estado.g[celula]
                h = HEURISTICAS[self.nome_heuristica](celula, self.objetivo)
                y = self.escrever(f"g = {g:.2f}   h = {h:.2f}", x0, y)
                y = self.escrever(f"f = {g + h:.2f}", x0, y)
            else:
                y = self.escrever("(ainda não alcançada)", x0, y, COR_SUAVE)
        else:
            y = self.escrever("-", x0, y, COR_SUAVE)

        # Legenda
        y += 10
        y = self.escrever("Legenda", x0, y, COR_DESTAQUE)
        for cor, rotulo in [(COR_INICIO, "Início"), (COR_OBJETIVO, "Objetivo"),
                            (COR_PAREDE, "Parede"), (COR_ABERTA, "Lista aberta (fronteira)"),
                            (COR_FECHADA, "Lista fechada (expandido)"),
                            (COR_ATUAL, "Nó atual"), (COR_CAMINHO, "Caminho final")]:
            pygame.draw.rect(self.tela, cor, (x0, y + 2, 14, 14))
            pygame.draw.rect(self.tela, COR_SUAVE, (x0, y + 2, 14, 14), 1)
            y = self.escrever(rotulo, x0 + 22, y)

        # Controles
        y += 10
        y = self.escrever("Controles", x0, y, COR_DESTAQUE)
        for linha in ["Esq: início/objetivo/parede", "Dir: apagar célula",
                      "ESPAÇO: iniciar / pausar", "N: um passo   M: aleatório",
                      "R: limpar busca  C: limpar tudo"]:
            y = self.escrever(linha, x0, y, COR_SUAVE)

    # ------------------------------ Laço principal ----------------------- #
    def sair(self):
        pygame.quit()
        sys.exit()

    def executar(self):
        while True:
            for evento in pygame.event.get():
                if evento.type == pygame.QUIT:
                    self.sair()
                elif evento.type == pygame.KEYDOWN:
                    self.tratar_tecla(evento.key)
            self.tratar_mouse()

            if self.rodando:
                self.acumulador += VELOCIDADES[self.indice_velocidade]
                while self.acumulador >= 1 and self.rodando:
                    self.avancar()
                    self.acumulador -= 1

            self.tela.fill(COR_FUNDO)
            self.desenhar_grade()
            self.desenhar_painel()
            pygame.display.flip()
            self.relogio.tick(FPS)


if __name__ == "__main__":
    Aplicacao().executar()