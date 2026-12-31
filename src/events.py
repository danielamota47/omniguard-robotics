# Aplica os eventos agendados e preserva rotas abertas.

from .graph import TipoNo

# Alterações previstas em cada passo. B2 só se aplica quando existe no mapa.
# O clássico é mais curto, por isso os eventos são mais frequentes.
ALTERACOES_TOPOLOGIA = {
    "classico": {
        2: {"P1": False},
        4: {"P1": True, "B1": False},
        6: {"B1": True},
        8: {"P1": False},
        10: {"P1": True},
    },
    "complexo": {
        4: {"P1": False},
        8: {"P1": True, "B1": False},
        12: {"B1": True},
        16: {"P1": False, "B2": True},
        20: {"P1": True, "B2": False},
    },
}
ALTERACOES_RECARGA = {
    "classico": {3: [("R1", False)], 7: [("R1", True)]},
    "complexo": {8: [("R1", False)], 10: [("R2", False)], 12: [("R1", True)], 15: [("R2", True)]},
}

def mudar_topologia(simulacao) -> None:
    # Consulta as alterações previstas para este passo.
    alteracoes = ALTERACOES_TOPOLOGIA[simulacao.cenario].get(simulacao.passos, {})
    if alteracoes:
        aplicar_alteracoes_topologia(simulacao, alteracoes)
    atualizar_estacoes_recarga(simulacao)

def aplicar_alteracoes_topologia(simulacao, alteracoes: dict[str, bool]) -> None:
    # Guarda o estado anterior para poder desfazer a alteração.
    saidas = {n.id for n in simulacao.g.nos_do_tipo(TipoNo.SAIDA)}
    anteriores = {no_id: simulacao.g.no(no_id).aberto for no_id in alteracoes}
    mudou = False
    for no_id, estado in alteracoes.items():
        no = simulacao.g.no(no_id)
        if no.aberto != estado:
            no.aberto = estado
            mudou = True

    # Verifica se continua a existir uma rota para uma saída.
    posicoes = {drone.localizacao for drone in simulacao.drones}
    posicoes.update(
        intruso.localizacao
        for intruso in simulacao.intrusos
        if not intruso.capturado and not intruso.escapou
    )
    rotas_validas = all(simulacao.g.existe_rota(posicao, saidas) for posicao in posicoes)
    if mudou and not rotas_validas:
        for no_id, estado in anteriores.items():
            simulacao.g.no(no_id).aberto = estado
    elif mudou:
        # Atualiza a versão do mapa e regista o evento.
        simulacao.g.versao += 1
        fechadas = [no_id for no_id, estado in alteracoes.items() if not estado]
        abertas = [no_id for no_id, estado in alteracoes.items() if estado]
        descricao = []
        if fechadas:
            descricao.append("fechou " + ", ".join(fechadas))
        if abertas:
            descricao.append("abriu " + ", ".join(abertas))
        evento = "Portas/barreiras: " + "; ".join(descricao)
        simulacao.eventos_ultimo_passo.append(evento)
        simulacao.eventos.append(f"Passo {simulacao.passos}: {evento}")

def atualizar_estacoes_recarga(simulacao) -> None:
    # Atualiza a disponibilidade das estações de recarga.
    alteracoes = ALTERACOES_RECARGA[simulacao.cenario].get(simulacao.passos, [])
    for estacao, disponivel in alteracoes:
        simulacao.g.definir_recarga_disponivel(estacao, disponivel)
        estado = "novamente disponível" if disponivel else "indisponível"
        evento = f"Estação {estacao} {estado}"
        simulacao.eventos_ultimo_passo.append(evento)
        simulacao.eventos.append(f"Passo {simulacao.passos}: {evento}")

def adicionar_intrusos_agendados(simulacao) -> None:
    for intruso in simulacao._novos_intrusos.pop(simulacao.passos, []):
        #um intruso não pode entrar num nó onde já está um drone
        ocupados = {drone.localizacao for drone in simulacao.drones}
        if intruso.localizacao in ocupados:
            livres = [
                no.id for no in simulacao.g.nos_do_tipo(TipoNo.CORREDOR)
                if no.id not in ocupados
            ]
            intruso.localizacao = max(livres, key=lambda no_id: min(
                simulacao.g.distancia_euclidiana(no_id, posicao) for posicao in ocupados
            ))
        simulacao.intrusos.append(intruso)
        simulacao._passos_entrada[intruso.id] = simulacao.passos
        simulacao.eventos_ultimo_passo.append(
            f"Novo intruso: {intruso.id} entrou em {intruso.localizacao}"
        )
        simulacao.eventos.append(
            f"Passo {simulacao.passos}: entrou {intruso.id} em {intruso.localizacao}"
        )

