# Definições dos mapas usados nos cenários.

from .graph import Grafo, No, TipoNo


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


