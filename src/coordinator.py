"""
coordinator.py: alocação de drones aos intrusos detetados
"""

from __future__ import annotations
from .agents import Drone, Intruso, PerfilIntruso
from .graph import Grafo, TipoNo
from .search import a_estrela, h_euclidiana, ucs

class Coordenador:
    def __init__(self, g: Grafo, drones: list[Drone], estrategia: str = "preditiva",) -> None:
        if estrategia not in {"preditiva", "reativa"}:
            raise ValueError(f"Estratégia de coordenação desconhecida: {estrategia}")
        self.g = g
        self.drones = drones
        self.estrategia = estrategia
        self.alocacoes: dict[str, str] = {}

    def previsao(self, intruso: Intruso) -> str | None:
        objetivos = frozenset(no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA))
        if intruso.perfil == PerfilIntruso.RECOLHEDOR:
            pontos = [no.id for no in self.g.nos_do_tipo(TipoNo.PONTO_INTERESSE) if no.valor > 0]
            if pontos:
                objetivos = frozenset(pontos)

        resultado = ucs(self.g, intruso.localizacao, objetivos)
        if not resultado.encontrado or len(resultado.caminho) < 2:
            return intruso.localizacao
        indice = min(2, len(resultado.caminho) - 1)
        intruso.destino_previsao = resultado.caminho[indice]
        return intruso.destino_previsao

    def atualizar(self, intrusos_detectados: list[Intruso]) -> None:
        self.alocacoes.clear()
        livres = [drone for drone in self.drones if drone.pode_mover()]
        saidas = [no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)]

        for intruso in intrusos_detectados:
            if intruso.capturado:
                continue
            alvo = (self.previsao(intruso) if self.estrategia == "preditiva"else intruso.localizacao)
            if alvo is None:
                alvo = intruso.localizacao

            melhor: tuple[float, Drone | None] = (float("inf"), None)
            for drone in livres:
                resultado = a_estrela(self.g, drone.localizacao, frozenset({alvo}), h=h_euclidiana)
                if resultado.encontrado:
                    custo = (
                        resultado.custo / max(drone.velocidade, 0.1)
                        + drone.custo_operacional * resultado.custo
                    )
                    if custo < melhor[0]:
                        melhor = (custo, drone)

            if melhor[1] is not None:
                drone = melhor[1]
                livres.remove(drone)
                self.alocacoes[drone.id] = intruso.localizacao
                drone.destino = alvo

        for drone in livres:
            if not saidas:
                continue
            melhor_saida = min(
                saidas,
                key=lambda saida: a_estrela(self.g, drone.localizacao, frozenset({saida}), h=h_euclidiana).custo)
            drone.destino = melhor_saida
            self.alocacoes[drone.id] = melhor_saida
