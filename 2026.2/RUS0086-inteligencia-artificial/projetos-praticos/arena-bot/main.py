import pygame
from mapa import Mapa
from agentes import Robo
from pygame_interface import InterfacePygame, CORES
from minimax import minimax_escolher_alvo
from astar import calcular_caminho_astar

MENU = 0
INSTRUCOES = 1
JOGANDO = 2
PAUSADO = 3
FIM = 4


def criar_novo_jogo():
    mapa = Mapa(15, 9)
    # Adicionando o parâmetro de gerar 6 armadilhas pelo mapa
    mapa.gerar_mapa_aleatorio(num_paredes=25, num_minerios=12, num_armadilhas=6)

    robo_alfa = Robo('Alfa', (0, 0), CORES['astar_alfa'])
    robo_beta = Robo('Beta', (mapa.largura - 1, mapa.altura - 1), CORES['astar_beta'])

    return mapa, [robo_alfa, robo_beta]


def main():
    mapa, agentes = criar_novo_jogo()
    gui = InterfacePygame(mapa.largura, mapa.altura)
    clock = pygame.time.Clock()

    estado_atual = MENU
    rodando = True
    turno = 0
    botoes_ativos = {}

    while rodando:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                rodando = False

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                pos = event.pos

                if estado_atual == MENU:
                    if 'play' in botoes_ativos and botoes_ativos['play'] and botoes_ativos['play'].collidepoint(pos):
                        estado_atual = JOGANDO
                    elif 'instrucoes' in botoes_ativos and botoes_ativos['instrucoes'] and botoes_ativos[
                        'instrucoes'].collidepoint(pos):
                        estado_atual = INSTRUCOES
                    elif 'quit' in botoes_ativos and botoes_ativos['quit'] and botoes_ativos['quit'].collidepoint(pos):
                        rodando = False

                elif estado_atual == INSTRUCOES:
                    if 'voltar' in botoes_ativos and botoes_ativos['voltar'] and botoes_ativos['voltar'].collidepoint(
                            pos):
                        estado_atual = MENU

                elif estado_atual == JOGANDO:
                    if 'pause' in botoes_ativos and botoes_ativos['pause'] and botoes_ativos['pause'].collidepoint(pos):
                        estado_atual = PAUSADO

                elif estado_atual == PAUSADO:
                    if 'play' in botoes_ativos and botoes_ativos['play'] and botoes_ativos['play'].collidepoint(pos):
                        estado_atual = JOGANDO
                    elif 'restart' in botoes_ativos and botoes_ativos['restart'] and botoes_ativos[
                        'restart'].collidepoint(pos):
                        mapa, agentes = criar_novo_jogo()
                        turno = 0
                        estado_atual = JOGANDO
                    elif 'quit' in botoes_ativos and botoes_ativos['quit'] and botoes_ativos['quit'].collidepoint(pos):
                        rodando = False

                elif estado_atual == FIM:
                    if 'menu' in botoes_ativos and botoes_ativos['menu'] and botoes_ativos['menu'].collidepoint(pos):
                        mapa, agentes = criar_novo_jogo()
                        turno = 0
                        estado_atual = MENU
                    elif 'restart' in botoes_ativos and botoes_ativos['restart'] and botoes_ativos[
                        'restart'].collidepoint(pos):
                        mapa, agentes = criar_novo_jogo()
                        turno = 0
                        estado_atual = JOGANDO
                    elif 'quit' in botoes_ativos and botoes_ativos['quit'] and botoes_ativos['quit'].collidepoint(pos):
                        rodando = False

        if estado_atual == MENU:
            botoes_ativos = gui.tela_menu()
            clock.tick(30)

        elif estado_atual == INSTRUCOES:
            botoes_ativos = gui.tela_instrucoes()
            clock.tick(30)

        elif estado_atual == PAUSADO:
            botoes_ativos = gui.tela_pausa()
            clock.tick(30)

        elif estado_atual == FIM:
            botoes_ativos = gui.tela_fim(agentes)
            clock.tick(30)

        elif estado_atual == JOGANDO:
            agente_atual = agentes[turno % 2]
            inimigo = agentes[(turno + 1) % 2]

            alvos_validos = {p: d for p, d in mapa.minerios.items() if
                             p not in agentes[0].alvos_ignorados and p not in agentes[1].alvos_ignorados}

            if (not alvos_validos and agentes[0].carga == 0 and agentes[1].carga == 0) or (
                    agentes[0].bateria <= 0 and agentes[1].bateria <= 0):
                estado_atual = FIM
                continue

            if agente_atual.bateria <= 0:
                botoes_ativos = gui.tela_jogo(mapa, agentes)
                pygame.time.wait(200)
                turno += 1
                clock.tick(60)
                continue

            # 1. IA DECISÃO
            if not agente_atual.alvo_atual or (
                    agente_atual.alvo_atual not in mapa.minerios and agente_atual.alvo_atual != agente_atual.pos_base):
                agente_atual.alvo_atual = minimax_escolher_alvo(agente_atual, inimigo.pos, mapa.minerios)

                # 2. IA NAVEGAÇÃO
                if agente_atual.alvo_atual:
                    agente_atual.caminho_atual = calcular_caminho_astar(mapa, agente_atual.pos, agente_atual.alvo_atual)

                    if not agente_atual.caminho_atual and agente_atual.pos != agente_atual.alvo_atual:
                        if agente_atual.alvo_atual != agente_atual.pos_base:
                            agente_atual.alvos_ignorados.add(agente_atual.alvo_atual)
                        agente_atual.alvo_atual = None
                        continue

            # 3. ATUAÇÃO
            if agente_atual.caminho_atual:
                proximo_passo = agente_atual.caminho_atual.pop(0)
                agente_atual.pos = proximo_passo

                # NOVO: Verifica armadilha e dobra o dano da bateria
                if agente_atual.pos in mapa.armadilhas:
                    agente_atual.bateria -= 4
                else:
                    agente_atual.bateria -= 2

            # 4. LÓGICA E BASE
            if agente_atual.pos == agente_atual.pos_base:
                agente_atual.descarregar()
            else:
                coletou = agente_atual.tentar_coletar(mapa)
                if coletou:
                    agente_atual.alvo_atual = None

            botoes_ativos = gui.tela_jogo(mapa, agentes)
            pygame.time.wait(200)

            turno += 1
            clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()