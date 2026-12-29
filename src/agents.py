# agents.py: Representação dos drones e intrusos

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

class PerfilIntruso(Enum):
    RECOLHEDOR = "recolhedor"
    ESTRATEGICO = "estrategico"

@dataclass
class Drone:
    id: str
    localizacao: str
    velocidade: float = 1.0
    autonomia: float = 30.0
    autonomia_maxima: float = 30.0
    custo_operacional: float = 1.0
    alcance_deteccao: float = 6.0
    destino: str | None = None
    caminho: list[str] | None = None
    versao_topologia: int = -1
    em_recarga: bool = False

    # Indica se o drone tem energia e está disponível para mover-se.
    def pode_mover(self) -> bool:
        return not self.em_recarga and self.autonomia > 0

@dataclass
class Intruso:
    id: str
    localizacao: str
    perfil: PerfilIntruso
    velocidade: float = 1.0
    # Distância a que o intruso estratégico vê drones (0 desliga a evasão).
    alcance_visao: float = 8.0
    bens_recolhidos: int = 0
    capturado: bool = False
    escapou: bool = False
