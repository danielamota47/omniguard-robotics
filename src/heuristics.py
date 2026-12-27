"""Heurísticas para estimar o custo restante no grafo."""

from __future__ import annotations

import heapq
import math
from typing import Callable

from .graph import Grafo


# Uma heurística recebe o grafo, o nó atual e os objetivos.
Heuristica = Callable[[Grafo, str, frozenset[str]], float]

# Cria as adjacências com todas as passagens abertas.
def _adjacencias_abertas(g: Grafo) -> dict[str, list[tuple[str, float]]]:
    adjacencias = {no.id: [] for no in g.nos()}
    for origem, destino, custo in g.arestas():
        adjacencias[origem].append((destino, custo))
        adjacencias[destino].append((origem, custo))
    return adjacencias

# Calcula os custos mínimos a partir dos nós iniciais.
def _distancias_minimas(
    adjacencias: dict[str, list[tuple[str, float]]],
    iniciais: dict[str, float],
    ) -> dict[str, float]:
    distancias = iniciais.copy()
    fronteira = [(custo, no) for no, custo in distancias.items()]
    heapq.heapify(fronteira)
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

# Devolve zero como estimativa do custo restante.
def h_zero(g: Grafo, n: str, objetivos: frozenset[str]) -> float:
    return 0.0

# Calcula a distância em linha reta ao objetivo mais próximo.
def h_euclidiana(g: Grafo, n: str, objetivos: frozenset[str]) -> float:
    #admissível e consistente porque custo da aresta = distância euclidiana
    return min(g.distancia_euclidiana(n, o) for o in objetivos)

# Prepara a heurística ALT com distâncias a marcos.
def criar_h_alt(g: Grafo, marcos: tuple[str, ...]) -> Heuristica:
    if not marcos:
        raise ValueError("A heurística ALT precisa de pelo menos um marco.")
    for marco in marcos:
        g.no(marco)

    adjacencias = _adjacencias_abertas(g)
    distancias_por_marco = {
        marco: _distancias_minimas(adjacencias, {marco: 0.0})
        for marco in marcos
    }

    # Estima o custo usando as distâncias aos marcos.
    def h_alt(
        grafo: Grafo,
        no: str,
        objetivos: frozenset[str],
        ) -> float:
         if not objetivos:
            return 0.0
        # Cada marco dá um limite. Primeiro
        # Primeiro escolhe o maior por objetivo, depois o menor entre objetivos.
        limites_por_objetivo = []
        for objetivo in objetivos:
            limites = [
                abs(distancias[objetivo] - distancias[no])
                for distancias in distancias_por_marco.values()
                if objetivo in distancias and no in distancias
            ]
            limites_por_objetivo.append(max(limites, default=0.0))
        return min(limites_por_objetivo, default=0.0)

    return h_alt

# Prepara a heurística do grafo com todas as passagens abertas.
def criar_h_relaxada(g: Grafo) -> Heuristica:
    """Prepara e reutiliza distâncias ao objetivo no grafo relaxado."""
    adjacencias = _adjacencias_abertas(g)
    cache: dict[str, dict[str, float]] = {}

    # Calcula e guarda as distâncias até um objetivo.
    def distancias_a(objetivo: str) -> dict[str, float]:
        # Calcula apenas os objetivos pedidos, evitando uma procura por nó.
        if objetivo in cache:
            return cache[objetivo]
        g.no(objetivo)  # valida o identificador antes de iniciar a procura
        distancias = _distancias_minimas(adjacencias, {objetivo: 0.0})
        cache[objetivo] = distancias
        return distancias

    # Devolve o menor custo guardado até aos objetivos.
    def h_relaxada(
        grafo: Grafo,
        no: str,
        objetivos: frozenset[str],
    ) -> float:
        if not objetivos:
            return 0.0
        return min(
            (distancias_a(objetivo).get(no, 0.0) for objetivo in objetivos),
            default=0.0,
        )

    return h_relaxada

