# Visualizador do Algoritmo A*

Projeto em Python + Pygame que mostra, passo a passo, como o A* encontra o menor caminho numa grade.

## Estrutura

```
RUS0086_IA_lista-04/
├── astar.py          # o algoritmo A* (independente da interface)
├── main.py           # interface gráfica (Pygame)
├── requirements.txt
└── README.md
```

## Como abrir no PyCharm

1. Baixe (ou clone) o repositório e localize a pasta `RUS0086_IA_lista-04`.
2. No PyCharm: **File → Open…** e selecione a pasta.
3. Configure um interpretador (o PyCharm normalmente sugere criar um *virtualenv*; aceite).
   Python 3.10 ou superior.
4. Abra `requirements.txt` e clique em **Install requirements**
   (ou, no terminal do PyCharm: `pip install -r requirements.txt`).
5. Clique com o botão direito em `main.py` → **Run 'main'**.

## Controles

| Ação | Tecla / mouse |
|---|---|
| Colocar início, objetivo e depois paredes | Botão esquerdo (pode arrastar) |
| Apagar célula | Botão direito |
| Iniciar / pausar | ESPAÇO |
| Avançar um passo | N |
| Trocar heurística | H |
| Movimento diagonal | D |
| Obstáculos aleatórios | M |
| Velocidade | + / - |
| Limpar busca / limpar tudo | R / C |

Passe o mouse sobre uma célula visitada para ver seus valores **g**, **h** e **f**.

## Como o A* funciona

Cada célula `n` recebe uma nota `f(n) = g(n) + h(n)`:

- **g(n)** – custo real do início até `n`;
- **h(n)** – estimativa (heurística) do custo de `n` até o objetivo.

O algoritmo mantém uma **lista aberta** (fila de prioridade com os nós a explorar, em azul)
e uma **lista fechada** (nós já expandidos, em laranja). A cada passo ele retira da lista
aberta o nó de menor `f`, marca-o como fechado e atualiza os vizinhos se encontrar um
caminho mais barato até eles. Quando o objetivo sai da lista aberta, o caminho é
reconstruído seguindo os "pais" de cada nó.

## Experimentos sugeridos

- Compare **Manhattan** com **Dijkstra (h=0)**: o resultado tem o mesmo custo, mas Dijkstra
  expande muito mais nós. É a heurística que dá "direção" à busca.
- Ligue o **movimento diagonal** e use **Octil**: é a heurística correta para 8 direções.
  Com diagonal ligada, Manhattan superestima o custo (deixa de ser *admissível*) e pode
  achar caminhos que não são os mais curtos.
- Faça um "U" de paredes entre início e objetivo e observe a busca contornando o obstáculo.