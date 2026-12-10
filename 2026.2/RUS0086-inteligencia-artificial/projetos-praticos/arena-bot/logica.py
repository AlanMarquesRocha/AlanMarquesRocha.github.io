class BaseConhecimento:
    def __init__(self):
        self.regras = []

    def adicionar_regra(self, condicao_func, acao):
        self.regras.append((condicao_func, acao))

    def inferir(self, estado_sensores):
        fatos_derivados = set()
        for condicao, acao in self.regras:
            if condicao(estado_sensores):
                fatos_derivados.add(acao)
        return fatos_derivados

def configurar_bc_robo():
    bc = BaseConhecimento()
    # Regra 1: Bateria OK e Carga NÃO cheia -> Pode Coletar
    bc.adicionar_regra(
        lambda s: s['bateria_alta'] and not s['carga_cheia'],
        'coleta_permitida'
    )
    # Regra 2: Carga Cheia -> Voltar para Base
    bc.adicionar_regra(
        lambda s: s['carga_cheia'],
        'precisa_descarregar'
    )
    return bc