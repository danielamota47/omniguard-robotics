"""
graph.py - Representação do edifício como grafo.
"""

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

@dataclass
class No:
    """Localização, estado e recursos associados a um nó."""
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

    def vizinhos(self, id_: str) -> Iterator[tuple[str, float]]:
        """Devolve vizinhos transitáveis e os respetivos custos."""

        for viz, custo in self._adj[id_].items():
            if self.transitavel(viz):
                yield viz, custo

    def custo_aresta(self, a: str, b: str) -> float | None:
        """Devolve o custo da aresta se ela existir e estiver transitável."""
        if not self.transitavel(a) or not self.transitavel(b):
            return None
        return self._adj[a].get(b)

    def arestas(self) -> Iterator[tuple[str, str, float]]:
        """Percorre cada aresta do grafo não orientado uma única vez."""
        for origem, vizinhos in self._adj.items():
            for destino, custo in vizinhos.items():
                if origem < destino:
                    yield origem, destino, custo

    def existe_rota(self, origem: str, destinos: set[str]) -> bool:
        """Verifica com BFS se existe uma rota aberta para algum destino."""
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


def tempo_travessia(custo: float, velocidade: float) -> int:
    """Converte o custo de uma aresta em passos de tempo."""

    if velocidade <= 0:
        raise ValueError("A velocidade tem de ser > 0")
    return max(1, math.ceil(custo / velocidade))


def criar_grafo_complexo() -> Grafo:

    g = Grafo()
    definicao = [
        ("C1", TipoNo.CORREDOR, (0, 0), 0),
        ("C2", TipoNo.CORREDOR, (4, 0), 0),
        ("P1", TipoNo.PORTA, (8, 0), 0),
        ("C3", TipoNo.CORREDOR, (12, 0), 0),
        ("C4", TipoNo.CORREDOR, (16, 0), 0),
        ("C5", TipoNo.CORREDOR, (20, 0), 0),
        ("R1", TipoNo.RECARGA, (0, 4), 0),
        ("B1", TipoNo.BARREIRA, (4, 4), 0),
        ("PI1", TipoNo.PONTO_INTERESSE, (12, 4), 8),
        ("PI2", TipoNo.PONTO_INTERESSE, (20, 4), 12),
        ("C6", TipoNo.CORREDOR, (4, 8), 0),
        ("B2", TipoNo.BARREIRA, (8, 8), 0),
        ("C7", TipoNo.CORREDOR, (12, 8), 0),
        ("C8", TipoNo.CORREDOR, (16, 8), 0),
        ("S1", TipoNo.SAIDA, (20, 8), 0),
        ("C9", TipoNo.CORREDOR, (0, 12), 0),
        ("R2", TipoNo.RECARGA, (4, 12), 0),
        ("C10", TipoNo.CORREDOR, (8, 12), 0),
        ("PI3", TipoNo.PONTO_INTERESSE, (12, 12), 6),
        ("C11", TipoNo.CORREDOR, (16, 12), 0),
        ("S2", TipoNo.SAIDA, (20, 12), 0),
    ]
    for id_, tipo, posicao, valor in definicao:
        g.adicionar_no(No(id_, tipo, posicao, valor=valor))

    ligacoes = [
        ("C1", "C2"), ("C2", "P1"), ("P1", "C3"),
        ("C3", "C4"), ("C4", "C5"),
        ("C1", "R1"), ("R1", "B1"), ("C2", "B1"),
        ("B1", "C6"), ("C6", "B2"), ("B2", "C7"),
        ("C7", "C8"), ("C8", "S1"),
        ("C3", "PI1"), ("PI1", "C7"),
        ("C4", "C8"), ("C5", "PI2"), ("PI2", "S1"),
        ("C6", "C9"), ("C9", "R2"), ("R2", "C10"),
        ("C10", "B2"), ("C10", "PI3"), ("PI3", "C11"),
        ("C11", "S2"), ("C11", "C8"), ("S1", "S2"),
    ]
    for a, b in ligacoes:
        g.adicionar_aresta(a, b, g.distancia_euclidiana(a, b))
    return g


def criar_grafo_classico() -> Grafo:
    g = Grafo()
    definicao = [
        ("C1", TipoNo.CORREDOR, (0, 0), 0),
        ("C2", TipoNo.CORREDOR, (4, 0), 0),
        ("P1", TipoNo.PORTA, (8, 0), 0),
        ("C3", TipoNo.CORREDOR, (12, 0), 0),
        ("B1", TipoNo.BARREIRA, (4, 4), 0),
        ("C4", TipoNo.CORREDOR, (4, 8), 0),
        ("PI1", TipoNo.PONTO_INTERESSE, (12, 4), 10),
        ("R1", TipoNo.RECARGA, (0, 4), 0),
        ("S1", TipoNo.SAIDA, (12, 8), 0),
    ]
    for id_, tipo, posicao, valor in definicao:
        g.adicionar_no(No(id_, tipo, posicao, valor=valor))

    ligacoes = [
        ("C1", "C2"), ("C2", "P1"), ("P1", "C3"),
        ("C2", "B1"), ("B1", "C4"), ("C3", "PI1"),
        ("PI1", "S1"), ("C4", "S1"), ("C1", "R1"), ("R1", "B1"),
    ]
    for a, b in ligacoes:
        g.adicionar_aresta(a, b, g.distancia_euclidiana(a, b))
    return g


# Mantém o nome usado pelos módulos de simulação e experiências.
def criar_grafo() -> Grafo:
    return criar_grafo_classico()


if __name__ == "__main__":
    g = criar_grafo()
    print("Vizinhos de C2 (tudo aberto):", [v for v, _ in g.vizinhos("C2")])
    g.definir_aberto("P1", False)
    print("Vizinhos de C2 (P1 fechada): ", [v for v, _ in g.vizinhos("C2")])
    print("Versão da topologia:", g.versao)
    print("Tempos por custo 4 a velocidade 2:", tempo_travessia(4, 2))
