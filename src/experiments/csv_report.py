# Escreve resultados e agrega métricas das experiências.

import csv
import statistics
from pathlib import Path


COLUNAS = [
    "cenario",
    "estrategia_coordenacao",
    "reserva_autonomia",
    "evasao",
    "variar_posicoes",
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
    "energia_consumida",
    "tempo_ultima_captura",
    "tempo_medio_ate_captura",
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


# Agrega médias e desvio-padrão por configuração.
def resumir_experiencias(
    linhas: list[dict[str, int | float | str]],
) -> list[dict[str, str | int | float]]:
    agrupamentos: dict[tuple[str, str, float], list[dict[str, int | float | str]]] = {}
    # Agrupa as execuções pela configuração usada.
    for linha in linhas:
        chave = (
            str(linha["cenario"]),
            str(linha["estrategia_coordenacao"]),
            float(linha["reserva_autonomia"]),
        )
        agrupamentos.setdefault(chave, []).append(linha)

    metricas = (
        "passos",
        "capturas",
        "taxa_captura",
        "fugas",
        "taxa_fuga",
        "bens_recolhidos",
        "custo_operacional_modelo",
        "distancia_percorrida",
        "recargas",
        "energia_recarregada",
        "energia_consumida",
        "drones_sem_energia",
    )
    resultado: list[dict[str, str | int | float]] = []
    # Calcula a média e o desvio-padrão de cada métrica.
    for (cenario, estrategia, reserva), grupo in agrupamentos.items():
        linha: dict[str, str | int | float] = {
            "cenario": cenario,
            "estrategia_coordenacao": estrategia,
            "reserva_autonomia": reserva,
            "evasao": grupo[0]["evasao"],
            "variar_posicoes": grupo[0]["variar_posicoes"],
            "executacoes": len(grupo),
        }
        for metrica in metricas:
            valores = [float(item[metrica]) for item in grupo]
            linha[f"{metrica}_media"] = statistics.fmean(valores)
            linha[f"{metrica}_desvio_padrao"] = (
                statistics.stdev(valores) if len(valores) > 1 else 0.0
            )
        for metrica in ("tempo_ultima_captura", "tempo_medio_ate_captura"):
            valores = [float(item[metrica]) for item in grupo if item[metrica] != ""]
            linha[f"{metrica}_media"] = statistics.fmean(valores) if valores else ""
            linha[f"{metrica}_desvio_padrao"] = (
                statistics.stdev(valores) if len(valores) > 1 else 0.0
            )
        resultado.append(linha)
    return resultado


