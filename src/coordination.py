"""Coordenação e atribuição de destinos aos drones."""

from __future__ import annotations

from .agents import Drone, Intruso, PerfilIntruso
from .graph import Grafo, TipoNo
from .heuristics import h_euclidiana
from .search import a_estrela, ucs

# Coordena a ação dos drones em resposta à detecção de intrusos.
class Coordenador:
    # Inicializa o coordenador e a estratégia escolhida.
    def __init__(
        self,
        g: Grafo,
        drones: list[Drone],
        estrategia: str = "preditiva",
    ) -> None:
        if estrategia not in {"preditiva", "reativa"}:
            raise ValueError(f"Estratégia de coordenação desconhecida: {estrategia}")
        self.g = g
        self.drones = drones
        self.estrategia = estrategia
        self.alocacoes: dict[str, str] = {}

    # Prevê um nó futuro no percurso do intruso.
    def previsao(self, intruso: Intruso) -> str | None:
        """Estima um nó à frente no percurso de menor custo do intruso."""
        # O perfil determina os objetivos usados na procura.
        objetivos = frozenset(no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA))
        if intruso.perfil == PerfilIntruso.RECOLHEDOR:
            pontos = [
                no.id for no in self.g.nos_do_tipo(TipoNo.PONTO_INTERESSE)
                if no.valor > 0
            ]
            if pontos:
                objetivos = frozenset(pontos)

        r = ucs(self.g, intruso.localizacao, objetivos)
        if not r.encontrado or len(r.caminho) < 2:
            return intruso.localizacao
        # Avança até dois nós do caminho, sem ultrapassar o destino.
        indice = min(2, len(r.caminho) - 1)
        intruso.destino_previsao = r.caminho[indice]
        return intruso.destino_previsao

    # Escolhe o drone disponível com menor custo.
    def _escolher_drone(self, livres: list[Drone], alvo: str) -> Drone | None:
        melhor_drone = None
        melhor_custo = float("inf")
        for drone in livres:
            caminho = a_estrela(self.g, drone.localizacao, frozenset({alvo}))
            if not caminho.encontrado:
                continue
            custo = caminho.custo / max(drone.velocidade, 0.1)
            custo += drone.custo_operacional * caminho.custo
            if custo < melhor_custo:
                melhor_custo = custo
                melhor_drone = drone
        return melhor_drone

    # Atualiza os destinos dos drones disponíveis.
    def atualizar(
        self,
        intrusos_detectados: list[Intruso],
        ) -> None:
        self.alocacoes.clear()
        livres = [d for d in self.drones if d.pode_mover()]
        saidas = [no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)]

        # Atribuição sequencial. A ordem importa, cada drone escolhido
        # deixa de estar disponível para os intrusos seguintes.
        for intruso in intrusos_detectados:
            if intruso.capturado:
                continue
            alvo_previsao = (
                self.previsao(intruso)
                if self.estrategia == "preditiva"
                else intruso.localizacao
            )
            if alvo_previsao is None:
                alvo_previsao = intruso.localizacao

            drone = self._escolher_drone(livres, alvo_previsao)
            if drone is not None:
                livres.remove(drone)
                self.alocacoes[drone.id] = intruso.localizacao
                drone.destino = alvo_previsao

        # Os drones que sobraram são encaminhados para a saída mais próxima.
        for drone in livres:
            if not saidas:
                continue
            melhor_saida = min(
                saidas,
                key=lambda s: a_estrela(
                    self.g,
                    drone.localizacao,
                    frozenset({s}),
                    h=h_euclidiana,
                ).custo,
            )
            drone.destino = melhor_saida
            self.alocacoes[drone.id] = melhor_saida


