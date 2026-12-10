from logica import configurar_bc_robo

class Robo:
    def __init__(self, nome, pos_inicial, cor):
        self.nome = nome
        self.pos = pos_inicial
        self.pos_base = pos_inicial  # A base é onde ele nasce
        self.cor = cor
        self.bateria = 100
        self.carga = 0
        self.carga_maxima = 3
        self.pontuacao = 0
        self.bc = configurar_bc_robo()
        self.caminho_atual = []
        self.alvo_atual = None
        self.alvos_ignorados = set() # Minerios cercados por paredes

    def ler_sensores(self):
        return {
            'bateria_alta': self.bateria > 10,
            'carga_cheia': self.carga >= self.carga_maxima
        }

    def tentar_coletar(self, mapa):
        sensores = self.ler_sensores()
        inferencias = self.bc.inferir(sensores)

        if 'coleta_permitida' in inferencias and self.pos in mapa.minerios:
            minerio = mapa.minerios[self.pos]
            self.pontuacao += minerio['valor']
            self.carga += 1
            mapa.remover_minerio(*self.pos)
            self.alvo_atual = None
            return True
        return False

    def descarregar(self):
        if self.carga > 0:
            self.pontuacao += (self.carga * 10) # Bônus de entrega
            self.carga = 0
            self.bateria = 100
            self.alvos_ignorados.clear() # Tenta de novo se o inimigo liberou espaço
            self.alvo_atual = None