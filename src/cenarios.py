#cenarios.py: cria os agentes e as entradas agendadas de cada cenário.

import random

from .agents import Drone, Intruso, PerfilIntruso
from .graph import Grafo, TipoNo
from .mapas import criar_grafo, criar_grafo_complexo


# Prepara os agentes sem alterar a ordem das listas.
def preparar_cenario(simulacao, g, drones, intrusos, cenario):
    # Usa o mapa recebido ou cria o mapa do cenário.
    simulacao.g = g or (criar_grafo_complexo() if cenario == "complexo" else criar_grafo())

    # Prepara os drones e intrusos iniciais.
    if drones is not None:
        simulacao.drones = drones
    elif cenario == "complexo":
        simulacao.drones = [
            Drone("D1", "C1", velocidade=1.4, autonomia=90.0,
                  autonomia_maxima=90.0, custo_operacional=1.0,
                  alcance_deteccao=6.0),
            Drone("D2", "R1", velocidade=1.2, autonomia=85.0,
                  autonomia_maxima=85.0, custo_operacional=1.2,
                  alcance_deteccao=8.0),
            Drone("D3", "S1", velocidade=1.3, autonomia=85.0,
                  autonomia_maxima=85.0, custo_operacional=1.4,
                  alcance_deteccao=4.5),
        ]
    else:
        simulacao.drones = [
            Drone("D1", "C1", velocidade=2.0, autonomia=30.0,
                  autonomia_maxima=30.0, custo_operacional=1.0,
                  alcance_deteccao=7.0),
            Drone("D2", "R1", velocidade=1.5, autonomia=24.0,
                  autonomia_maxima=24.0, custo_operacional=1.5,
                  alcance_deteccao=5.0),
        ]
    if intrusos is not None:
        simulacao.intrusos = intrusos
    elif cenario == "complexo":
        simulacao.intrusos = [
            Intruso("I1", "C9", PerfilIntruso.RECOLHEDOR, velocidade=1.0),
            Intruso("I2", "C5", PerfilIntruso.ESTRATEGICO, velocidade=1.2),
            Intruso("I3", "C4", PerfilIntruso.RECOLHEDOR, velocidade=1.0),
            Intruso("I4", "C11", PerfilIntruso.ESTRATEGICO, velocidade=1.5),
        ]
    else:
        simulacao.intrusos = [
            Intruso("I1", "C4", PerfilIntruso.RECOLHEDOR, velocidade=1.0),
            Intruso("I2", "PI1", PerfilIntruso.ESTRATEGICO, velocidade=1.5),
        ]
    # Agenda entradas adicionais no cenário complexo.
    simulacao._novos_intrusos: dict[int, list[Intruso]] = {}
    if cenario == "classico" and intrusos is None:
        simulacao._novos_intrusos = {
            5: [Intruso("I3", "C4", PerfilIntruso.RECOLHEDOR, velocidade=1.0)],
            9: [Intruso("I4", "C3", PerfilIntruso.ESTRATEGICO, velocidade=1.5)],
        }
    elif cenario == "complexo" and intrusos is None:
        simulacao._novos_intrusos = {
            7: [Intruso("I5", "C10", PerfilIntruso.RECOLHEDOR, velocidade=1.2)],
            14: [Intruso("I6", "C3", PerfilIntruso.ESTRATEGICO, velocidade=1.7)],
        }


def variar_posicoes_intrusos(simulacao, gerador: random.Random) -> None:
    # Escolhe nós transitáveis de corredor para as posições iniciais.
    ocupados = {drone.localizacao for drone in simulacao.drones}
    candidatos = [
        no.id for no in simulacao.g.nos()
        if no.tipo == TipoNo.CORREDOR and no.id not in ocupados
    ]
    agendados = [i for grupo in simulacao._novos_intrusos.values() for i in grupo]
    for intruso in simulacao.intrusos + agendados:
        if candidatos:
            intruso.localizacao = gerador.choice(candidatos)
