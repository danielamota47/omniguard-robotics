# recharge.py: cálculo de rotas de recarga para drones

from __future__ import annotations
import heapq
from .agents import Drone
from .graph import Grafo, TipoNo, tempo_travessia


# Calcula a energia usada para percorrer uma ligação.
def calcular_consumo(custo_aresta: float, drone: Drone) -> float:
    return max(0.5, tempo_travessia(custo_aresta, drone.velocidade) * drone.custo_operacional)


def melhor_rota_a_recarga(g: Grafo, drone: Drone) -> tuple[str, float, list[str]] | None:
    inicio = drone.localizacao
    distancias = {inicio: 0.0}
    pais: dict[str, str | None] = {inicio: None}
    fronteira: list[tuple[float, str]] = [(0.0, inicio)]

    while fronteira:
        consumo_atual, atual = heapq.heappop(fronteira)
        if consumo_atual != distancias.get(atual):
            continue
        for vizinho, custo_aresta in g.vizinhos(atual):
            consumo = calcular_consumo(custo_aresta, drone)
            novo_consumo = consumo_atual + consumo
            if novo_consumo < distancias.get(vizinho, float("inf")):
                distancias[vizinho] = novo_consumo
                pais[vizinho] = atual
                heapq.heappush(fronteira, (novo_consumo, vizinho))

    melhor: tuple[str, float, list[str]] | None = None
    for estacao in g.nos_do_tipo(TipoNo.RECARGA):
        consumo = distancias.get(estacao.id)
        if not estacao.disponivel or consumo is None:
            continue
        if consumo > drone.autonomia:
            continue

        caminho = [estacao.id]
        while caminho[-1] != inicio:
            anterior = pais[caminho[-1]]
            if anterior is None:
                caminho = []
                break
            caminho.append(anterior)
        if not caminho:
            continue
        caminho.reverse()

        if melhor is None or consumo < melhor[1]:
            melhor = (estacao.id, consumo, caminho)
    return melhor


# Indica se o drone vai carregar antes de continuar a missão.
def necessita_recarga(g: Grafo, drone: Drone, reserva: float) -> bool:
    atual = g.no(drone.localizacao)
    if atual.tipo == TipoNo.RECARGA and atual.disponivel:
        #numa estação o consumo até à recarga é zero, aplica-se só a reserva
        #uma recarga já iniciada continua até a bateria ficar cheia
        return drone.autonomia < drone.autonomia_maxima and (drone.em_recarga or drone.autonomia <= reserva)
    rota = melhor_rota_a_recarga(g, drone)
    return rota is not None and drone.autonomia <= rota[1] + reserva