class _HeuristicaZonas:
    """Guarda a rede de zonas e atualiza-a quando mudam as passagens."""

    # Inicializa os dados da heurística por zonas.
    def __init__(self, grafo: Grafo, largura: float) -> None:
        self.grafo = grafo
        self.largura = largura
        self.versao = -1
        self.zonas: dict[str, int] = {}
        self.portais: dict[int, list[str]] = {}
        self.adjacencias: dict[str, list[tuple[str, float]]] = {}
        self.cache: dict[str, dict[str, float]] = {}
        self.escala = 1.0

    # Liga dois portais nos dois sentidos.
    def _ligar(self, a: str, b: str, custo: float) -> None:
        self.adjacencias[a].append((b, custo))
        self.adjacencias[b].append((a, custo))

    # Atualiza a rede de zonas após mudanças no grafo.
    def _reconstruir(self) -> None:
        grafo = self.grafo
        self.zonas = {}
        for no in grafo.nos():
            self.zonas[no.id] = math.floor(no.posicao[0] / self.largura)

        arestas = list(grafo.arestas())
        # A distância geométrica tem de ser um limite inferior do custo.
        self.escala = 1.0
        for a, b, custo in arestas:
            distancia = grafo.distancia_euclidiana(a, b)
            if distancia > 0:
                self.escala = min(self.escala, custo / distancia)

        portais = {}
        cruzamentos = []
        for a, b, custo in arestas:
            if self.zonas[a] == self.zonas[b]:
                continue
            if not grafo.transitavel(a) or not grafo.transitavel(b):
                continue
            portais.setdefault(self.zonas[a], set()).add(a)
            portais.setdefault(self.zonas[b], set()).add(b)
            cruzamentos.append((a, b, custo))

        self.portais = {zona: sorted(nos) for zona, nos in portais.items()}
        self.adjacencias = {}
        for nos in self.portais.values():
            for no in nos:
                self.adjacencias[no] = []

        # Entre zonas mantemos as ligações abertas e os custos reais.
        for a, b, custo in cruzamentos:
            self._ligar(a, b, custo)

        # Dentro de uma zona usamos a distância em linha reta.
        for nos in self.portais.values():
            for i, a in enumerate(nos):
                for b in nos[i + 1:]:
                    custo = self.escala * grafo.distancia_euclidiana(a, b)
                    self._ligar(a, b, custo)

        self.cache.clear()
        self.versao = grafo.versao

    # Calcula as distâncias dos portais ao objetivo.
    def _distancias_ate_portais(self, objetivo: str) -> dict[str, float]:
        if objetivo in self.cache:
            return self.cache[objetivo]

        # O objetivo liga-se aos portais da sua zona por linha reta.
        iniciais = {}
        for portal in self.portais.get(self.zonas[objetivo], []):
            iniciais[portal] = self.escala * self.grafo.distancia_euclidiana(objetivo, portal)
        distancias = _distancias_minimas(self.adjacencias, iniciais)
        self.cache[objetivo] = distancias
        return distancias

    # Estima o custo restante através das zonas.
    def estimar(self, grafo: Grafo, no: str, objetivos: frozenset[str]) -> float:
        if grafo is not self.grafo:
            raise ValueError("A heurística por zonas pertence ao grafo de origem.")
        if not objetivos:
            return 0.0
        if self.versao != grafo.versao:
            self._reconstruir()

        limites = []
        for objetivo in objetivos:
            direta = self.escala * grafo.distancia_euclidiana(no, objetivo)
            if self.zonas[no] == self.zonas[objetivo]:
                limites.append(direta)
                continue

            distancias = self._distancias_ate_portais(objetivo)
            via_portais = float("inf")
            for portal in self.portais.get(self.zonas[no], []):
                ate_portal = self.escala * grafo.distancia_euclidiana(no, portal)
                restante = distancias.get(portal, float("inf"))
                via_portais = min(via_portais, ate_portal + restante)

            if math.isfinite(via_portais):
                limites.append(max(direta, via_portais))
            else:
                limites.append(direta)
        return min(limites)

# Cria a heurística por zonas para o grafo.
def criar_h_zonas(g: Grafo, largura: float = 4.0) -> Heuristica:
    if largura <= 0:
        raise ValueError("A largura da zona tem de ser positiva.")
    zonas = _HeuristicaZonas(g, largura)
    return zonas.estimar
