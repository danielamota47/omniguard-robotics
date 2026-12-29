# graph.py - Representação do edifício como grafo.

from __future__ import annotations
import math
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum

# Tipos de nós.
class TipoNo(Enum):
    CORREDOR = "corredor"
    PORTA = "porta"
    BARREIRA = "barreira"
    PONTO_INTERESSE = "ponto_interesse"
    RECARGA = "recarga"
    SAIDA = "saida"

TIPOS_BLOQUEAVEIS = {TipoNo.PORTA, TipoNo.BARREIRA}

# Localização, estado e recursos associados a um nó.
@dataclass
class No:
    id: str
    tipo: TipoNo

    posicao: tuple[float, float] = (0.0, 0.0)

    aberto: bool = True

    disponivel: bool = True

    valor: int = 0


class Grafo:

    def __init__(self) -> None:
        self._nos: dict[str, No] = {}
        self._adj: dict[str, dict[str, float]] = {}

        self.versao: int = 0

    def adicionar_no(self, no: No) -> None:
        if no.id in self._nos:
            raise ValueError(f"Nó duplicado: {no.id}")
        self._nos[no.id] = no
        self._adj[no.id] = {}

    def adicionar_aresta(self, a: str, b: str, custo: float) -> None:
        if a not in self._nos or b not in self._nos:
            raise KeyError(f"Aresta com nó inexistente: {a} - {b}")
        if custo <= 0:
            raise ValueError("O custo de uma aresta tem de ser > 0")
        self._adj[a][b] = custo
        self._adj[b][a] = custo

    def no(self, id_: str) -> No:
        return self._nos[id_]

    def nos(self) -> list[No]:
        return list(self._nos.values())

    def nos_do_tipo(self, tipo: TipoNo) -> list[No]:
        return [n for n in self._nos.values() if n.tipo == tipo]

    def transitavel(self, id_: str) -> bool:
        n = self._nos[id_]
        return n.tipo not in TIPOS_BLOQUEAVEIS or n.aberto

    # Devolve vizinhos transitáveis e os respetivos custos.
    def vizinhos(self, id_: str) -> Iterator[tuple[str, float]]:

        for viz, custo in self._adj[id_].items():
            if self.transitavel(viz):
                yield viz, custo

    # Devolve o custo da aresta se ela existir e estiver transitável.
    def custo_aresta(self, a: str, b: str) -> float | None:
        if not self.transitavel(a) or not self.transitavel(b):
            return None
        return self._adj[a].get(b)

    # Percorre cada aresta do grafo não orientado uma única vez.
    def arestas(self) -> Iterator[tuple[str, str, float]]:
        for origem, vizinhos in self._adj.items():
            for destino, custo in vizinhos.items():
                if origem < destino:
                    yield origem, destino, custo

    # Verifica com BFS se existe uma rota aberta para algum destino.
    def existe_rota(self, origem: str, destinos: set[str]) -> bool:
        if not self.transitavel(origem):
            return False

        visitados = {origem}
        fila = deque([origem])
        while fila:
            atual = fila.popleft()
            if atual in destinos:
                return True
            for vizinho, _ in self.vizinhos(atual):
                if vizinho not in visitados:
                    visitados.add(vizinho)
                    fila.append(vizinho)
        return False

    def distancia_euclidiana(self, a: str, b: str) -> float:
        (x1, y1), (x2, y2) = self._nos[a].posicao, self._nos[b].posicao
        return math.hypot(x1 - x2, y1 - y2)

    def definir_aberto(self, id_: str, aberto: bool) -> None:
        n = self._nos[id_]
        if n.tipo not in TIPOS_BLOQUEAVEIS:
            raise ValueError(f"{id_} ({n.tipo.value}) não pode ser fechado")
        if n.aberto != aberto:
            n.aberto = aberto
            self.versao += 1

    def definir_recarga_disponivel(self, id_: str, disponivel: bool) -> None:
        n = self._nos[id_]
        if n.tipo != TipoNo.RECARGA:
            raise ValueError(f"{id_} não é uma estação de recarga")
        n.disponivel = disponivel


# Converte o custo de uma aresta em passos de tempo.
def tempo_travessia(custo: float, velocidade: float) -> int:

    if velocidade <= 0:
        raise ValueError("A velocidade tem de ser > 0")
    return max(1, math.ceil(custo / velocidade))


if __name__ == "__main__":
    from .mapas import criar_grafo

    g = criar_grafo()
    print("Vizinhos de C2 (tudo aberto):", [v for v, _ in g.vizinhos("C2")])
    g.definir_aberto("P1", False)
    print("Vizinhos de C2 (P1 fechada): ", [v for v, _ in g.vizinhos("C2")])
    print("Versão da topologia:", g.versao)
    print("Tempos por custo 4 a velocidade 2:", tempo_travessia(4, 2))
