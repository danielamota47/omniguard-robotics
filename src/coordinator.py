# coordinator.py: alocação de drones aos intrusos detetados

from __future__ import annotations
from .agents import Drone, Intruso, PerfilIntruso
from .evasion import proximo_no_de_fuga
from .graph import Grafo, TipoNo
from .heuristics import h_euclidiana
from .recharge import necessita_recarga
from .search import a_estrela, ucs

class Coordenador:
    def __init__(
        self, g: Grafo, drones: list[Drone], estrategia: str = "preditiva",
        evasao: bool = True, reserva_autonomia: float = 10.0,
    ) -> None:
        if estrategia not in {"preditiva", "reativa"}:
            raise ValueError(f"Estratégia de coordenação desconhecida: {estrategia}")
        self.g = g
        self.drones = drones
        self.estrategia = estrategia
        self.evasao = evasao
        self.reserva_autonomia = reserva_autonomia

    # Estima a posição futura a partir do objetivo do intruso.
    def previsao(self, intruso: Intruso) -> str | None:
        # Escolhe os objetivos de acordo com o perfil.
        objetivos = frozenset(no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA))
        if intruso.perfil == PerfilIntruso.RECOLHEDOR:
            pontos = [no.id for no in self.g.nos_do_tipo(TipoNo.PONTO_INTERESSE) if no.valor > 0]
            if pontos:
                objetivos = frozenset(pontos)
        if self.evasao:
            posicao = intruso.localizacao
            drones = [drone.localizacao for drone in self.drones]
            # Usa a mesma decisão de fuga, mantendo fixas as posições conhecidas.
            for _ in range(2):
                seguinte = proximo_no_de_fuga(
                    self.g, posicao, objetivos, drones, intruso.alcance_visao
                )
                if seguinte == posicao:
                    break
                posicao = seguinte
            return posicao

        # Usa o caminho de menor custo para prever a posição.
        resultado = ucs(self.g, intruso.localizacao, objetivos)
        if not resultado.encontrado or len(resultado.caminho) < 2:
            return intruso.localizacao
        indice = min(2, len(resultado.caminho) - 1)
        return resultado.caminho[indice]

    # Distribui os intrusos detetados pelos drones disponíveis.
    def atualizar(self, intrusos_detectados: list[Intruso]) -> None:
        # Recomeça a distribuição com os drones disponíveis.
        livres = [
            drone for drone in self.drones
            if drone.pode_mover()
            and not necessita_recarga(self.g, drone, self.reserva_autonomia)
        ]
        livres = self._atribuir_intrusos(intrusos_detectados, livres)
        self._enviar_livres_para_saidas(livres)

    def _atribuir_intrusos(
        self, intrusos_detectados: list[Intruso], livres: list[Drone]
    ) -> list[Drone]:
        # Escolhe um drone livre para cada intruso.
        for intruso in intrusos_detectados:
            if intruso.capturado:
                continue
            if self.estrategia == "preditiva":
                alvo = self.previsao(intruso)
            else:
                alvo = intruso.localizacao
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
                drone.destino = alvo

        return livres

    def _enviar_livres_para_saidas(self, livres: list[Drone]) -> None:
        saidas = [no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)]
        ocupacao = dict.fromkeys(saidas, 0)

        # Equilibra os drones livres pelas saídas alcançáveis.
        for drone in livres:
            custos = {}
            for saida in saidas:
                resultado = a_estrela(self.g, drone.localizacao, frozenset({saida}), h=h_euclidiana)
                if resultado.encontrado:
                    custos[saida] = resultado.custo
            if not custos:
                continue
            melhor_saida = min(custos, key=lambda saida: (ocupacao[saida], custos[saida]))
            drone.destino = melhor_saida
            ocupacao[melhor_saida] += 1
