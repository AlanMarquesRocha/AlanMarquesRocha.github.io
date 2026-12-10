import pygame
import os
import math

TAMANHO_CELULA = 64
CORES = {
    'grid': (50, 50, 50),
    'bg': (20, 25, 30),
    'bg_ceu': (113, 197, 207),
    'astar_alfa': (0, 150, 255),
    'astar_beta': (255, 100, 0),
    'texto': (255, 255, 255),
    'destaque': (255, 215, 0),
    'sombra': (40, 40, 40)
}


class InterfacePygame:
    def __init__(self, largura_mapa, altura_mapa):
        pygame.init()
        self.largura = largura_mapa * TAMANHO_CELULA
        self.altura = altura_mapa * TAMANHO_CELULA + 100
        self.tela = pygame.display.set_mode((self.largura, self.altura))
        pygame.display.set_caption("PP01 - Arena Bot")

        self.diretorio_base = os.path.dirname(os.path.abspath(__file__))

        self.fonte_pequena = self.carregar_fonte(20)
        self.fonte = self.carregar_fonte(28)
        self.fonte_grande = self.carregar_fonte(45)

        self.assets, self.ui = self.carregar_assets()

    def carregar_fonte(self, tamanho):
        caminho_fonts = os.path.join(self.diretorio_base, "fonts")
        if os.path.exists(caminho_fonts):
            for arquivo in os.listdir(caminho_fonts):
                if arquivo.endswith(".ttf") or arquivo.endswith(".otf"):
                    return pygame.font.Font(os.path.join(caminho_fonts, arquivo), tamanho)
        return pygame.font.SysFont("Courier", tamanho, bold=True)

    def carregar_assets(self):
        assets = {}
        ui = {}
        caminho_assets = os.path.join(self.diretorio_base, "assets")

        # Adicionado o 'tile_blocked.png'
        img_jogo = ['robo_alfa.png', 'robo_beta.png', 'tile_floor.png', 'tile_wall.png', 'tile_grass.png',
                    'ouro.png', 'prata.png', 'bronze.png', 'diamante.png', 'rubi.png', 'tile_blocked.png']
        for img in img_jogo:
            path = os.path.join(caminho_assets, img)
            if os.path.exists(path):
                assets[img] = pygame.transform.scale(pygame.image.load(path).convert_alpha(),
                                                     (TAMANHO_CELULA, TAMANHO_CELULA))

        img_ui = ['logo.png', 'panel_bg.png', 'btn_play.png', 'btn_pause.png', 'btn_restart.png', 'trophy.png',
                  'icon_negado.png', 'icon_star.png', 'bateria_full.png', 'bateria_medium.png', 'bateria_low.png',
                  'bateria_empty.png', 'carga_full.png', 'carga_medium.png', 'carga_empty.png']
        for img in img_ui:
            path = os.path.join(caminho_assets, img)
            if os.path.exists(path):
                ui[img] = pygame.image.load(path).convert_alpha()

        return assets, ui

    def desenhar_imagem_centralizada(self, img_key, y_offset, x_offset=0):
        if img_key in self.ui:
            img = self.ui[img_key]
            rect = img.get_rect(center=(self.largura // 2 + x_offset, self.altura // 2 + y_offset))

            mouse_pos = pygame.mouse.get_pos()
            clicado = pygame.mouse.get_pressed()[0]
            if rect.collidepoint(mouse_pos) and clicado:
                rect.y += 4

            self.tela.blit(img, rect)
            return rect
        return None

    def desenhar_texto_centralizado(self, texto, y_offset, fonte, cor, x_offset=0):
        superficie = fonte.render(texto, True, cor)
        sombra = fonte.render(texto, True, CORES['sombra'])

        rect_sombra = sombra.get_rect(center=(self.largura // 2 + x_offset + 3, self.altura // 2 + y_offset + 3))
        rect = superficie.get_rect(center=(self.largura // 2 + x_offset, self.altura // 2 + y_offset))

        self.tela.blit(sombra, rect_sombra)
        self.tela.blit(superficie, rect)
        return rect

    def tela_menu(self):
        self.tela.fill(CORES['bg_ceu'])
        chao_y = self.altura - TAMANHO_CELULA
        for x in range(0, self.largura, TAMANHO_CELULA):
            if 'tile_grass.png' in self.assets:
                self.tela.blit(self.assets['tile_grass.png'], (x, chao_y))

        self.desenhar_imagem_centralizada('logo.png', -200)

        offset_y = math.sin(pygame.time.get_ticks() / 200.0) * 15
        if 'robo_alfa.png' in self.assets and 'robo_beta.png' in self.assets:
            img_alfa = pygame.transform.rotozoom(self.assets['robo_alfa.png'], 60, 1.5)
            img_beta = pygame.transform.rotozoom(self.assets['robo_beta.png'], -60, 1.5)

            self.tela.blit(img_alfa,
                           img_alfa.get_rect(center=(self.largura // 2 - 80, self.altura // 2 - 40 + offset_y)))
            self.tela.blit(img_beta,
                           img_beta.get_rect(center=(self.largura // 2 + 80, self.altura // 2 - 40 + offset_y)))

        y_botoes = 130
        rect_play = self.desenhar_imagem_centralizada('btn_play.png', y_botoes, x_offset=-140)
        rect_inst = self.desenhar_imagem_centralizada('icon_star.png', y_botoes, x_offset=0)
        rect_quit = self.desenhar_imagem_centralizada('icon_negado.png', y_botoes, x_offset=140)

        if rect_play: self.desenhar_texto_centralizado("JOGAR", y_botoes + 60, self.fonte_pequena, CORES['texto'],
                                                       x_offset=-140)
        if rect_inst: self.desenhar_texto_centralizado("REGRAS", y_botoes + 60, self.fonte_pequena, CORES['texto'],
                                                       x_offset=0)
        if rect_quit: self.desenhar_texto_centralizado("SAIR", y_botoes + 60, self.fonte_pequena, CORES['texto'],
                                                       x_offset=140)

        self.desenhar_texto_centralizado("Feito pelo Prof. Alan Rocha", self.altura // 2 - 20, self.fonte_pequena,
                                         CORES['texto'])

        pygame.display.flip()
        return {'play': rect_play, 'instrucoes': rect_inst, 'quit': rect_quit}

    def tela_instrucoes(self):
        self.tela.fill(CORES['bg_ceu'])
        self.desenhar_imagem_centralizada('panel_bg.png', 0)

        self.desenhar_texto_centralizado("PONTUACAO E REGRAS", -130, self.fonte_grande, CORES['destaque'])

        # Adicionado o Tile Blocked nas instruções
        itens = [('diamante.png', 'Diamante: 100 pts'), ('rubi.png', 'Rubi: 80 pts'),
                 ('ouro.png', 'Ouro: 50 pts'), ('prata.png', 'Prata: 30 pts'),
                 ('bronze.png', 'Bronze: 10 pts'), ('tile_blocked.png', 'Armadilha: -4 Bateria')]

        y_offset = -75
        for img_nome, txt in itens:
            if img_nome in self.assets:
                self.tela.blit(pygame.transform.scale(self.assets[img_nome], (30, 30)),
                               (self.largura // 2 - 140, self.altura // 2 + y_offset - 15))
            # Destaque em vermelho para a armadilha
            cor_txt = (255, 100, 100) if img_nome == 'tile_blocked.png' else CORES['texto']
            self.desenhar_texto_centralizado(txt, y_offset, self.fonte_pequena, cor_txt, x_offset=10)
            y_offset += 32

        self.desenhar_texto_centralizado("CARGA: Limite de itens na mochila (Max 3).", 140, self.fonte_pequena,
                                         CORES['destaque'])
        self.desenhar_texto_centralizado("Ao encher, o robô deve voltar à base.", 165, self.fonte_pequena,
                                         CORES['texto'])

        rect_voltar = self.desenhar_imagem_centralizada('icon_negado.png', 240)
        if rect_voltar:
            self.desenhar_texto_centralizado("VOLTAR", 290, self.fonte_pequena, CORES['texto'])

        pygame.display.flip()
        return {'voltar': rect_voltar}

    def tela_pausa(self):
        overlay = pygame.Surface((self.largura, self.altura))
        overlay.set_alpha(150)
        overlay.fill((0, 0, 0))
        self.tela.blit(overlay, (0, 0))

        self.desenhar_imagem_centralizada('panel_bg.png', 0)
        self.desenhar_texto_centralizado("JOGO PAUSADO", -60, self.fonte_grande, CORES['destaque'])

        btn_y = 30
        rect_play = self.desenhar_imagem_centralizada('btn_play.png', btn_y, x_offset=-110)
        rect_restart = self.desenhar_imagem_centralizada('btn_restart.png', btn_y, x_offset=110)
        rect_quit = self.desenhar_imagem_centralizada('icon_negado.png', -100, x_offset=200)

        if rect_play: self.desenhar_texto_centralizado("VOLTAR", btn_y + 60, self.fonte_pequena, CORES['texto'],
                                                       x_offset=-110)
        if rect_restart: self.desenhar_texto_centralizado("REINICIAR", btn_y + 60, self.fonte_pequena, CORES['texto'],
                                                          x_offset=110)

        pygame.display.flip()
        return {'play': rect_play, 'restart': rect_restart, 'quit': rect_quit}

    def tela_fim(self, agentes):
        self.tela.fill(CORES['bg_ceu'])
        chao_y = self.altura - TAMANHO_CELULA
        for x in range(0, self.largura, TAMANHO_CELULA):
            if 'tile_grass.png' in self.assets:
                self.tela.blit(self.assets['tile_grass.png'], (x, chao_y))

        self.desenhar_imagem_centralizada('panel_bg.png', -10)
        self.desenhar_imagem_centralizada('trophy.png', -160)

        self.desenhar_texto_centralizado("PONTUACAO GERAL", -80, self.fonte_grande, CORES['destaque'])

        y_pos = -20
        for a in agentes:
            txt = f"{a.nome}: {a.pontuacao} pontos"
            self.desenhar_texto_centralizado(txt, y_pos, self.fonte, a.cor)
            y_pos += 40

        btn_y = 100
        rect_menu = self.desenhar_imagem_centralizada('btn_play.png', btn_y, x_offset=-130)
        rect_restart = self.desenhar_imagem_centralizada('btn_restart.png', btn_y, x_offset=0)
        rect_quit = self.desenhar_imagem_centralizada('icon_negado.png', btn_y, x_offset=130)

        if rect_menu: self.desenhar_texto_centralizado("MENU", btn_y + 60, self.fonte_pequena, CORES['texto'],
                                                       x_offset=-130)
        if rect_restart: self.desenhar_texto_centralizado("NOVO JOGO", btn_y + 60, self.fonte_pequena, CORES['texto'],
                                                          x_offset=0)
        if rect_quit: self.desenhar_texto_centralizado("SAIR", btn_y + 60, self.fonte_pequena, CORES['texto'],
                                                       x_offset=130)

        pygame.display.flip()
        return {'menu': rect_menu, 'restart': rect_restart, 'quit': rect_quit}

    def tela_jogo(self, mapa, agentes):
        self.tela.fill(CORES['bg'])

        # 1. Desenha Chão e Paredes
        for y in range(mapa.altura):
            for x in range(mapa.largura):
                rect = (x * TAMANHO_CELULA, y * TAMANHO_CELULA, TAMANHO_CELULA, TAMANHO_CELULA)
                chao_img = mapa.chao[y][x]
                if chao_img in self.assets:
                    self.tela.blit(self.assets[chao_img], rect)

                if (x, y) in mapa.paredes:
                    if 'tile_wall.png' in self.assets:
                        self.tela.blit(self.assets['tile_wall.png'], rect)
                    else:
                        pygame.draw.rect(self.tela, (100, 100, 100), rect)

        # 2. Desenha Armadilhas
        for (x, y) in mapa.armadilhas:
            if 'tile_blocked.png' in self.assets:
                self.tela.blit(self.assets['tile_blocked.png'], (x * TAMANHO_CELULA, y * TAMANHO_CELULA))

        # 3. Desenha Minérios
        for (x, y), dados in mapa.minerios.items():
            img_nome = f"{dados['tipo']}.png"
            if img_nome in self.assets:
                self.tela.blit(self.assets[img_nome], (x * TAMANHO_CELULA, y * TAMANHO_CELULA))

        # 4. Desenha Caminhos A*
        for agente in agentes:
            if len(agente.caminho_atual) > 0:
                pontos = [(x * TAMANHO_CELULA + 32, y * TAMANHO_CELULA + 32) for x, y in agente.caminho_atual]
                pontos.insert(0, (agente.pos[0] * TAMANHO_CELULA + 32, agente.pos[1] * TAMANHO_CELULA + 32))
                pygame.draw.lines(self.tela, agente.cor, False, pontos, 4)

        # 5. Desenha Robôs e Alvos
        for agente in agentes:
            img = 'robo_alfa.png' if agente.nome == 'Alfa' else 'robo_beta.png'
            if img in self.assets:
                self.tela.blit(self.assets[img], (agente.pos[0] * TAMANHO_CELULA, agente.pos[1] * TAMANHO_CELULA))
            if agente.alvo_atual:
                pygame.draw.circle(self.tela, agente.cor,
                                   (agente.alvo_atual[0] * TAMANHO_CELULA + 32,
                                    agente.alvo_atual[1] * TAMANHO_CELULA + 32), 15, 3)

        # 6. Desenha HUD
        y_hud = self.altura - 95
        for i, a in enumerate(agentes):
            y_linha = y_hud + (i * 45)

            self.tela.blit(self.fonte.render(f"{a.nome} | Pts: {a.pontuacao:03d}", True, a.cor), (20, y_linha + 10))

            # Bateria
            if a.bateria > 75:
                bat_img = 'bateria_full.png'
            elif a.bateria > 40:
                bat_img = 'bateria_medium.png'
            elif a.bateria > 0:
                bat_img = 'bateria_low.png'
            else:
                bat_img = 'bateria_empty.png'

            if bat_img in self.ui:
                self.tela.blit(pygame.transform.scale(self.ui[bat_img], (40, 28)), (320, y_linha + 6))
            self.tela.blit(self.fonte_pequena.render(f"{max(0, a.bateria)}%", True, CORES['texto']),
                           (370, y_linha + 10))

            # Carga
            carga_img = 'carga_empty.png'
            if a.carga == a.carga_maxima:
                carga_img = 'carga_full.png'
            elif a.carga > 0:
                carga_img = 'carga_medium.png'

            if carga_img in self.ui:
                self.tela.blit(pygame.transform.scale(self.ui[carga_img], (45, 30)), (460, y_linha + 5))
            self.tela.blit(self.fonte_pequena.render(f"{a.carga}/{a.carga_maxima}", True, CORES['texto']),
                           (515, y_linha + 10))

        # Botão Pause
        rect_pause = None
        if 'btn_pause.png' in self.ui:
            img_pause = self.ui['btn_pause.png']
            rect_pause = img_pause.get_rect(bottomright=(self.largura - 20, self.altura - 20))

            mouse_pos = pygame.mouse.get_pos()
            clicado = pygame.mouse.get_pressed()[0]
            if rect_pause.collidepoint(mouse_pos) and clicado:
                rect_pause.y += 4

            self.tela.blit(img_pause, rect_pause)

        pygame.display.flip()
        return {'pause': rect_pause}