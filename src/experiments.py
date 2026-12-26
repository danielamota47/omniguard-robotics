"""Execução repetida e comparável das configurações de simulação.

Exemplo, a partir da pasta raiz do projeto:
    python -m src.experiments --runs 30 --output results/baseline.csv

As variantes recebem as mesmas sementes para permitir comparações emparelhadas.
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

from .agents import PerfilIntruso
from .graph import TipoNo, criar_grafo, criar_grafo_complexo
from .search import (
    a_estrela,
    bfs,
    criar_h_alt,
    criar_h_relaxada,
    criar_h_zonas,
    dfs,
    greedy,
    h_euclidiana,
    ucs,
)
from .simulation import Simulacao


COLUNAS = [
    "cenario",
    "estrategia_coordenacao",
    "reserva_autonomia",
    "semente",
    "passos",
    "intrusos",
    "capturas",
    "taxa_captura",
    "fugas",
    "taxa_fuga",
    "bens_recolhidos",
    "custo_operacional_modelo",
    "distancia_percorrida",
    "recargas",
    "energia_recarregada",
    "drones_sem_energia",
    "capturas_recolhedores",
    "capturas_estrategicos",
    "intrusos_recolhedores",
    "intrusos_estrategicos",
    "fugas_recolhedores",
    "fugas_estrategicos",
    "bens_recolhidos_por_intrusos",
]

COLUNAS_PROCURA = [
    "cenario",
    "estado_mapa",
    "origem",
    "objetivo",
    "algoritmo",
    "heuristica",
    "admissivel_no_estado_testado",
    "encontrado",
    "custo_caminho",
    "nos_expandidos",
    "tempo_execucao_segundos",
    "tempo_preparacao_segundos",
]


def executar_experiencias(
    cenarios: list[str],
    numero_execucoes: int,
    primeira_semente: int,
    estrategias: list[str] | None = None,
    reservas: list[float] | None = None,
) -> list[dict[str, int | float | str]]:
    """Executa cada combinação de estratégia, reserva, cenário e semente."""
    if numero_execucoes < 1:
        raise ValueError("O número de execuções tem de ser pelo menos 1.")
    if not cenarios:
        raise ValueError("Indica pelo menos um cenário.")
    estrategias = estrategias or ["preditiva", "reativa"]
    reservas = reservas or [10.0]

    linhas: list[dict[str, int | float | str]] = []
    for cenario in cenarios:
        for estrategia in estrategias:
            for reserva in reservas:
                for semente in range(
                    primeira_semente, primeira_semente + numero_execucoes
                ):
                    simulacao = Simulacao(
                        seed=semente,
                        cenario=cenario,
                        estrategia_coordenacao=estrategia,
                        reserva_autonomia=reserva,
                    )
                    resultado = simulacao.executar()
                    total = resultado.intrusos
                    por_perfil = {
                        perfil: [
                            intruso
                            for intruso in simulacao.intrusos
                            if intruso.perfil == perfil
                        ]
                        for perfil in PerfilIntruso
                    }
                    recolhedores = por_perfil[PerfilIntruso.RECOLHEDOR]
                    estrategicos = por_perfil[PerfilIntruso.ESTRATEGICO]
                    linhas.append(
                        {
                            "cenario": cenario,
                            "estrategia_coordenacao": estrategia,
                            "reserva_autonomia": reserva,
                            "semente": semente,
                            "passos": resultado.passos,
                            "intrusos": total,
                            "capturas": resultado.capturas,
                            "taxa_captura": resultado.capturas / total if total else 0.0,
                            "fugas": resultado.fugas,
                            "taxa_fuga": resultado.fugas / total if total else 0.0,
                            "bens_recolhidos": resultado.bens_recolhidos,
                            "custo_operacional_modelo": resultado.custo_operacional,
                            "distancia_percorrida": resultado.distancia_percorrida,
                            "recargas": resultado.recargas,
                            "energia_recarregada": resultado.energia_recarregada,
                            "drones_sem_energia": resultado.drones_sem_energia,
                            "capturas_recolhedores": resultado.capturas_por_perfil.get(
                                "recolhedor", 0
                            ),
                            "capturas_estrategicos": resultado.capturas_por_perfil.get(
                                "estrategico", 0
                            ),
                            "intrusos_recolhedores": len(recolhedores),
                            "intrusos_estrategicos": len(estrategicos),
                            "fugas_recolhedores": sum(
                                intruso.escapou for intruso in recolhedores
                            ),
                            "fugas_estrategicos": sum(
                                intruso.escapou for intruso in estrategicos
                            ),
                            "bens_recolhidos_por_intrusos": sum(
                                intruso.bens_recolhidos
                                for intruso in simulacao.intrusos
                            ),
                        }
                    )
    return linhas


def executar_comparacoes_procura(
    cenarios: list[str],
) -> list[dict[str, int | float | str | bool]]:
    """Compara os algoritmos em mapas abertos e com um bloqueio de cada vez."""
    linhas: list[dict[str, int | float | str | bool]] = []
    for cenario in cenarios:
        criar = criar_grafo_complexo if cenario == "complexo" else criar_grafo
        grafo_base = criar()
        bloqueaveis = [
            no.id
            for no in grafo_base.nos()
            if no.tipo in {TipoNo.PORTA, TipoNo.BARREIRA}
        ]
        estados = [("aberto", None)] + [
            (f"fechado_{no_id}", no_id) for no_id in bloqueaveis
        ]
        for nome_estado, no_fechado in estados:
            grafo = criar()
            if no_fechado is not None:
                grafo.definir_aberto(no_fechado, False)
            ids_nos = [no.id for no in grafo.nos()]
            marcos = [ids_nos[0]]
            while len(marcos) < min(3, len(ids_nos)):
                restantes = [no_id for no_id in ids_nos if no_id not in marcos]
                proximo_marco = max(
                    restantes,
                    key=lambda no_id: min(
                        grafo.distancia_euclidiana(no_id, escolhido)
                        for escolhido in marcos
                    ),
                )
                marcos.append(proximo_marco)
            origens = [no.id for no in grafo.nos() if grafo.transitavel(no.id)]
            saidas = [no.id for no in grafo.nos_do_tipo(TipoNo.SAIDA)]
            heuristicas = {"euclidiana": h_euclidiana}
            preparacao = {"euclidiana": 0.0, "nenhuma": 0.0}
            for nome, fabrica in (
                ("relaxada", lambda: criar_h_relaxada(grafo)),
                ("marcos", lambda: criar_h_alt(grafo, tuple(marcos))),
                ("zonas", lambda: criar_h_zonas(grafo)),
            ):
                inicio = time.perf_counter()
                heuristica = fabrica()
                # Inclui na preparação as tabelas calculadas de forma diferida.
                for saida in saidas:
                    heuristica(grafo, origens[0], frozenset({saida}))
                preparacao[nome] = time.perf_counter() - inicio
                heuristicas[nome] = heuristica
            for origem in origens:
                for objetivo in saidas:
                    alvo = frozenset({objetivo})
                    admissibilidade: dict[str, bool] = {}
                    for nome, heuristica in heuristicas.items():
                        admissibilidade[nome] = all(
                            (
                                (not referencia.encontrado)
                                or heuristica(grafo, no_id, alvo)
                                <= referencia.custo + 1e-9
                            )
                            for no_id in origens
                            for referencia in [
                                ucs(grafo, no_id, alvo)
                            ]
                        )
                    algoritmos = [
                        ("DFS", "nenhuma", lambda: dfs(grafo, origem, alvo)),
                        ("BFS", "nenhuma", lambda: bfs(grafo, origem, alvo)),
                        ("UCS", "nenhuma", lambda: ucs(grafo, origem, alvo)),
                        (
                            "Greedy", "euclidiana",
                            lambda: greedy(grafo, origem, alvo, h=h_euclidiana),
                        ),
                        (
                            "A*", "euclidiana",
                            lambda: a_estrela(grafo, origem, alvo, h=h_euclidiana),
                        ),
                        (
                            "A*", "relaxada",
                            lambda: a_estrela(grafo, origem, alvo, h=heuristicas["relaxada"]),
                        ),
                        (
                            "A*", "marcos",
                            lambda: a_estrela(grafo, origem, alvo, h=heuristicas["marcos"]),
                        ),
                        (
                            "A*", "zonas",
                            lambda: a_estrela(grafo, origem, alvo, h=heuristicas["zonas"]),
                        ),
                    ]
                    for nome_algoritmo, nome_heuristica, procurar in algoritmos:
                        resultado = procurar()
                        linhas.append(
                            {
                                "cenario": cenario,
                                "estado_mapa": nome_estado,
                                "origem": origem,
                                "objetivo": objetivo,
                                "algoritmo": nome_algoritmo,
                                "heuristica": nome_heuristica,
                                "admissivel_no_estado_testado": admissibilidade.get(
                                    nome_heuristica, ""
                                ),
                                "encontrado": resultado.encontrado,
                                "custo_caminho": resultado.custo,
                                "nos_expandidos": resultado.expandidos,
                                "tempo_execucao_segundos": resultado.tempo_cpu,
                                "tempo_preparacao_segundos": preparacao[nome_heuristica],
                            }
                        )
    return linhas


def guardar_csv(
    linhas: list[dict[str, int | float | str | bool]],
    destino: Path,
    colunas: list[str] = COLUNAS,
) -> None:
    """Guarda os resultados em CSV compatível com folhas de cálculo."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8-sig", newline="") as ficheiro:
        escritor = csv.DictWriter(ficheiro, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recolhe métricas de simulação ou compara algoritmos de procura."
    )
    parser.add_argument(
        "--mode",
        choices=("simulation", "search"),
        default="simulation",
        help="Tipo de recolha a executar (por omissão: simulation).",
    )
    parser.add_argument(
        "--cenario",
        choices=("classico", "complexo"),
        action="append",
        dest="cenarios",
        help="Cenário a executar; pode ser repetido. Por omissão, executa ambos.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=30,
        help="Número de sementes por cenário (por omissão: 30).",
    )
    parser.add_argument(
        "--seed-start",
        type=int,
        default=0,
        help="Primeira semente a usar (por omissão: 0).",
    )
    parser.add_argument(
        "--coordenacao",
        choices=("preditiva", "reativa"),
        action="append",
        dest="estrategias",
        help="Estratégia de coordenação; pode ser repetida (por omissão: ambas).",
    )
    parser.add_argument(
        "--reserva",
        type=float,
        action="append",
        dest="reservas",
        help="Reserva de autonomia; pode ser repetida (por omissão: 10).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Caminho do CSV de saída.",
    )
    args = parser.parse_args()

    cenarios = args.cenarios or ["classico", "complexo"]
    if args.mode == "simulation":
        destino = args.output or Path("results") / "simulation.csv"
        linhas = executar_experiencias(
            cenarios,
            args.runs,
            args.seed_start,
            estrategias=args.estrategias,
            reservas=args.reservas,
        )
        colunas = COLUNAS
    else:
        destino = args.output or Path("results") / "search.csv"
        linhas = executar_comparacoes_procura(cenarios)
        colunas = COLUNAS_PROCURA
    guardar_csv(linhas, destino, colunas)
    print(
        f"Guardadas {len(linhas)} linhas em {destino}. "
        f"Modo: {args.mode}; cenários: {', '.join(cenarios)}."
    )


if __name__ == "__main__":
    main()
