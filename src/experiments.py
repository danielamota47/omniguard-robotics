"""Executa experiências de simulação e procura e exporta resultados para CSV's."""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

from .agents import PerfilIntruso
from .graph import Grafo, TipoNo, criar_grafo, criar_grafo_complexo
from .heuristics import (Heuristica, criar_h_alt, criar_h_relaxada, criar_h_zonas, h_euclidiana)
from .search import Resultado, a_estrela, bfs, dfs, greedy, ucs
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
    "bens_recolhidos_por_intrusos",]

# Esta função da run a uma simulação e retorna um dicionário com os resultados formatados para CSV.
def _linha_simulacao(cenario, estrategia, reserva, semente, simulacao):
    resultado = simulacao.executar()
    total = resultado.intrusos
    recolhedores = [
        i for i in simulacao.intrusos if i.perfil == PerfilIntruso.RECOLHEDOR
    ]
    estrategicos = [
        i for i in simulacao.intrusos if i.perfil == PerfilIntruso.ESTRATEGICO
    ]
    return {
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
        "capturas_recolhedores": resultado.capturas_por_perfil.get("recolhedor", 0),
        "capturas_estrategicos": resultado.capturas_por_perfil.get("estrategico", 0),
        "intrusos_recolhedores": len(recolhedores),
        "intrusos_estrategicos": len(estrategicos),
        "fugas_recolhedores": sum(i.escapou for i in recolhedores),
        "fugas_estrategicos": sum(i.escapou for i in estrategicos),
        "bens_recolhidos_por_intrusos": sum(i.bens_recolhidos for i in simulacao.intrusos),
    }

# Repete as simulações para cada configuração.
def executar_experiencias(
    cenarios: list[str],
    numero_execucoes: int,
    primeira_semente: int,
    estrategias: list[str] | None = None,
    reservas: list[float] | None = None,
    ) -> list[dict[str, int | float | str]]:
    if numero_execucoes < 1:
        raise ValueError("O número de execuções tem de ser pelo menos 1.")
    if not cenarios:
        raise ValueError("Indica pelo menos um cenário.")
    estrategias = estrategias or ["preditiva", "reativa"]
    reservas = reservas or [10.0]

    linhas = []
    for cenario in cenarios:
        for estrategia in estrategias:
            for reserva in reservas:
                for semente in range(primeira_semente, primeira_semente + numero_execucoes):
                    simulacao = Simulacao(
                        seed=semente,
                        cenario=cenario,
                        estrategia_coordenacao=estrategia,
                        reserva_autonomia=reserva,
                    )
                    linha = _linha_simulacao(cenario, estrategia, reserva, semente, simulacao)
                    linhas.append(linha)
    return linhas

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
    "tempo_preparacao_segundos",]

# Escolhe os marcos usados pela heurística ALT.
def _selecionar_marcos(grafo: Grafo) -> tuple[str, ...]:
    ids = [no.id for no in grafo.nos()]
    if not ids:
        return ()
    marcos = [ids[0]]
    while len(marcos) < min(3, len(ids)):
        proximo = None
        maior_distancia = -1.0
        for no in ids:
            if no in marcos:
                continue
            distancia = min(grafo.distancia_euclidiana(no, m) for m in marcos)
            if distancia > maior_distancia:
                proximo = no
                maior_distancia = distancia
        marcos.append(proximo)
    return tuple(marcos)

# Prepara as heurísticas e mede o tempo de preparação.
def _preparar_heuristicas(
    grafo: Grafo, origem: str, saidas: list[str]
    ) -> tuple[dict[str, Heuristica], dict[str, float]]:
    marcos = _selecionar_marcos(grafo)
    heuristicas = {"euclidiana": h_euclidiana}
    tempos = {"euclidiana": 0.0, "nenhuma": 0.0}
    for nome, fabrica in (
        ("relaxada", lambda: criar_h_relaxada(grafo)),
        ("marcos", lambda: criar_h_alt(grafo, marcos)),
        ("zonas", lambda: criar_h_zonas(grafo)),
    ):
        inicio = time.perf_counter()
        heuristica = fabrica()
        for saida in saidas:
            heuristica(grafo, origem, frozenset({saida}))
        tempos[nome] = time.perf_counter() - inicio
        heuristicas[nome] = heuristica
    return heuristicas, tempos

