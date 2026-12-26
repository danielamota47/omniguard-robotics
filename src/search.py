"""
search.py - Algoritmos de procura sobre o grafo.
"""

from __future__ import annotations
import heapq
import math
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

from .graph import Grafo

@dataclass
class Resultado:
    caminho: list[str]  #vazio se não há caminho
    custo: float  #soma dos custos das arestas 
    expandidos: int  # nós expandidos
    tempo_cpu: float = 0.0  #segundos

    @property
    def encontrado(self) -> bool:
        return bool(self.caminho)


#heurística: (grafo, nó atual, conjunto de objetivos) -> estimativa do custo restante
Heuristica = Callable[[Grafo, str, frozenset[str]], float]

#Heurísticas
def h_zero(g: Grafo, n: str, objetivos: frozenset[str]) -> float:
    return 0.0 #com h=0, A* reduz-se a UCS

def h_euclidiana(g: Grafo, n: str, objetivos: frozenset[str]) -> float:
    #admissível e consistente porque custo da aresta = distância euclidiana
    return min(g.distancia_euclidiana(n, o) for o in objetivos)


def criar_h_alt(g: Grafo, marcos: tuple[str, ...]) -> Heuristica:
    """Cria uma heurística ALT usando distâncias no grafo relaxado.

    As distâncias são pré-calculadas com todas as arestas presentes,
    independentemente de portas/barreiras estarem fechadas. Como esse grafo
    relaxado só pode ter caminhos tão baratos ou mais baratos que o mapa
    atual, os limites obtidos pela desigualdade triangular continuam
    admissíveis quando o mapa fecha nós.
    """
    if not marcos:
        raise ValueError("A heurística ALT precisa de pelo menos um marco.")
    for marco in marcos:
        g.no(marco)

    adjacencias: dict[str, list[tuple[str, float]]] = {
        no.id: [] for no in g.nos()
    }
    for origem, destino, custo in g.arestas():
        adjacencias[origem].append((destino, custo))
        adjacencias[destino].append((origem, custo))

    distancias_por_marco: dict[str, dict[str, float]] = {}
    for marco in marcos:
        distancias = {marco: 0.0}
        fronteira: list[tuple[float, str]] = [(0.0, marco)]
        while fronteira:
            custo_atual, atual = heapq.heappop(fronteira)
            if custo_atual != distancias.get(atual):
                continue
            for vizinho, custo_aresta in adjacencias[atual]:
                novo_custo = custo_atual + custo_aresta
                if novo_custo < distancias.get(vizinho, float("inf")):
                    distancias[vizinho] = novo_custo
                    heapq.heappush(fronteira, (novo_custo, vizinho))
        distancias_por_marco[marco] = distancias

    def h_alt(
        grafo: Grafo,
        no: str,
        objetivos: frozenset[str],
    ) -> float:
        if not objetivos:
            return 0.0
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


def criar_h_relaxada(g: Grafo) -> Heuristica:
    """Cria a heurística de distância exata no grafo com todos os nós abertos.

    A distância no grafo relaxado é um limite inferior para a distância no
    mapa atual, pois fechar portas/barreiras só remove caminhos. As distâncias
    a cada objetivo são calculadas por Dijkstra e guardadas em cache.
    """
    adjacencias: dict[str, list[tuple[str, float]]] = {
        no.id: [] for no in g.nos()
    }
    for origem, destino, custo in g.arestas():
        adjacencias[origem].append((destino, custo))
        adjacencias[destino].append((origem, custo))

    cache: dict[str, dict[str, float]] = {}

    def distancias_a(objetivo: str) -> dict[str, float]:
        if objetivo in cache:
            return cache[objetivo]
        g.no(objetivo)  # valida o identificador antes de iniciar a procura
        distancias = {objetivo: 0.0}
        fronteira: list[tuple[float, str]] = [(0.0, objetivo)]
        while fronteira:
            custo_atual, atual = heapq.heappop(fronteira)
            if custo_atual != distancias.get(atual):
                continue
            for vizinho, custo_aresta in adjacencias[atual]:
                novo_custo = custo_atual + custo_aresta
                if novo_custo < distancias.get(vizinho, float("inf")):
                    distancias[vizinho] = novo_custo
                    heapq.heappush(fronteira, (novo_custo, vizinho))
        cache[objetivo] = distancias
        return distancias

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


