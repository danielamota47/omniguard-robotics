# evasion.py: rota de fuga de um intruso que tenta evitar os drones

from __future__ import annotations
import heapq
from .graph import Grafo

# Penalização por cada unidade de distância dentro do alcance de visão.
PESO_PERIGO = 2.0
# Penalização de um nó onde já está um drone.
PENALIZACAO_OCUPADO = 1000.0


# Quanto mais perto estiver um drone visível, maior é o perigo do nó.
def calcular_perigo(g: Grafo, no: str, posicoes_drones: list[str], alcance_visao: float) -> float:
    perigo = 0.0
    for posicao in posicoes_drones:
        distancia = g.distancia_euclidiana(no, posicao)
        if distancia >= alcance_visao:
            continue
        if posicao == no:
            perigo += PENALIZACAO_OCUPADO
        else:
            perigo += PESO_PERIGO * (alcance_visao - distancia)
    return perigo


# Devolve o próximo nó da rota com menor custo mais perigo.
# O intruso só vê os drones que estão ao seu alcance no momento da decisão.
# Fica parado se não houver rota ou se o próximo nó tiver um drone.
def proximo_no_de_fuga(
    g: Grafo,
    origem: str,
    saidas: frozenset[str],
    posicoes_drones: list[str],
    alcance_visao: float,
) -> str:
    visiveis = [
        posicao for posicao in posicoes_drones
        if g.distancia_euclidiana(origem, posicao) < alcance_visao
    ]

    # Cada entrada guarda o primeiro passo do caminho que lá chegou.
    fronteira: list[tuple[float, int, str, str]] = [(0.0, 0, origem, origem)]
    melhor = {origem: 0.0}
    contador = 0

    while fronteira:
        custo, _, no, primeiro = heapq.heappop(fronteira)
        if custo != melhor.get(no):
            continue
        if no in saidas:
            return origem if primeiro in visiveis else primeiro

        for vizinho, custo_aresta in g.vizinhos(no):
            novo_custo = custo + custo_aresta + calcular_perigo(g, vizinho, visiveis, alcance_visao)
            if novo_custo < melhor.get(vizinho, float("inf")):
                melhor[vizinho] = novo_custo
                contador += 1
                passo = vizinho if no == origem else primeiro
                heapq.heappush(fronteira, (novo_custo, contador, vizinho, passo))

    return origem