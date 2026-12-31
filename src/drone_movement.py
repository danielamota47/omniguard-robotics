# Deteção, movimento e recarga dos drones simulados.

from .agents import Drone, Intruso
from .graph import TipoNo
from .heuristics import h_euclidiana
from .recharge import calcular_consumo, melhor_rota_a_recarga
from .search import a_estrela

ENERGIA_CARREGADA_POR_PASSO = 5.0


# Reúne os intrusos ao alcance de pelo menos um drone com energia.
def detetados(simulacao) -> list[Intruso]:
    detetados = []
    for intruso in simulacao.intrusos:
        if intruso.capturado or intruso.escapou:
            continue
        if any(
            simulacao.g.distancia_euclidiana(drone.localizacao, intruso.localizacao)
            <= drone.alcance_deteccao
            for drone in simulacao.drones
            if drone.autonomia > 0
        ):
            detetados.append(intruso)
    return detetados

# Acrescenta energia sem ultrapassar a autonomia máxima.
def carregar(simulacao, drone: Drone) -> None:
    autonomia_anterior = drone.autonomia
    drone.autonomia = min(drone.autonomia_maxima, drone.autonomia + ENERGIA_CARREGADA_POR_PASSO)
    simulacao.energia_recarregada += drone.autonomia - autonomia_anterior
    # Mantém a métrica antiga: conta cada passo em que houve carregamento.
    simulacao.recargas += 1
    if drone.autonomia >= drone.autonomia_maxima:
        drone.em_recarga = False

# Resolve primeiro a recarga e depois o movimento.
def mover_drone(simulacao, drone: Drone) -> None:
    if carregar_se_necessario(simulacao, drone):
        return
    preparar_rota_recarga(simulacao, drone)

    if drone.autonomia <= 0:
        if melhor_rota_a_recarga(simulacao.g, drone) is None:
            simulacao._drones_sem_energia.add(drone.id)
        return
    if drone.destino is None:
        return

    atualizar_caminho(simulacao, drone)
    percorrer_caminho(simulacao, drone)

def carregar_se_necessario(simulacao, drone: Drone) -> bool:
    # Continua a recarga se a estação ainda estiver disponível.
    if drone.em_recarga:
        estacao = simulacao.g.no(drone.localizacao)
        if estacao.tipo == TipoNo.RECARGA and estacao.disponivel:
            carregar(simulacao, drone)
            return True
        drone.em_recarga = False

    if drone.localizacao in {no.id for no in simulacao.g.nos_do_tipo(TipoNo.RECARGA)}:
        estacao_atual = simulacao.g.no(drone.localizacao)
        if (estacao_atual.disponivel and drone.autonomia < drone.autonomia_maxima):
            drone.em_recarga = True
            carregar(simulacao, drone)
            return True

    return False

def preparar_rota_recarga(simulacao, drone: Drone) -> None:
    # Encaminha o drone para recarga quando a reserva é baixa.
    rota_recarga = melhor_rota_a_recarga(simulacao.g, drone)
    if rota_recarga is not None:
        estacao, energia, caminho_recarga = rota_recarga
        if (
            drone.autonomia <= energia + simulacao.reserva_autonomia
            and drone.localizacao != estacao
        ):
            drone.destino = estacao
            drone.caminho = caminho_recarga
            drone.versao_topologia = simulacao.g.versao

def atualizar_caminho(simulacao, drone: Drone) -> None:
    # Recalcula o caminho se o mapa ou o destino tiver mudado.
    replanear = (
        drone.versao_topologia != simulacao.g.versao
        or not drone.caminho
        or drone.caminho[0] != drone.localizacao
        or drone.caminho[-1] != drone.destino
    )
    if replanear:
        r = a_estrela(simulacao.g, drone.localizacao, frozenset({drone.destino}), h=h_euclidiana)
        drone.caminho = r.caminho if r.encontrado else []
        drone.versao_topologia = simulacao.g.versao

def percorrer_caminho(simulacao, drone: Drone) -> None:
    # Percorre os próximos nós enquanto houver autonomia.
    if drone.caminho and len(drone.caminho) > 1:
        movimentos = int(drone.velocidade)
        if simulacao._rng_drones.random() < drone.velocidade - movimentos:
            movimentos += 1
        for _ in range(movimentos):
            if len(drone.caminho) <= 1:
                break
            destino = drone.caminho[1]
            custo = simulacao.g.custo_aresta(drone.localizacao, destino)
            if custo is None:
                drone.caminho = []
                break
            consumo = calcular_consumo(custo, drone)
            if drone.autonomia < consumo:
                if melhor_rota_a_recarga(simulacao.g, drone) is None:
                    simulacao._drones_sem_energia.add(drone.id)
                drone.caminho = []
                break
            drone.localizacao = destino
            drone.caminho.pop(0)
            drone.autonomia -= consumo
            simulacao.energia_consumida += consumo
            simulacao.distancia_percorrida += custo
            # O custo por unidade de distância distingue percursos e drones.
            simulacao.custo_operacional += custo * drone.custo_operacional
            simulacao._capturar()