def criar_h_zonas(g: Grafo, largura: float = 4.0) -> Heuristica:
    """Limite inferior por zonas verticais e passagens entre zonas.

    Dentro de cada zona, a distância é relaxada para a distância em linha
    reta. Entre zonas só existem ligações efetivamente transitáveis. A
    abstração é reconstruída quando muda a versão do grafo. Pressupõe que
    nós, posições e custos das arestas permanecem fixos após a criação.
    """
    if largura <= 0:
        raise ValueError("A largura da zona tem de ser positiva.")

    versao = -1
    zonas: dict[str, int] = {}
    portais: dict[int, list[str]] = {}
    adj: dict[str, list[tuple[str, float]]] = {}
    cache: dict[str, dict[str, float]] = {}
    escala = 1.0

    def reconstruir() -> None:
        nonlocal versao, zonas, portais, adj, cache, escala
        zonas = {no.id: math.floor(no.posicao[0] / largura) for no in g.nos()}
        arestas = list(g.arestas())
        # Para mapas com custos inferiores à distância geométrica, reduzir
        # a escala mantém a distância interna como limite inferior.
        escala = min(
            [1.0] + [
                custo / distancia
                for a, b, custo in arestas
                if (distancia := g.distancia_euclidiana(a, b)) > 0
            ]
        )
        conjuntos: dict[int, set[str]] = {}
        cruzamentos = []
        for a, b, custo in arestas:
            if zonas[a] == zonas[b] or not (g.transitavel(a) and g.transitavel(b)):
                continue
            conjuntos.setdefault(zonas[a], set()).add(a)
            conjuntos.setdefault(zonas[b], set()).add(b)
            cruzamentos.append((a, b, custo))
        portais = {zona: sorted(nos) for zona, nos in conjuntos.items()}
        adj = {no: [] for nos in portais.values() for no in nos}

        def ligar(a: str, b: str, custo: float) -> None:
            adj[a].append((b, custo))
            adj[b].append((a, custo))

        for a, b, custo in cruzamentos:
            ligar(a, b, custo)
        for nos in portais.values():
            for i, a in enumerate(nos):
                for b in nos[i + 1:]:
                    ligar(a, b, escala * g.distancia_euclidiana(a, b))
        cache = {}
        versao = g.versao

    def distancias_portais(objetivo: str) -> dict[str, float]:
        if objetivo in cache:
            return cache[objetivo]
        # O objetivo liga-se virtualmente aos portais da sua zona.
        dist = {
            p: escala * g.distancia_euclidiana(objetivo, p)
            for p in portais.get(zonas[objetivo], [])
        }
        fila = [(custo, p) for p, custo in dist.items()]
        heapq.heapify(fila)
        while fila:
            custo, atual = heapq.heappop(fila)
            if custo != dist.get(atual):
                continue
            for vizinho, peso in adj[atual]:
                novo = custo + peso
                if novo < dist.get(vizinho, float("inf")):
                    dist[vizinho] = novo
                    heapq.heappush(fila, (novo, vizinho))
        cache[objetivo] = dist
        return dist

    def h_zonas(grafo: Grafo, no: str, objetivos: frozenset[str]) -> float:
        if grafo is not g:
            raise ValueError("A heurística por zonas pertence ao grafo de origem.")
        if not objetivos:
            return 0.0
        if versao != g.versao:
            reconstruir()
        limites = []
        for objetivo in objetivos:
            direta = escala * g.distancia_euclidiana(no, objetivo)
            if zonas[no] == zonas[objetivo]:
                limites.append(direta)
                continue
            dist = distancias_portais(objetivo)
            via_portais = min(
                (escala * g.distancia_euclidiana(no, p) + dist.get(p, float("inf"))
                 for p in portais.get(zonas[no], [])),
                default=float("inf"),
            )
            # Sem ligação na abstração, usar a geometria como valor finito.
            limites.append(max(direta, via_portais) if math.isfinite(via_portais) else direta)
        return min(limites)

    return h_zonas

#Auxiliares
def _reconstruir(pais: dict[str, str | None], no: str) -> list[str]:
    caminho = [no]
    while pais[no] is not None:
        no = pais[no]
        caminho.append(no)
    return caminho[::-1]

def _custo(g: Grafo, caminho: list[str]) -> float:
    return sum(dict(g.vizinhos(a))[b] for a, b in zip(caminho, caminho[1:]))

def _resultado(g: Grafo, pais, no: str, expandidos: int, t0: float) -> Resultado:
    c = _reconstruir(pais, no)
    return Resultado(c, _custo(g, c), expandidos, time.perf_counter() - t0)

def _falhou(expandidos: int, t0: float) -> Resultado:
    return Resultado([], float("inf"), expandidos, time.perf_counter() - t0)

def dfs(g: Grafo, origem: str, objetivos: frozenset[str]) -> Resultado:
    t0 = time.perf_counter()
    if not objetivos or not g.transitavel(origem):
        return _falhou(0, t0)
    if origem in objetivos:
        return Resultado([origem], 0.0, 1, time.perf_counter() - t0)

    pais: dict[str, str | None] = {origem: None}
    fronteira: list[str] = [origem]
    visitados: set[str] = set()
    expandidos = 0

    while fronteira:
        no = fronteira.pop()
        if no in visitados:
            continue
        visitados.add(no)
        expandidos += 1

        if no in objetivos:
            return _resultado(g, pais, no, expandidos, t0)

        for vizinho, _ in reversed(list(g.vizinhos(no))):
            if vizinho not in visitados and vizinho not in pais:
                pais[vizinho] = no
                fronteira.append(vizinho)

    return _falhou(expandidos, t0)


