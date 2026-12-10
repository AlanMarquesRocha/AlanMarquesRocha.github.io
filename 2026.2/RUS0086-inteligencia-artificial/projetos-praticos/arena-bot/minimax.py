from astar import heuristica_manhattan


def avaliar_estado(robo_pos, inimigo_pos, alvo):
    dist_robo = heuristica_manhattan(robo_pos, alvo['pos'])
    dist_inimigo = heuristica_manhattan(inimigo_pos, alvo['pos'])
    vantagem = dist_inimigo - dist_robo
    return alvo['valor'] + vantagem


def minimax_escolher_alvo(robo, inimigo_pos, minerios_disponiveis):
    sensores = robo.ler_sensores()
    inferencias = robo.bc.inferir(sensores)

    # Filtra os minérios removendo os inalcançáveis (cercados por paredes)
    alvos_validos = {pos: dados for pos, dados in minerios_disponiveis.items() if pos not in robo.alvos_ignorados}

    # Se a carga ta cheia, OU se acabaram os alvos alcançáveis e ele tem carga, volta pra base.
    if 'precisa_descarregar' in inferencias or (not alvos_validos and robo.carga > 0):
        return robo.pos_base

    # Se não tem mais nada no mapa que possa ser pego, fica parado.
    if not alvos_validos:
        return None

    melhor_alvo = None
    melhor_valor = float('-inf')

    for pos, dados in alvos_validos.items():
        alvo = {'pos': pos, 'valor': dados['valor']}
        valor_atual = avaliar_estado(robo.pos, inimigo_pos, alvo)

        if valor_atual > melhor_valor:
            melhor_valor = valor_atual
            melhor_alvo = pos

    return melhor_alvo