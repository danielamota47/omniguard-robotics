"""
simulation.py: Simulação da interceção em ambiente por procura.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
from collections import defaultdict

from .agents import Drone, Intruso, PerfilIntruso
from .graph import (
    Grafo,
    TipoNo,
    criar_grafo,
    criar_grafo_complexo,
    tempo_travessia,
)
from .search import (
    a_estrela,
    ucs,
    h_bloqueios,
    h_rota_de_fuga,
)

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

class Coordenador:
    def __init__(self, g: Grafo, drones: list[Drone]) -> None:
        self.g = g
        self.drones = drones
        self.alocacoes: dict[str, str] = {}

    def previsao(self, intruso: Intruso) -> str | None:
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
        indice = min(2, len(r.caminho) - 1)
        intruso.destino_previsao = r.caminho[indice]
        return intruso.destino_previsao

    def atualizar(
        self,
        intrusos_detectados: list[Intruso],
    ) -> None:
        self.alocacoes.clear()
        livres = [d for d in self.drones if d.pode_mover()]
        saidas = [no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)]

        #para intrusos detetados: o drone que consegue chegar antes ao nó previsto 
        for intruso in intrusos_detectados:
            if intruso.capturado:
                continue
            alvo_previsao = self.previsao(intruso)
            if alvo_previsao is None:
                alvo_previsao = intruso.localizacao

            melhor: tuple[float, Drone | None] = (float("inf"), None)
            for drone in livres:
                r = a_estrela(
                    self.g,
                    drone.localizacao,
                    frozenset({alvo_previsao}),
                    h=h_rota_de_fuga,
                )
                if r.encontrado:
                    custo = r.custo / max(drone.velocidade, 0.1)
                    custo += drone.custo_operacional * r.custo
                    if custo < melhor[0]:
                        melhor = (custo, drone)

            if melhor[1] is not None:
                drone = melhor[1]
                livres.remove(drone)
                self.alocacoes[drone.id] = intruso.localizacao
                drone.destino = alvo_previsao

        #para intrusos ainda não detetados: drones pelas saídas
        for drone in livres:
            if not saidas:
                continue
            melhor_saida = min(
                saidas,
                key=lambda s: a_estrela(
                    self.g,
                    drone.localizacao,
                    frozenset({s}),
                    h=h_bloqueios,
                ).custo,
            )
            drone.destino = melhor_saida
            self.alocacoes[drone.id] = melhor_saida


class Simulacao:
    def __init__(
        self,
        g: Grafo | None = None,
        drones: list[Drone] | None = None,
        intrusos: list[Intruso] | None = None,
        seed: int = 1,
        cenario: str = "classico",
    ) -> None:
        if cenario not in {"classico", "complexo"}:
            raise ValueError(f"Cenário desconhecido: {cenario}")
        self.cenario = cenario
        self.g = g or (
            criar_grafo_complexo() if cenario == "complexo" else criar_grafo()
        )
        if drones is not None:
            self.drones = drones
        elif cenario == "complexo":
            self.drones = [
                Drone("D1", "C1", velocidade=1.4, autonomia=90.0,
                      autonomia_maxima=90.0, custo_operacional=1.0,
                      alcance_deteccao=2.5),
                Drone("D2", "R1", velocidade=1.2, autonomia=85.0,
                      autonomia_maxima=85.0, custo_operacional=1.2,
                      alcance_deteccao=3.0),
                Drone("D3", "S1", velocidade=1.3, autonomia=85.0,
                      autonomia_maxima=85.0, custo_operacional=1.4,
                      alcance_deteccao=2.5),
            ]
        else:
            self.drones = [
                Drone("D1", "C1", velocidade=2.0, autonomia=30.0,
                      autonomia_maxima=30.0, custo_operacional=1.0,
                      alcance_deteccao=7.0),
                Drone("D2", "R1", velocidade=1.5, autonomia=24.0,
                      autonomia_maxima=24.0, custo_operacional=1.5,
                      alcance_deteccao=5.0),
            ]
        if intrusos is not None:
            self.intrusos = intrusos
        elif cenario == "complexo":
            self.intrusos = [
                Intruso("I1", "C9", PerfilIntruso.RECOLHEDOR, velocidade=1.0),
                Intruso("I2", "C5", PerfilIntruso.ESTRATEGICO, velocidade=1.2),
                Intruso("I3", "C4", PerfilIntruso.RECOLHEDOR, velocidade=1.0),
                Intruso("I4", "C11", PerfilIntruso.ESTRATEGICO, velocidade=1.5),
            ]
        else:
            self.intrusos = [
                Intruso("I1", "C4", PerfilIntruso.RECOLHEDOR, velocidade=1.0),
                Intruso("I2", "PI1", PerfilIntruso.ESTRATEGICO, velocidade=1.5),
            ]
        self._novos_intrusos: dict[int, list[Intruso]] = {}
        if cenario == "complexo" and intrusos is None:
            self._novos_intrusos = {
                7: [Intruso("I5", "C10", PerfilIntruso.RECOLHEDOR, velocidade=1.2)],
                14: [Intruso("I6", "C3", PerfilIntruso.ESTRATEGICO, velocidade=1.7)],
            }
        self.coordenador = Coordenador(self.g, self.drones)
        self._rng = random.Random(seed)
        self.passos = 0
        self.capturas = 0
        self.bens_recolhidos = 0
        self.recargas = 0
        self.distancia_percorrida = 0.0
        self.capturas_por_perfil: dict[str, int] = {
            perfil.value: 0 for perfil in PerfilIntruso
        }
        self.eventos_ultimo_passo: list[str] = []
        self.eventos: list[str] = []
        self._ultimo_evento = 20

    @property
    def fugas(self) -> int:
        return sum(intruso.escapou for intruso in self.intrusos)

    @property
    def terminou(self) -> bool:
        agentes_resolvidos = all(
            intruso.capturado or intruso.escapou for intruso in self.intrusos
        )
        ha_intrusos_por_chegar = any(
            instante > self.passos for instante in self._novos_intrusos
        )
        return (
            agentes_resolvidos
            and not ha_intrusos_por_chegar
            and self.passos >= self._ultimo_evento
        )

    def _mudar_topologia(self) -> None:
        tem_barreira_2 = any(no.id == "B2" for no in self.g.nos())
        alteracoes_por_passo = {
            4: {"P1": False},
            8: {"P1": True, "B1": False},
            12: {"B1": True},
            16: {"P1": False, **({"B2": True} if tem_barreira_2 else {})},
            20: {"P1": True, **({"B2": False} if tem_barreira_2 else {})},
        }
        alteracoes = alteracoes_por_passo.get(self.passos)
        if alteracoes:
            saidas = {n.id for n in self.g.nos_do_tipo(TipoNo.SAIDA)}
            anteriores = {
                no_id: self.g.no(no_id).aberto for no_id in alteracoes
            }
            mudou = False
            for no_id, estado in alteracoes.items():
                no = self.g.no(no_id)
                if no.aberto != estado:
                    no.aberto = estado
                    mudou = True

            posicoes = {drone.localizacao for drone in self.drones}
            posicoes.update(
                intruso.localizacao
                for intruso in self.intrusos
                if not intruso.capturado and not intruso.escapou
            )
            rotas_validas = all(
                self.g.existe_rota(posicao, saidas) for posicao in posicoes
            )
            if mudou and not rotas_validas:
                for no_id, estado in anteriores.items():
                    self.g.no(no_id).aberto = estado
            elif mudou:
                self.g.versao += 1
                fechadas = [
                    no_id for no_id, estado in alteracoes.items() if not estado
                ]
                abertas = [
                    no_id for no_id, estado in alteracoes.items() if estado
                ]
                descricao = []
                if fechadas:
                    descricao.append("fechou " + ", ".join(fechadas))
                if abertas:
                    descricao.append("abriu " + ", ".join(abertas))
                evento = "Portas/barreiras: " + "; ".join(descricao)
                self.eventos_ultimo_passo.append(evento)
                self.eventos.append(f"Passo {self.passos}: {evento}")

        if self.passos == 8:
            self.g.definir_recarga_disponivel("R1", False)
            evento = "Estação R1 indisponível"
            self.eventos_ultimo_passo.append(evento)
            self.eventos.append(f"Passo {self.passos}: {evento}")
        elif self.passos == 12:
            self.g.definir_recarga_disponivel("R1", True)
            evento = "Estação R1 novamente disponível"
            self.eventos_ultimo_passo.append(evento)
            self.eventos.append(f"Passo {self.passos}: {evento}")
        if self.cenario == "complexo" and self.passos == 10:
            self.g.definir_recarga_disponivel("R2", False)
            evento = "Estação R2 indisponível"
            self.eventos_ultimo_passo.append(evento)
            self.eventos.append(f"Passo {self.passos}: {evento}")
        elif self.cenario == "complexo" and self.passos == 15:
            self.g.definir_recarga_disponivel("R2", True)
            evento = "Estação R2 novamente disponível"
            self.eventos_ultimo_passo.append(evento)
            self.eventos.append(f"Passo {self.passos}: {evento}")

    def _adicionar_intrusos_agendados(self) -> None:
        for intruso in self._novos_intrusos.pop(self.passos, []):
            self.intrusos.append(intruso)
            self.eventos_ultimo_passo.append(
                f"Novo intruso: {intruso.id} entrou em {intruso.localizacao}"
            )
            self.eventos.append(
                f"Passo {self.passos}: entrou {intruso.id} em {intruso.localizacao}"
            )

    def _mover_intruso(self, intruso: Intruso) -> None:
        if intruso.capturado or intruso.escapou:
            return

        if intruso.perfil == PerfilIntruso.RECOLHEDOR:
            pontos = [
                no.id for no in self.g.nos_do_tipo(TipoNo.PONTO_INTERESSE)
                if no.valor > 0
            ]
            if pontos:
                r = ucs(self.g, intruso.localizacao, frozenset(pontos))
                if r.encontrado and len(r.caminho) > 1:
                    intruso.localizacao = r.caminho[1]
            else:
                saidas = frozenset(
                    no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)
                )
                r = ucs(self.g, intruso.localizacao, saidas)
                if r.encontrado and len(r.caminho) > 1:
                    intruso.localizacao = r.caminho[1]
        else:
            saidas = frozenset(no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA))
            r = ucs(self.g, intruso.localizacao, saidas)
            if r.encontrado and len(r.caminho) > 1:
                intruso.localizacao = r.caminho[1]

        no = self.g.no(intruso.localizacao)
        if no.tipo == TipoNo.PONTO_INTERESSE and no.valor > 0:
            self.bens_recolhidos += no.valor
            intruso.bens_recolhidos += no.valor
            no.valor = 0

    def _distancia(self, a: str, b: str) -> float:
        return self.g.distancia_euclidiana(a, b)

    def _detetados(self) -> list[Intruso]:
        detetados = []
        for intruso in self.intrusos:
            if intruso.capturado or intruso.escapou:
                continue
            if any(
                self._distancia(drone.localizacao, intruso.localizacao)
                <= drone.alcance_deteccao
                for drone in self.drones
            ):
                detetados.append(intruso)
        return detetados

    def _rota_a_recarga(self, drone: Drone) -> tuple[str, float] | None:
        melhor: tuple[str, float] | None = None
        for estacao in self.g.nos_do_tipo(TipoNo.RECARGA):
            if not estacao.disponivel:
                continue
            resultado = ucs(
                self.g,
                drone.localizacao,
                frozenset({estacao.id}),
            )
            if not resultado.encontrado:
                continue
            energia = sum(
                tempo_travessia(
                    self.g.custo_aresta(origem, destino) or 0.0,
                    drone.velocidade,
                )
                * drone.custo_operacional
                for origem, destino in zip(
                    resultado.caminho, resultado.caminho[1:]
                )
            )
            if melhor is None or energia < melhor[1]:
                melhor = (estacao.id, energia)
        return melhor

    def _mover_drone(self, drone: Drone) -> None:
        if drone.em_recarga:
            estacao = self.g.no(drone.localizacao)
            if estacao.tipo == TipoNo.RECARGA and estacao.disponivel:
                drone.autonomia = min(
                    drone.autonomia_maxima, drone.autonomia + 5.0
                )
                self.recargas += 1
                if drone.autonomia >= drone.autonomia_maxima:
                    drone.em_recarga = False
                return
            drone.em_recarga = False

        if drone.localizacao in {
            no.id for no in self.g.nos_do_tipo(TipoNo.RECARGA)
        }:
            estacao_atual = self.g.no(drone.localizacao)
            if (
                estacao_atual.disponivel
                and drone.autonomia < drone.autonomia_maxima
            ):
                drone.em_recarga = True
                drone.autonomia = min(
                    drone.autonomia_maxima, drone.autonomia + 5.0
                )
                self.recargas += 1
                return

        rota_recarga = self._rota_a_recarga(drone)
        if rota_recarga is not None:
            estacao, energia = rota_recarga
            if drone.autonomia <= energia + 10.0 and drone.localizacao != estacao:
                drone.destino = estacao

        if drone.autonomia <= 0 or drone.destino is None:
            return

        replanear = (
            drone.versao_topologia != self.g.versao
            or not drone.caminho
            or drone.destino not in drone.caminho
        )
        if replanear:
            r = a_estrela(
                self.g,
                drone.localizacao,
                frozenset({drone.destino}),
                h=h_bloqueios,
            )
            drone.caminho = r.caminho if r.encontrado else []
            drone.versao_topologia = self.g.versao

        if len(drone.caminho) > 1:
            passos = max(1, int(math.ceil(drone.velocidade)))
            for _ in range(passos):
                if len(drone.caminho) <= 1:
                    break
                destino = drone.caminho[1]
                custo = self.g.custo_aresta(drone.localizacao, destino)
                if custo is None:
                    drone.caminho = []
                    break
                consumo = max(
                    0.5,
                    tempo_travessia(custo, drone.velocidade)
                    * drone.custo_operacional,
                )
                if drone.autonomia < consumo:
                    drone.caminho = []
                    break
                drone.localizacao = destino
                drone.caminho.pop(0)
                drone.autonomia -= consumo
                self.distancia_percorrida += custo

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
                    self.capturas_por_perfil[intruso.perfil.value] += 1
                    evento = f"{intruso.id} intercetado por {drone.id}"
                    self.eventos_ultimo_passo.append(evento)
                    self.eventos.append(f"Passo {self.passos}: {evento}")

    def passo(self) -> bool:
        self.passos += 1
        self.eventos_ultimo_passo = []
        self._mudar_topologia()
        self._adicionar_intrusos_agendados()
        saidas = {
            no.id for no in self.g.nos_do_tipo(TipoNo.SAIDA)
        }
        intrusos_que_ja_estavam_na_saida = {
            intruso.id
            for intruso in self.intrusos
            if intruso.localizacao in saidas and not intruso.capturado
        }

        for intruso in self.intrusos:
            # Velocidade 1.5 significa 3 movimentos a cada 2 tempos.
            movimentos = int(intruso.velocidade)
            if self._rng.random() < intruso.velocidade - movimentos:
                movimentos += 1
            for _ in range(movimentos):
                self._mover_intruso(intruso)

        detetados = self._detetados()
        self.coordenador.atualizar(detetados)

        for drone in self.drones:
            self._mover_drone(drone)

        self._capturar()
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
        return self.terminou

    def executar(self, limite: int = 50) -> ResultadoSimulacao:
        for _ in range(limite):
            if self.passo():
                break

        custo = sum(
            drone.custo_operacional * self.passos
            for drone in self.drones
        )
        return ResultadoSimulacao(
            passos=self.passos,
            capturas=self.capturas,
            intrusos=len(self.intrusos),
            bens_recolhidos=self.bens_recolhidos,
            custo_operacional=custo,
            distancia_percorrida=self.distancia_percorrida,
            recargas=self.recargas,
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