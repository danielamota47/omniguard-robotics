"""Interface gráfica Tkinter para visualizar a simulação de interceção."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

try:
    from .agents import PerfilIntruso
    from .graph import TipoNo
    from .simulation import Simulacao
except ImportError:
    from agents import PerfilIntruso
    from graph import TipoNo
    from simulation import Simulacao


class InterfaceSimulacao:
    MARGEM = 55
    CORES_NOS = {
        TipoNo.CORREDOR: "#e8edf2",
        TipoNo.PORTA: "#f6c85f",
        TipoNo.BARREIRA: "#f28e8e",
        TipoNo.PONTO_INTERESSE: "#b9e3b1",
        TipoNo.RECARGA: "#9bd3e8",
        TipoNo.SAIDA: "#c5b4e3",
    }

    def __init__(self, raiz: tk.Tk) -> None:
        self.raiz = raiz
        self.raiz.title("OmniGuard Robotics — Simulação")
        self.raiz.minsize(850, 560)
        self.cenario = tk.StringVar(value="complexo")
        self.simulacao = Simulacao(cenario=self.cenario.get())
        self._after_id: str | None = None
        self._executando = False

        self._criar_layout()
        self._desenhar_mapa()
        self._atualizar_estado()
        self.raiz.protocol("WM_DELETE_WINDOW", self._fechar)

    def _criar_layout(self) -> None:
        content = ttk.Frame(self.raiz, padding=12)
        content.pack(fill=tk.BOTH, expand=True)
        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=2)
        content.rowconfigure(0, weight=1)

        mapa_frame = ttk.LabelFrame(content, text="Mapa do edifício", padding=8)
        mapa_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        mapa_frame.rowconfigure(0, weight=1)
        mapa_frame.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(
            mapa_frame,
            background="white",
            highlightthickness=0,
            width=600,
            height=440,
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda _event: self._desenhar_mapa())

        painel = ttk.Frame(content)
        painel.grid(row=0, column=1, sticky="nsew")
        painel.columnconfigure(0, weight=1)

        cabecalho = ttk.Frame(painel)
        cabecalho.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        cabecalho.columnconfigure(1, weight=1)
        ttk.Label(cabecalho, text="Cenário", font=("", 12, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        seletor = ttk.Combobox(
            cabecalho,
            textvariable=self.cenario,
            values=("complexo", "classico"),
            state="readonly",
            width=12,
        )
        seletor.grid(row=0, column=1, sticky="ew")
        seletor.bind("<<ComboboxSelected>>", lambda _event: self._reiniciar())

        botoes = ttk.Frame(painel)
        botoes.grid(row=1, column=0, sticky="ew")
        ttk.Button(botoes, text="Avançar 1 passo", command=self._passo).pack(
            fill=tk.X, pady=2
        )
        self.botao_auto = ttk.Button(
            botoes, text="Iniciar automático", command=self._alternar_auto
        )
        self.botao_auto.pack(fill=tk.X, pady=2)
        ttk.Button(botoes, text="Reiniciar", command=self._reiniciar).pack(
            fill=tk.X, pady=2
        )

        ttk.Label(painel, text="Intervalo da animação").grid(
            row=2, column=0, sticky="w", pady=(12, 0)
        )
        self.intervalo = tk.IntVar(value=700)
        ttk.Scale(
            painel,
            from_=150,
            to=1500,
            variable=self.intervalo,
            orient=tk.HORIZONTAL,
        ).grid(row=3, column=0, sticky="ew")

        ttk.Label(painel, text="Estado", font=("", 12, "bold")).grid(
            row=4, column=0, sticky="w", pady=(14, 5)
        )
        self.estado = tk.StringVar()
        ttk.Label(
            painel,
            textvariable=self.estado,
            justify=tk.LEFT,
            wraplength=310,
        ).grid(row=5, column=0, sticky="ew")

        ttk.Label(painel, text="Agentes", font=("", 12, "bold")).grid(
            row=6, column=0, sticky="w", pady=(14, 5)
        )
        self.agentes = tk.StringVar()
        ttk.Label(
            painel,
            textvariable=self.agentes,
            justify=tk.LEFT,
            wraplength=310,
        ).grid(row=7, column=0, sticky="ew")

        ttk.Label(painel, text="Legenda", font=("", 12, "bold")).grid(
            row=8, column=0, sticky="w", pady=(14, 5)
        )
        ttk.Label(
            painel,
            text="● Drone   ● Intruso\n"
            "Círculo: corredor   D: porta   B: barreira\n"
            "★: bens   R: recarga   S: saída\n"
            "Porta/barreira vermelha: fechada",
            justify=tk.LEFT,
        ).grid(row=9, column=0, sticky="w")

        self.mensagem = tk.StringVar(value="Pronto. Avança um passo ou inicia.")
        ttk.Label(
            self.raiz,
            textvariable=self.mensagem,
            relief=tk.SUNKEN,
            anchor=tk.W,
            padding=(8, 4),
        ).pack(fill=tk.X, side=tk.BOTTOM)

    def _coordenadas(self) -> dict[str, tuple[float, float]]:
        nos = self.simulacao.g.nos()
        largura = max(self.canvas.winfo_width(), 400)
        altura = max(self.canvas.winfo_height(), 300)
        xs = [no.posicao[0] for no in nos]
        ys = [no.posicao[1] for no in nos]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        area_w = max(1, largura - 2 * self.MARGEM)
        area_h = max(1, altura - 2 * self.MARGEM)
        escala_x = area_w / max(1, max_x - min_x)
        escala_y = area_h / max(1, max_y - min_y)
        escala = min(escala_x, escala_y)
        desenho_w = (max_x - min_x) * escala
        desenho_h = (max_y - min_y) * escala
        inicio_x = (largura - desenho_w) / 2
        inicio_y = (altura - desenho_h) / 2
        return {
            no.id: (
                inicio_x + (no.posicao[0] - min_x) * escala,
                altura - inicio_y - (no.posicao[1] - min_y) * escala,
            )
            for no in nos
        }

    def _desenhar_mapa(self) -> None:
        if not hasattr(self, "canvas"):
            return
        self.canvas.delete("all")
        g = self.simulacao.g
        coords = self._coordenadas()

        # Cada corredor é desenhado apenas uma vez, usando custo_aresta para
        # que as arestas ligadas a uma porta/barreira fechada também apareçam.
        for origem, destino, custo in g.arestas():
            x1, y1 = coords[origem]
            x2, y2 = coords[destino]
            fechado = not g.transitavel(origem) or not g.transitavel(destino)
            cor = "#d9534f" if fechado else "#8b98a5"
            estilo = (5, 3) if fechado else ()
            self.canvas.create_line(
                x1, y1, x2, y2, fill=cor, width=3, dash=estilo
            )
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2 - 9,
                text=f"{custo:g}",
                fill="#5c6770",
                font=("", 8),
            )

        for no in g.nos():
            x, y = coords[no.id]
            fechado = no.tipo in {TipoNo.PORTA, TipoNo.BARREIRA} and not no.aberto
            preenchimento = "#e76f51" if fechado else self.CORES_NOS[no.tipo]
            raio = 18 if no.tipo != TipoNo.CORREDOR else 15
            self.canvas.create_oval(
                x - raio,
                y - raio,
                x + raio,
                y + raio,
                fill=preenchimento,
                outline="#34495e",
                width=2,
            )
            rotulos = {
                TipoNo.PORTA: "D",
                TipoNo.BARREIRA: "B",
                TipoNo.PONTO_INTERESSE: "★",
                TipoNo.RECARGA: "R",
                TipoNo.SAIDA: "S",
            }
            simbolo = rotulos.get(no.tipo, "")
            if no.tipo == TipoNo.RECARGA and not no.disponivel:
                simbolo = "R×"
            self.canvas.create_text(
                x, y, text=simbolo, font=("", 10, "bold"), fill="#263238"
            )
            descricao = no.id
            if no.tipo == TipoNo.PONTO_INTERESSE and no.valor > 0:
                descricao += f"  bens:{no.valor}"
            if fechado:
                descricao += " fechada"
            self.canvas.create_text(
                x, y + raio + 11, text=descricao, font=("", 8), fill="#263238"
            )

        ocupacoes: dict[str, list[tuple[str, str]]] = {}
        for drone in self.simulacao.drones:
            ocupacoes.setdefault(drone.localizacao, []).append(
                (drone.id, "#1677c8")
            )
        for intruso in self.simulacao.intrusos:
            if not intruso.capturado:
                ocupacoes.setdefault(intruso.localizacao, []).append(
                    (intruso.id, "#c0392b")
                )

        for no_id, agentes in ocupacoes.items():
            x, y = coords[no_id]
            for indice, (agente_id, cor) in enumerate(agentes):
                deslocamento = (indice - (len(agentes) - 1) / 2) * 24
                cy = y - 28
                cx = x + deslocamento
                self.canvas.create_oval(
                    cx - 10, cy - 10, cx + 10, cy + 10, fill=cor, outline="white"
                )
                self.canvas.create_text(
                    cx, cy, text=agente_id, fill="white", font=("", 7, "bold")
                )

    def _atualizar_estado(self) -> None:
        s = self.simulacao
        resultado = (
            f"Passo: {s.passos}\n"
            f"Capturas: {s.capturas}/{len(s.intrusos)}\n"
            f"Fugas: {s.fugas}\n"
            f"Bens recolhidos: {s.bens_recolhidos}\n"
            f"Distância percorrida: {s.distancia_percorrida:.1f}\n"
            f"Recargas: {s.recargas}\n"
            f"Topologia: versão {s.g.versao}"
        )
        self.estado.set(resultado)
        linhas = []
        for drone in s.drones:
            destino = drone.destino or "—"
            linhas.append(
                f"{drone.id}: {drone.localizacao} → {destino}; "
                f"autonomia {drone.autonomia:.1f}/{drone.autonomia_maxima:.1f}"
            )
        for intruso in s.intrusos:
            if intruso.perfil == PerfilIntruso.RECOLHEDOR:
                perfil = "coletor"
            else:
                perfil = "estratégico"
            if intruso.capturado:
                situacao = "capturado"
            elif intruso.escapou:
                situacao = "fugiu"
            else:
                situacao = intruso.localizacao
            linhas.append(f"{intruso.id} ({perfil}): {situacao}")
        self.agentes.set("\n".join(linhas))

    def _passo(self) -> None:
        if self.simulacao.terminou:
            self.mensagem.set("Missão concluída. Reinicia para repetir.")
            return
        terminou = self.simulacao.passo()
        self._desenhar_mapa()
        self._atualizar_estado()
        descricao = (
            f"Passo {self.simulacao.passos}."
            if not terminou
            else "Missão concluída."
        )
        eventos = self.simulacao.eventos_ultimo_passo
        if eventos:
            descricao += " " + " | ".join(eventos)
        self.mensagem.set(descricao)
        if terminou:
            self._parar_auto()

    def _alternar_auto(self) -> None:
        if self._executando:
            self._parar_auto()
            return
        self._executando = True
        self.botao_auto.configure(text="Parar")
        self._executar_proximo()

    def _executar_proximo(self) -> None:
        if not self._executando:
            return
        if self.simulacao.terminou:
            self._parar_auto()
            return
        self._passo()
        if self._executando:
            intervalo = max(100, int(self.intervalo.get()))
            self._after_id = self.raiz.after(intervalo, self._executar_proximo)

    def _parar_auto(self) -> None:
        self._executando = False
        self.botao_auto.configure(text="Iniciar automático")
        if self._after_id is not None:
            self.raiz.after_cancel(self._after_id)
            self._after_id = None

    def _reiniciar(self) -> None:
        self._parar_auto()
        self.simulacao = Simulacao(cenario=self.cenario.get())
        self._desenhar_mapa()
        self._atualizar_estado()
        self.mensagem.set("Simulação reiniciada.")

    def _fechar(self) -> None:
        self._parar_auto()
        self.raiz.destroy()


def main() -> None:
    try:
        raiz = tk.Tk()
    except tk.TclError as erro:
        raise RuntimeError(
            "Não foi possível abrir a interface gráfica. "
            "Confirma que o Python tem suporte a Tkinter e que existe um "
            "ambiente de desktop disponível."
        ) from erro
    InterfaceSimulacao(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
