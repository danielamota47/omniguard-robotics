# Compara algoritmos e heurísticas em estados do mapa.

import time

from ..graph import Grafo, TipoNo
from ..mapas import criar_grafo, criar_grafo_complexo
from ..heuristics import (Heuristica, criar_h_alt, criar_h_relaxada, criar_h_zonas, h_euclidiana)
from ..search import a_estrela, bfs, dfs, greedy, ucs


# Compara cada heurística com os custos de UCS para o mesmo objetivo.
def _verificar_admissibilidade(
    grafo: Grafo,
    origens: list[str],
    alvo: frozenset[str],
    heuristicas: dict[str, Heuristica],
) -> dict[str, bool]:
    # Calcula os custos de referência uma vez por origem.
    referencias = {origem: ucs(grafo, origem, alvo) for origem in origens}
    # Verifica se cada estimativa respeita esses custos.
    return {
        nome: all(
            not referencia.encontrado
            or heuristica(grafo, origem, alvo) <= referencia.custo + 1e-9
            for origem, referencia in referencias.items()
        )
        for nome, heuristica in heuristicas.items()
    }


def _preparar_comparacao(grafo: Grafo):
    # Escolhe marcos afastados entre si.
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
    # Prepara os objetivos e as heurísticas para este mapa.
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
    # A admissibilidade depende do mapa e do objetivo, não da origem
    # da procura que está a ser registada.
    verificacoes = {
        saida: _verificar_admissibilidade(grafo, origens, frozenset({saida}), heuristicas)
        for saida in saidas
    }
    return origens, saidas, heuristicas, preparacao, verificacoes


def executar_comparacoes_procura(cenarios: list[str]) -> list[dict[str, int | float | str | bool]]:
    linhas: list[dict[str, int | float | str | bool]] = []
    # Testa o mapa aberto e cada bloqueio em separado.
    for cenario in cenarios:
        criar = criar_grafo_complexo if cenario == "complexo" else criar_grafo
        grafo_base = criar()
        bloqueaveis = [
            no.id
            for no in grafo_base.nos()
            if no.tipo in {TipoNo.PORTA, TipoNo.BARREIRA}
        ]
        estados = [("aberto", None)] + [(f"fechado_{no_id}", no_id) for no_id in bloqueaveis]
        for nome_estado, no_fechado in estados:
            grafo = criar()
            if no_fechado is not None:
                grafo.definir_aberto(no_fechado, False)
            origens, saidas, heuristicas, preparacao, verificacoes = _preparar_comparacao(grafo)
            # Compara os algoritmos para cada par de origem e saída.
            for origem in origens:
                for objetivo in saidas:
                    alvo = frozenset({objetivo})
                    admissibilidade = verificacoes[objetivo]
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


