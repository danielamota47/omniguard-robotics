# experiments.py: execução repetida e comparável das configurações de simulação

from __future__ import annotations
import argparse
from pathlib import Path

from .agents import PerfilIntruso
from .comparacao_procura import executar_comparacoes_procura
from .relatorio_csv import COLUNAS, COLUNAS_PROCURA, guardar_csv, resumir_experiencias
from .simulation import ResultadoSimulacao, Simulacao


def executar_experiencias(
    cenarios: list[str],
    numero_execucoes: int,
    primeira_semente: int,
    estrategias: list[str] | None = None,
    reservas: list[float] | None = None,
    variar_posicoes: bool = True,
    evasao: bool = True,
) -> list[dict[str, int | float | str]]:
    if numero_execucoes < 1:
        raise ValueError("O número de execuções tem de ser pelo menos 1.")
    if not cenarios:
        raise ValueError("Indica pelo menos um cenário.")
    # Define as configurações por omissão.
    estrategias = estrategias or ["preditiva", "reativa"]
    reservas = reservas or [10.0]

    # Executa cada combinação de cenário, estratégia, reserva e semente.
    linhas: list[dict[str, int | float | str]] = []
    for cenario in cenarios:
        for estrategia in estrategias:
            for reserva in reservas:
                for semente in range(primeira_semente, primeira_semente + numero_execucoes):
                    simulacao = Simulacao(
                        seed=semente,
                        cenario=cenario,
                        estrategia_coordenacao=estrategia,
                        reserva_autonomia=reserva,
                        variar_posicoes=variar_posicoes,
                        evasao=evasao,
                    )
                    resultado = simulacao.executar()
                    linhas.append(_linha_experiencia(
                        cenario, estrategia, reserva, semente, simulacao, resultado
                    ) | {"variar_posicoes": int(variar_posicoes)})
    return linhas


def _linha_experiencia(
    cenario: str,
    estrategia: str,
    reserva: float,
    semente: int,
    simulacao: Simulacao,
    resultado: ResultadoSimulacao,
) -> dict[str, int | float | str]:
    # Reúne as métricas gerais e separa os intrusos por perfil.
    total = resultado.intrusos
    por_perfil = {
        perfil: [intruso for intruso in simulacao.intrusos if intruso.perfil == perfil]
        for perfil in PerfilIntruso
    }
    recolhedores = por_perfil[PerfilIntruso.RECOLHEDOR]
    estrategicos = por_perfil[PerfilIntruso.ESTRATEGICO]
    # Prepara uma linha com as métricas desta execução.
    return {
        "cenario": cenario,
        "estrategia_coordenacao": estrategia,
        "reserva_autonomia": reserva,
        "evasao": int(simulacao.evasao),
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
        "energia_consumida": resultado.energia_consumida,
        "tempo_ultima_captura": (
            resultado.tempo_ultima_captura if resultado.tempo_ultima_captura is not None else ""
        ),
        "tempo_medio_ate_captura": (
            resultado.tempo_medio_ate_captura if resultado.tempo_medio_ate_captura is not None else ""
        ),
        "drones_sem_energia": resultado.drones_sem_energia,
        "capturas_recolhedores": resultado.capturas_por_perfil.get("recolhedor", 0),
        "capturas_estrategicos": resultado.capturas_por_perfil.get("estrategico", 0),
        "intrusos_recolhedores": len(recolhedores),
        "intrusos_estrategicos": len(estrategicos),
        "fugas_recolhedores": sum(intruso.escapou for intruso in recolhedores),
        "fugas_estrategicos": sum(intruso.escapou for intruso in estrategicos),
        "bens_recolhidos_por_intrusos": sum(
            intruso.bens_recolhidos
            for intruso in simulacao.intrusos
        ),
    }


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
        "--sem-evasao",
        action="store_true",
        help="O intruso estratégico ignora os drones.",
    )
    parser.add_argument(
        "--posicoes-fixas",
        action="store_true",
        help="Não varia as posições dos intrusos com a semente.",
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
    parser.add_argument("--output", type=Path, default=None, help="Caminho do CSV de saída.")
    parser.add_argument(
        "--summary-output",
        type=Path,
        default=None,
        help="CSV agregado por configuração; apenas disponível no modo simulation.",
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
            variar_posicoes=not args.posicoes_fixas,
            evasao=not args.sem_evasao,
        )
        colunas = COLUNAS
    else:
        destino = args.output or Path("results") / "search.csv"
        linhas = executar_comparacoes_procura(cenarios)
        colunas = COLUNAS_PROCURA
    guardar_csv(linhas, destino, colunas)
    if args.mode == "simulation" and args.summary_output is not None:
        resumo = resumir_experiencias(linhas)
        if resumo:
            colunas_resumo = list(resumo[0])
            guardar_csv(resumo, args.summary_output, colunas_resumo)
    print(
        f"Guardadas {len(linhas)} linhas em {destino}. "
        f"Modo: {args.mode}; cenários: {', '.join(cenarios)}."
    )


if __name__ == "__main__":
    main()
