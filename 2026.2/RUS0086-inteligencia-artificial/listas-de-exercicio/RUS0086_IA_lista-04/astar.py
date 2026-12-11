"""
Implementação do algoritmo A* (A-estrela) em forma de *gerador*.

A cada iteração o gerador devolve um EstadoBusca com a situação atual da busca
(lista aberta, lista fechada, nó atual, custos g...). Isso permite que a
interface gráfica desenhe a busca passo a passo, sem misturar o algoritmo
com o código de desenho.
"""
import heapq
import math
from dataclasses import dataclass, field
from itertools import count

RAIZ_DE_2 = math.sqrt(2)


# --------------------------------------------------------------------------- #
# Heurísticas: estimam o custo restante de `a` até `b`
# --------------------------------------------------------------------------- #
def manhattan(a, b):
    """Admissível apenas para movimentos em 4 direções."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def euclidiana(a, b):
    """Distância em linha reta. Sempre admissível, mas menos 'informada'."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def octil(a, b):
    """Ideal para 8 direções (custo diagonal = √2)."""
    dif_linhas, dif_colunas = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dif_linhas, dif_colunas) + (RAIZ_DE_2 - 1) * min(dif_linhas, dif_colunas)


def nula(a, b):
    """h = 0 → o A* vira o algoritmo de Dijkstra."""
    return 0


HEURISTICAS = {
    "Manhattan": manhattan,
    "Euclidiana": euclidiana,
    "Octil": octil,
    "Dijkstra (h=0)": nula,
}


# --------------------------------------------------------------------------- #
# Estado da busca, devolvido a cada passo
# --------------------------------------------------------------------------- #
@dataclass
class EstadoBusca:
    lista_aberta: set
    lista_fechada: set
    atual: tuple | None
    g: dict
    terminou: bool = False
    encontrou: bool = False
    caminho: list = field(default_factory=list)
    custo: float | None = None


def vizinhos(no, eh_livre, diagonal):
    """Vizinhos acessíveis de `no` e o custo para chegar a cada um."""
    linha, coluna = no
    for d_linha, d_coluna in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        vizinho = (linha + d_linha, coluna + d_coluna)
        if eh_livre(vizinho):
            yield vizinho, 1.0

    if diagonal:
        for d_linha, d_coluna in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            vizinho = (linha + d_linha, coluna + d_coluna)
            # Evita "cortar quinas": as duas células ortogonais devem estar livres
            if (eh_livre(vizinho)
                    and eh_livre((linha + d_linha, coluna))
                    and eh_livre((linha, coluna + d_coluna))):
                yield vizinho, RAIZ_DE_2


def reconstruir_caminho(pais, no):
    """Segue os 'pais' a partir do objetivo até o início."""
    caminho = [no]
    while no in pais:
        no = pais[no]
        caminho.append(no)
    caminho.reverse()
    return caminho


def a_estrela(inicio, objetivo, eh_livre, heuristica, diagonal=False):
    """
    Gerador do A*.

    f(n) = g(n) + h(n)
      g(n): custo real do início até n
      h(n): estimativa (heurística) de n até o objetivo
    """
    desempate = count()            # desempate estável na fila de prioridade
    g = {inicio: 0.0}
    pais = {}
    h_inicial = heuristica(inicio, objetivo)
    fila = [(h_inicial, h_inicial, next(desempate), inicio)]   # (f, h, desempate, nó)
    lista_aberta = {inicio}
    lista_fechada = set()

    while fila:
        _, _, _, no = heapq.heappop(fila)
        if no in lista_fechada:    # entrada antiga/obsoleta na fila
            continue
        lista_aberta.discard(no)

        if no == objetivo:
            caminho = reconstruir_caminho(pais, no)
            yield EstadoBusca(lista_aberta, lista_fechada, no, g,
                              terminou=True, encontrou=True,
                              caminho=caminho, custo=g[objetivo])
            return

        lista_fechada.add(no)

        for vizinho, custo_passo in vizinhos(no, eh_livre, diagonal):
            if vizinho in lista_fechada:
                continue
            novo_g = g[no] + custo_passo
            if novo_g < g.get(vizinho, math.inf):
                g[vizinho] = novo_g
                pais[vizinho] = no
                h = heuristica(vizinho, objetivo)
                heapq.heappush(fila, (novo_g + h, h, next(desempate), vizinho))
                lista_aberta.add(vizinho)

        yield EstadoBusca(lista_aberta, lista_fechada, no, g)

    # Lista aberta vazia: não existe caminho
    yield EstadoBusca(lista_aberta, lista_fechada, None, g, terminou=True, encontrou=False)