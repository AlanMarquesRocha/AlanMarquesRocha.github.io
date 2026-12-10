import heapq


def heuristica_manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def calcular_caminho_astar(mapa, inicio, destino):
    fronteira = []
    heapq.heappush(fronteira, (0, inicio))
    custo_acumulado = {inicio: 0}
    origem = {inicio: None}

    while fronteira:
        _, atual = heapq.heappop(fronteira)

        if atual == destino:
            break

        for proximo in mapa.obter_vizinhos(atual):
            # NOVO: Se for armadilha o custo de navegação é maior, pro robô tentar desviar
            custo_passo = 2 if proximo in mapa.armadilhas else 1
            novo_custo = custo_acumulado[atual] + custo_passo

            if proximo not in custo_acumulado or novo_custo < custo_acumulado[proximo]:
                custo_acumulado[proximo] = novo_custo
                prioridade = novo_custo + heuristica_manhattan(proximo, destino)
                heapq.heappush(fronteira, (prioridade, proximo))
                origem[proximo] = atual

    caminho = []
    atual = destino
    if atual not in origem:
        return []

    while atual != inicio:
        caminho.append(atual)
        atual = origem[atual]
    caminho.reverse()
    return caminho