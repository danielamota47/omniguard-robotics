# Escolhe movimentos e recolhe bens dos intrusos simulados.

from .agents import Intruso, PerfilIntruso
from .evasion import proximo_no_de_fuga
from .graph import TipoNo
from .search import ucs


# Move o intruso e recolhe os bens do nó de chegada.
def mover_intruso(simulacao, intruso: Intruso) -> None:
    if intruso.capturado or intruso.escapou:
        return

    if intruso.perfil == PerfilIntruso.RECOLHEDOR:
        pontos = [no.id for no in simulacao.g.nos_do_tipo(TipoNo.PONTO_INTERESSE) if no.valor > 0]
        if simulacao.evasao:
            objetivos = frozenset(pontos) or frozenset(
                no.id for no in simulacao.g.nos_do_tipo(TipoNo.SAIDA)
            )
            intruso.localizacao = proximo_no_de_fuga(
                simulacao.g, intruso.localizacao, objetivos,
                [drone.localizacao for drone in simulacao.drones],
                intruso.alcance_visao,
            )
        elif pontos:
            r = ucs(simulacao.g, intruso.localizacao, frozenset(pontos))
            if r.encontrado and len(r.caminho) > 1:
                intruso.localizacao = r.caminho[1]
        else:
            saidas = frozenset(no.id for no in simulacao.g.nos_do_tipo(TipoNo.SAIDA))
            r = ucs(simulacao.g, intruso.localizacao, saidas)
            if r.encontrado and len(r.caminho) > 1:
                intruso.localizacao = r.caminho[1]
    else:
        saidas = frozenset(no.id for no in simulacao.g.nos_do_tipo(TipoNo.SAIDA))
        intruso.localizacao = proximo_no_de_fuga(
            simulacao.g,
            intruso.localizacao,
            saidas,
            [drone.localizacao for drone in simulacao.drones],
            intruso.alcance_visao if simulacao.evasao else 0.0,
        )

    no = simulacao.g.no(intruso.localizacao)
    if no.tipo == TipoNo.PONTO_INTERESSE and no.valor > 0:
        simulacao.bens_recolhidos += no.valor
        intruso.bens_recolhidos += no.valor
        no.valor = 0

