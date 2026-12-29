# simulation.py: Simulação da interceção em ambiente por procura.

from __future__ import annotations

from dataclasses import dataclass, field
import random
from collections import defaultdict

from .agents import Drone, Intruso, PerfilIntruso
from .coordinator import Coordenador
from .graph import Grafo, TipoNo
from .cenarios import preparar_cenario, variar_posicoes_intrusos
from .eventos import mudar_topologia, adicionar_intrusos_agendados
from .movimento_drones import (detetados, mover_drone)
from .movimento_intrusos import mover_intruso

RESERVA_AUTONOMIA_ATE_RECARGA = 10.0


@dataclass
class ResultadoSimulacao:
    passos: int
    capturas: int
    intrusos: int
    bens_recolhidos: int
    custo_operacional: float
    distancia_percorrida: float
    recargas: int
    capturas_por_perfil: dict[str, int] = field(default_factory=dict)
    fugas: int = 0
    energia_recarregada: float = 0.0
    drones_sem_energia: int = 0
    tempo_ultima_captura: int | None = None
    energia_consumida: float = 0.0
    tempo_medio_ate_captura: float | None = None

class Simulacao:
    def __init__(
        self,
        g: Grafo | None = None,
        drones: list[Drone] | None = None,
        intrusos: list[Intruso] | None = None,
        seed: int = 1,
        cenario: str = "classico",
        estrategia_coordenacao: str = "preditiva",
        reserva_autonomia: float = RESERVA_AUTONOMIA_ATE_RECARGA,
        variar_posicoes: bool = False,
        evasao: bool = True,
    ) -> None:
        if cenario not in {"classico", "complexo"}:
            raise ValueError(f"Cenário desconhecido: {cenario}")
        if reserva_autonomia < 0:
            raise ValueError("A reserva de autonomia não pode ser negativa.")
        self.cenario = cenario
        self.reserva_autonomia = reserva_autonomia
        self.evasao = evasao

        preparar_cenario(self, g, drones, intrusos, cenario)
        self.coordenador = Coordenador(
            self.g,
            self.drones,
            estrategia=estrategia_coordenacao,
            evasao=self.evasao,
            reserva_autonomia=self.reserva_autonomia,
        )

        # Separar os geradores evita que adicionar/remover um drone altere a
        # sequência aleatória usada pelos intrusos nas experiências.
        self._rng_intrusos = random.Random(seed)
        self._rng_drones = random.Random(seed ^ 0x9E3779B9)

        # Usa um gerador separado para não alterar os movimentos aleatórios.
        if variar_posicoes and intrusos is None:
            variar_posicoes_intrusos(self, random.Random(seed ^ 0x85EBCA6B))

        # Inicializa as métricas e os registos de eventos.
        self.passos = 0
        self.capturas = 0
        self.tempo_ultima_captura: int | None = None
        self._passos_entrada = {intruso.id: 0 for intruso in self.intrusos}
        self._tempos_captura: list[int] = []
        self.bens_recolhidos = 0
        self.recargas = 0
        self.energia_recarregada = 0.0
        self.energia_consumida = 0.0
        self.custo_operacional = 0.0
        self._drones_sem_energia: set[str] = set()
        self.distancia_percorrida = 0.0
        self.capturas_por_perfil: dict[str, int] = {perfil.value: 0 for perfil in PerfilIntruso}
        self.eventos_ultimo_passo: list[str] = []
        self.eventos: list[str] = []

    @property
    def fugas(self) -> int:
        return sum(intruso.escapou for intruso in self.intrusos)

    @property
    def terminou(self) -> bool:
        agentes_resolvidos = all(intruso.capturado or intruso.escapou for intruso in self.intrusos)
        ha_intrusos_por_chegar = any(instante > self.passos for instante in self._novos_intrusos)
        return agentes_resolvidos and not ha_intrusos_por_chegar

    def _capturar(self) -> None:
        por_localizacao: defaultdict[str, list[Intruso]] = defaultdict(list)
        for intruso in self.intrusos:
            if not intruso.capturado and not intruso.escapou:
                por_localizacao[intruso.localizacao].append(intruso)

        for drone in self.drones:
            for intruso in por_localizacao.get(drone.localizacao, []):
                if not intruso.capturado:
                    intruso.capturado = True
                    self.capturas += 1
                    # Guarda o passo da última captura, mesmo que a simulação continue.
                    self.tempo_ultima_captura = self.passos
                    entrada = self._passos_entrada[intruso.id]
                    self._tempos_captura.append(self.passos - entrada)
                    self.capturas_por_perfil[intruso.perfil.value] += 1
                    evento = f"{intruso.id} intercetado por {drone.id}"
                    self.eventos_ultimo_passo.append(evento)
                    self.eventos.append(f"Passo {self.passos}: {evento}")

    # Executa um passo na ordem usada pela simulação.
    def passo(self) -> bool:
        self._iniciar_passo()
        mudar_topologia(self)
        adicionar_intrusos_agendados(self)
        self._capturar()
        na_saida = self._intrusos_na_saida()
        self._mover_intrusos()
        self._coordenar_drones()
        self._mover_drones()
        self._capturar()
        self._registar_fugas(na_saida)
        return self.terminou

    def _iniciar_passo(self) -> None:
        self.passos += 1
        self.eventos_ultimo_passo = []

    def _intrusos_na_saida(self) -> set[str]:
        # Só podem fugir os que já estavam numa saída antes de se moverem.
        saidas = {no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)}
        return {
            intruso.id
            for intruso in self.intrusos
            if intruso.localizacao in saidas and not intruso.capturado
        }

    def _mover_intrusos(self) -> None:
        for intruso in self.intrusos:
            # Velocidade 1.5 significa 3 movimentos a cada 2 tempos.
            movimentos = int(intruso.velocidade)
            if self._rng_intrusos.random() < intruso.velocidade - movimentos:
                movimentos += 1
            for _ in range(movimentos):
                mover_intruso(self, intruso)
                self._capturar()

    def _coordenar_drones(self) -> None:
        self.coordenador.atualizar(detetados(self))

    def _mover_drones(self) -> None:
        for drone in self.drones:
            mover_drone(self, drone)

    def _registar_fugas(self, intrusos_que_ja_estavam_na_saida: set[str]) -> None:
        saidas = {no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)}
        for intruso in self.intrusos:
            if (
                not intruso.capturado
                and not intruso.escapou
                and intruso.id in intrusos_que_ja_estavam_na_saida
                and intruso.localizacao in saidas
            ):
                intruso.escapou = True
                evento = f"{intruso.id} conseguiu fugir por {intruso.localizacao}"
                self.eventos_ultimo_passo.append(evento)
                self.eventos.append(f"Passo {self.passos}: fugiu {intruso.id}")

    # Executa até à resolução da missão ou ao limite de passos.
    def executar(self, limite: int = 50) -> ResultadoSimulacao:
        for _ in range(limite):
            if self.terminou:
                break
            if self.passo():
                break

        return ResultadoSimulacao(
            passos=self.passos,
            capturas=self.capturas,
            intrusos=len(self.intrusos),
            bens_recolhidos=self.bens_recolhidos,
            custo_operacional=self.custo_operacional,
            distancia_percorrida=self.distancia_percorrida,
            recargas=self.recargas,
            energia_recarregada=self.energia_recarregada,
            energia_consumida=self.energia_consumida,
            tempo_ultima_captura=self.tempo_ultima_captura,
            tempo_medio_ate_captura=(
                sum(self._tempos_captura) / len(self._tempos_captura)
                if self._tempos_captura else None
            ),
            drones_sem_energia=len(self._drones_sem_energia),
            capturas_por_perfil=self.capturas_por_perfil.copy(),
            fugas=self.fugas,
        )


if __name__ == "__main__":
    resultado = Simulacao(cenario="complexo").executar()
    print(
        "Passos:", resultado.passos,
        "| Capturas:", resultado.capturas,
        "| Fugas:", resultado.fugas,
        "/", resultado.intrusos,
        "| Bens:", resultado.bens_recolhidos,
        "| Custo:", round(resultado.custo_operacional, 2),
    )
