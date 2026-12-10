import random


class Mapa:
    def __init__(self, largura, altura):
        self.largura = largura
        self.altura = altura
        self.grade = [[0 for _ in range(largura)] for _ in range(altura)]
        self.chao = [['tile_floor.png' for _ in range(largura)] for _ in range(altura)]
        self.minerios = {}
        self.paredes = set()
        self.armadilhas = set()  # NOVO: Conjunto de armadilhas

    def adicionar_parede(self, x, y):
        self.paredes.add((x, y))
        self.grade[y][x] = 1

    def adicionar_minerio(self, x, y, tipo, valor):
        self.minerios[(x, y)] = {'tipo': tipo, 'valor': valor}
        self.grade[y][x] = 2

    def remover_minerio(self, x, y):
        if (x, y) in self.minerios:
            del self.minerios[(x, y)]
            self.grade[y][x] = 0

    def eh_valido(self, x, y):
        return 0 <= x < self.largura and 0 <= y < self.altura and (x, y) not in self.paredes

    def obter_vizinhos(self, pos):
        x, y = pos
        movimentos = [(0, 1), (1, 0), (0, -1), (-1, 0)]
        vizinhos = [(x + dx, y + dy) for dx, dy in movimentos]
        return [v for v in vizinhos if self.eh_valido(*v)]

    def gerar_mapa_aleatorio(self, num_paredes=25, num_minerios=12, num_armadilhas=6):
        self.grade = [[0 for _ in range(self.largura)] for _ in range(self.altura)]
        self.minerios.clear()
        self.paredes.clear()
        self.armadilhas.clear()  # Limpa armadilhas anteriores

        opcoes_chao = ['tile_floor.png', 'tile_grass.png']
        for y in range(self.altura):
            for x in range(self.largura):
                self.chao[y][x] = random.choice(opcoes_chao)

        posicoes_protegidas = {
            (0, 0), (1, 0), (0, 1),
            (self.largura - 1, self.altura - 1),
            (self.largura - 2, self.altura - 1),
            (self.largura - 1, self.altura - 2)
        }

        # Gera Paredes
        while len(self.paredes) < num_paredes:
            x, y = random.randint(0, self.largura - 1), random.randint(0, self.altura - 1)
            if (x, y) not in posicoes_protegidas:
                self.adicionar_parede(x, y)
                posicoes_protegidas.add((x, y))

        # Gera Armadilhas (tile_blocked)
        adicionadas_armadilhas = 0
        while adicionadas_armadilhas < num_armadilhas:
            x, y = random.randint(0, self.largura - 1), random.randint(0, self.altura - 1)
            if (x, y) not in posicoes_protegidas:
                self.armadilhas.add((x, y))
                posicoes_protegidas.add((x, y))
                adicionadas_armadilhas += 1

        # Gera Minérios
        tipos_minerios = [('ouro', 50), ('prata', 30), ('diamante', 100), ('bronze', 10), ('rubi', 80)]
        adicionados = 0
        while adicionados < num_minerios:
            x, y = random.randint(0, self.largura - 1), random.randint(0, self.altura - 1)
            if (x, y) not in posicoes_protegidas:
                tipo, valor = random.choice(tipos_minerios)
                self.adicionar_minerio(x, y, tipo, valor)
                posicoes_protegidas.add((x, y))
                adicionados += 1