def bfs(g: Grafo, origem: str, objetivos: frozenset[str]) -> Resultado:
    t0 = time.perf_counter()
    if not objetivos or not g.transitavel(origem):
        return _falhou(0, t0)
    if origem in objetivos:
        return Resultado([origem], 0.0, 1, time.perf_counter() - t0)

    pais: dict[str, str | None] = {origem: None}
    fronteira = deque([origem])
    visitados = {origem}
    expandidos = 0

    while fronteira:
        no = fronteira.popleft()
        expandidos += 1

        if no in objetivos:
            return _resultado(g, pais, no, expandidos, t0)

        for vizinho, _ in g.vizinhos(no):
            if vizinho not in visitados:
                visitados.add(vizinho)
                pais[vizinho] = no
                fronteira.append(vizinho)

    return _falhou(expandidos, t0)


def ucs(g: Grafo, origem: str, objetivos: frozenset[str]) -> Resultado:
    t0 = time.perf_counter()
    if not objetivos or not g.transitavel(origem):
        return _falhou(0, t0)
    if origem in objetivos:
        return Resultado([origem], 0.0, 1, time.perf_counter() - t0)

    pais: dict[str, str | None] = {origem: None}
    custo_melhor = {origem: 0.0}
    contador = 0
    fronteira: list[tuple[float, int, str]] = [(0.0, contador, origem)]
    expandidos = 0

    while fronteira:
        custo, _, no = heapq.heappop(fronteira)
        if custo != custo_melhor.get(no):
            continue

        expandidos += 1
        if no in objetivos:
            return _resultado(g, pais, no, expandidos, t0)

        for vizinho, custo_aresta in g.vizinhos(no):
            novo_custo = custo + custo_aresta
            if novo_custo < custo_melhor.get(vizinho, float("inf")):
                custo_melhor[vizinho] = novo_custo
                pais[vizinho] = no
                contador += 1
                heapq.heappush(fronteira, (novo_custo, contador, vizinho))

    return _falhou(expandidos, t0)


def greedy(g: Grafo, origem: str, objetivos: frozenset[str], h: Heuristica = h_euclidiana) -> Resultado:
    t0 = time.perf_counter()
    if not objetivos or not g.transitavel(origem):
        return _falhou(0, t0)
    if origem in objetivos:
        return Resultado([origem], 0.0, 1, time.perf_counter() - t0)

    pais: dict[str, str | None] = {origem: None}
    visitados = {origem}
    contador = 0
    fronteira: list[tuple[float, int, str]] = [(h(g, origem, objetivos), contador, origem)]
    expandidos = 0

    while fronteira:
        _, _, no = heapq.heappop(fronteira)
        expandidos += 1

        if no in objetivos:
            return _resultado(g, pais, no, expandidos, t0)

        for vizinho, _ in g.vizinhos(no):
            if vizinho not in visitados:
                visitados.add(vizinho)
                pais[vizinho] = no
                contador += 1
                heapq.heappush(fronteira, (h(g, vizinho, objetivos), contador, vizinho))

    return _falhou(expandidos, t0)


def a_estrela(g: Grafo, origem: str, objetivos: frozenset[str], h: Heuristica = h_euclidiana) -> Resultado:
    t0 = time.perf_counter()
    if not objetivos or not g.transitavel(origem):
        return _falhou(0, t0)
    if origem in objetivos:
        return Resultado([origem], 0.0, 1, time.perf_counter() - t0)

    pais: dict[str, str | None] = {origem: None}
    custo_melhor = {origem: 0.0}
    contador = 0
    fronteira: list[tuple[float, float, int, str]] = [
        (h(g, origem, objetivos), 0.0, contador, origem)
    ]
    expandidos = 0

    while fronteira:
        _, custo, _, no = heapq.heappop(fronteira)
        if custo != custo_melhor.get(no):
            continue

        expandidos += 1
        if no in objetivos:
            return _resultado(g, pais, no, expandidos, t0)

        for vizinho, custo_aresta in g.vizinhos(no):
            novo_custo = custo + custo_aresta
            if novo_custo < custo_melhor.get(vizinho, float("inf")):
                custo_melhor[vizinho] = novo_custo
                pais[vizinho] = no
                contador += 1
                heapq.heappush(
                    fronteira,
                    (novo_custo + h(g, vizinho, objetivos), novo_custo, contador, vizinho),
                )

    return _falhou(expandidos, t0)

if __name__ == "__main__":
    from .graph import criar_grafo

    g = criar_grafo()
    obj = frozenset({"S1"})
    algoritmos = [
        ("DFS", lambda: dfs(g, "C1", obj)),
        ("BFS", lambda: bfs(g, "C1", obj)),
        ("UCS", lambda: ucs(g, "C1", obj)),
        ("Greedy", lambda: greedy(g, "C1", obj)),
        ("A*", lambda: a_estrela(g, "C1", obj)),
    ]
    print(f"{'alg':8}{'custo':>8}{'exp':>5}  caminho")
    for nome, f in algoritmos:
        r = f()
        print(f"{nome:8}{r.custo:8.2f}{r.expandidos:5}  {' -> '.join(r.caminho)}")

    g.definir_aberto("B1", False)
    g.definir_aberto("P1", False)
    print("Tudo fechado, A*:", a_estrela(g, "C1", obj).encontrado)
