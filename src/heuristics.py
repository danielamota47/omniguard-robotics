# heuristics.py: heurísticas próprias utilizadas pelos algoritmos de procura

from __future__ import annotations
import heapq
import math
from typing import Callable
from .graph import Grafo

Heuristica = Callable[[Grafo, str, frozenset[str]], float]


# Calcula as menores distâncias a partir dos custos iniciais.
def _calcular_distancias(
    adjacencias: dict[str, list[tuple[str, float]]],
    iniciais: dict[str, float],
) -> dict[str, float]:
    # Começa pelos nós com custo inicial conhecido.
    distancias = iniciais.copy()
    fronteira = [(custo, no) for no, custo in distancias.items()]
    heapq.heapify(fronteira)

    # Atualiza as distâncias quando encontra um caminho mais barato.
    while fronteira:
        custo_atual, atual = heapq.heappop(fronteira)
        if custo_atual != distancias.get(atual):
            continue
        for vizinho, custo_aresta in adjacencias[atual]:
            novo_custo = custo_atual + custo_aresta
            if novo_custo < distancias.get(vizinho, float("inf")):
                distancias[vizinho] = novo_custo
                heapq.heappush(fronteira, (novo_custo, vizinho))
    return distancias


# Inclui todas as arestas para obter limites mesmo com bloqueios.
def _criar_adjacencias(g: Grafo) -> dict[str, list[tuple[str, float]]]:
    adjacencias = {no.id: [] for no in g.nos()}
    for origem, destino, custo in g.arestas():
        adjacencias[origem].append((destino, custo))
        adjacencias[destino].append((origem, custo))
    return adjacencias


# Estima o custo pela maior desigualdade triangular entre marcos.
def criar_h_alt(g: Grafo, marcos: tuple[str, ...]) -> Heuristica:
    if not marcos:
        raise ValueError("A heurística ALT precisa de pelo menos um marco.")
    for marco in marcos:
        g.no(marco)

    adjacencias = _criar_adjacencias(g)

    # Guarda as distâncias para reutilizar em cada estimativa.
    distancias_por_marco = {
        marco: _calcular_distancias(adjacencias, {marco: 0.0})
        for marco in marcos
    }

    def h_alt(grafo: Grafo, no: str, objetivos: frozenset[str]) -> float:
        if grafo is not g:
            raise ValueError("A heurística ALT pertence ao grafo de origem.")
        if not objetivos:
            return 0.0
        # Cada marco dá um limite para o custo até ao objetivo.
        limites = []
        for objetivo in objetivos:
            limites_por_marco = [
                abs(distancias[objetivo] - distancias[no])
                for distancias in distancias_por_marco.values()
                if objetivo in distancias and no in distancias
            ]
            limites.append(max(limites_por_marco, default=0.0))
        # O objetivo mais próximo determina a estimativa.
        return min(limites)

    return h_alt


def criar_h_relaxada(g: Grafo):
    adjacencias = _criar_adjacencias(g)

    cache: dict[str, dict[str, float]] = {}

    def distancias_a(objetivo: str) -> dict[str, float]:
        # Calcula uma vez por objetivo e reutiliza a tabela.
        if objetivo in cache:
            return cache[objetivo]
        g.no(objetivo)
        distancias = _calcular_distancias(adjacencias, {objetivo: 0.0})
        cache[objetivo] = distancias
        return distancias

    def h_relaxada(grafo: Grafo, no: str, objetivos: frozenset[str]) -> float:
        if grafo is not g:
            raise ValueError("A heurística relaxada pertence ao grafo de origem.")
        if not objetivos:
            return 0.0
        return min(distancias_a(objetivo).get(no, 0.0) for objetivo in objetivos)

    return h_relaxada


def h_zero(g: Grafo, n: str, objetivos: frozenset[str]) -> float:
    return 0.0 #com h=0, A* reduz-se a UCS

def h_euclidiana(g: Grafo, n: str, objetivos: frozenset[str]) -> float:
    #admissível e consistente porque custo da aresta = distância euclidiana
    return min(g.distancia_euclidiana(n, o) for o in objetivos)


