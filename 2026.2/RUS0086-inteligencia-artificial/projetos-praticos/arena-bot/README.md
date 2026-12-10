# 🤖 Arena Bot: Sistema Competitivo de Coleta

Código-base do **Projeto Prático 01 (PP01)** da disciplina **RUS0086 · Inteligência Artificial** (2026.2).

Dois robôs (Alfa e Beta) disputam minérios em um mapa com paredes e armadilhas, usando busca A*, Minimax e uma base de conhecimento com regras lógicas.

## ▶️ Como executar

```bash
pip install -r requirements.txt
python main.py
```

## 🗂️ Arquivos

| Arquivo | Descrição |
|:--|:--|
| `main.py` | Laço principal do jogo |
| `mapa.py` | Geração do mapa (paredes, minérios e armadilhas) |
| `agentes.py` | Definição dos robôs |
| `astar.py` | Busca A* com heurística de Manhattan |
| `minimax.py` | Escolha de alvo com Minimax |
| `logica.py` | Base de conhecimento do robô |
| `pygame_interface.py` | Interface gráfica (Pygame) |
| `gera-imgs.py` | Utilitário para gerar as imagens do jogo |
| `assets/`, `fonts/` | Imagens e fontes usadas na interface |

A especificação completa está em [RUS0086_IA_PP01.pdf](../RUS0086_IA_PP01.pdf).