# Compara as estimativas com os custos de UCS.
def _verificar_admissibilidade(
    grafo: Grafo, origens: list[str], alvo: frozenset[str],
    heuristicas: dict[str, Heuristica],
    ) -> dict[str, bool]:
    """Compara cada estimativa com UCS no mesmo estado e objetivo."""
    referencias = {origem: ucs(grafo, origem, alvo) for origem in origens}
    verificacoes = {}
    for nome, heuristica in heuristicas.items():
        admissivel = True
        for origem, ref in referencias.items():
            if ref.encontrado and heuristica(grafo, origem, alvo) > ref.custo + 1e-9:
                admissivel = False
                break
        verificacoes[nome] = admissivel
    return verificacoes

# Executa os algoritmos.
def _procuras(
    grafo: Grafo, origem: str, alvo: frozenset[str],
    heuristicas: dict[str, Heuristica],
    ) -> list[tuple[str, str, Resultado]]:
    resultados = [
        ("DFS", "nenhuma", dfs(grafo, origem, alvo)),
        ("BFS", "nenhuma", bfs(grafo, origem, alvo)),
        ("UCS", "nenhuma", ucs(grafo, origem, alvo)),
        ("Greedy", "euclidiana", greedy(grafo, origem, alvo, h=h_euclidiana)),
    ]
    for nome in ("euclidiana", "relaxada", "marcos", "zonas"):
        resultado = a_estrela(grafo, origem, alvo, h=heuristicas[nome])
        resultados.append(("A*", nome, resultado))
    return resultados

# Compara a procura em diferentes estados dos mapas.
def executar_comparacoes_procura(
    cenarios: list[str],
    ) -> list[dict[str, int | float | str | bool]]:
    linhas: list[dict[str, int | float | str | bool]] = []
    for cenario in cenarios:
        criar = criar_grafo_complexo if cenario == "complexo" else criar_grafo
        bloqueaveis = [
            no.id for no in criar().nos() if no.tipo in {TipoNo.PORTA, TipoNo.BARREIRA}
        ]
        estados = [("aberto", None)] + [
            (f"fechado_{no}", no) for no in bloqueaveis
        ]
        for nome_estado, no_fechado in estados:
            grafo = criar()
            if no_fechado is not None:
                grafo.definir_aberto(no_fechado, False)
            origens = [no.id for no in grafo.nos() if grafo.transitavel(no.id)]
            saidas = [no.id for no in grafo.nos_do_tipo(TipoNo.SAIDA)]
            heuristicas, preparacao = _preparar_heuristicas(grafo, origens[0], saidas)
            # O resultado da verificação depende do estado e do objetivo,
            # pelo que é calculado uma vez e reutilizado para todas as origens.
            verificacoes = {
                saida: _verificar_admissibilidade(
                    grafo, origens, frozenset({saida}), heuristicas
                )
                for saida in saidas
            }
            for origem in origens:
                for objetivo in saidas:
                    alvo = frozenset({objetivo})
                    for algoritmo, heuristica, resultado in _procuras(
                        grafo, origem, alvo, heuristicas
                    ):
                        linhas.append({
                            "cenario": cenario,
                            "estado_mapa": nome_estado,
                            "origem": origem,
                            "objetivo": objetivo,
                            "algoritmo": algoritmo,
                            "heuristica": heuristica,
                            "admissivel_no_estado_testado": verificacoes[objetivo].get(
                                heuristica, ""
                            ),
                            "encontrado": resultado.encontrado,
                            "custo_caminho": resultado.custo,
                            "nos_expandidos": resultado.expandidos,
                            "tempo_execucao_segundos": resultado.tempo_cpu,
                            "tempo_preparacao_segundos": preparacao[heuristica],
                        })
    return linhas

# Guarda as linhas de resultados num ficheiro CSV.
def guardar_csv(
    linhas: list[dict[str, int | float | str | bool]],
    destino: Path,
    colunas: list[str] = COLUNAS,
    ) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8-sig", newline="") as ficheiro:
        escritor = csv.DictWriter(ficheiro, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)

# Lê as opções recebidas no terminal.
def _ler_argumentos() -> argparse.Namespace:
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
    return parser.parse_args()

# Executa a experiência escolhida e guarda os resultados.
def main() -> None:
    args = _ler_argumentos()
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