def _criar_rede_portais(
    g: Grafo,
    portais: dict[int, list[str]],
    cruzamentos: list[tuple[str, str, float]],
    escala: float,
) -> dict[str, list[tuple[str, float]]]:
    adjacencias: dict[str, list[tuple[str, float]]] = {
        portal: [] for nos in portais.values() for portal in nos
    }

    def ligar(origem: str, destino: str, custo: float) -> None:
        adjacencias[origem].append((destino, custo))
        adjacencias[destino].append((origem, custo))

    # Mantém os custos das ligações entre zonas.
    for origem, destino, custo in cruzamentos:
        ligar(origem, destino, custo)

    # Dentro de cada zona, usa a distância direta à escala do grafo.
    for nos in portais.values():
        for indice, origem in enumerate(nos):
            for destino in nos[indice + 1 :]:
                custo = escala * g.distancia_euclidiana(origem, destino)
                ligar(origem, destino, custo)
    return adjacencias


def _preparar_zonas(g: Grafo, largura: float) -> tuple[
    dict[str, int], dict[int, list[str]], dict[str, list[tuple[str, float]]], float
]:
    # Divide o mapa em zonas e calcula uma escala para as distâncias.
    zonas = {no.id: math.floor(no.posicao[0] / largura) for no in g.nos()}
    arestas = list(g.arestas())
    escala = min(
        [1.0]
        + [
            custo / distancia
            for origem, destino, custo in arestas
            if (distancia := g.distancia_euclidiana(origem, destino)) > 0
        ]
    )

    # Identifica os nós que ligam zonas diferentes.
    conjuntos: dict[int, set[str]] = {}
    cruzamentos: list[tuple[str, str, float]] = []
    for origem, destino, custo in arestas:
        if zonas[origem] == zonas[destino]:
            continue
        if not (g.transitavel(origem) and g.transitavel(destino)):
            continue
        conjuntos.setdefault(zonas[origem], set()).add(origem)
        conjuntos.setdefault(zonas[destino], set()).add(destino)
        cruzamentos.append((origem, destino, custo))

    # Prepara a rede usada para estimar distâncias entre zonas.
    portais = {zona: sorted(nos) for zona, nos in conjuntos.items()}
    adjacencias = _criar_rede_portais(g, portais, cruzamentos, escala)
    return zonas, portais, adjacencias, escala


def criar_h_zonas(g: Grafo, largura: float = 4.0):
    if largura <= 0:
        raise ValueError("A largura da zona tem de ser positiva.")

    versao = -1
    zonas: dict[str, int] = {}
    portais: dict[int, list[str]] = {}
    adjacencias: dict[str, list[tuple[str, float]]] = {}
    cache: dict[str, dict[str, float]] = {}
    escala = 1.0

    def reconstruir() -> None:
        nonlocal versao, zonas, portais, adjacencias, cache, escala
        zonas, portais, adjacencias, escala = _preparar_zonas(g, largura)

        cache = {}
        versao = g.versao

    def distancias_portais(objetivo: str) -> dict[str, float]:
        # Reutiliza as distâncias já calculadas para este objetivo.
        if objetivo in cache:
            return cache[objetivo]
        # Começa pelos portais da zona do objetivo.
        distancias = {
            portal: escala * g.distancia_euclidiana(objetivo, portal)
            for portal in portais.get(zonas[objetivo], [])
        }
        distancias = _calcular_distancias(adjacencias, distancias)
        cache[objetivo] = distancias
        return distancias

    def h_zonas(grafo: Grafo, no: str, objetivos: frozenset[str]) -> float:
        if grafo is not g:
            raise ValueError("A heurística por zonas pertence ao grafo de origem.")
        if not objetivos:
            return 0.0
        # Reconstrói a rede quando muda a topologia.
        if versao != g.versao:
            reconstruir()

        # Combina a distância direta com a estimativa pelos portais.
        limites = []
        for objetivo in objetivos:
            direta = escala * g.distancia_euclidiana(no, objetivo)
            if zonas[no] == zonas[objetivo]:
                limites.append(direta)
                continue
            distancias = distancias_portais(objetivo)
            via_portais = min(
                (
                    escala * g.distancia_euclidiana(no, portal)
                    + distancias.get(portal, float("inf"))
                    for portal in portais.get(zonas[no], [])
                ),
                default=float("inf"),
            )
            limites.append(max(direta, via_portais) if math.isfinite(via_portais) else direta)
        return min(limites)

    return h_zonas
