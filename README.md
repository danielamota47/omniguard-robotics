## Começar

Executa os comandos na pasta principal do projeto. É necessário Python 3.10 ou superior. A interface gráfica necessita de Tkinter; se o módulo não estiver instalado, em Ubuntu ou Debian instala-o com `sudo apt install python3-tk`.

```bash
python3 --version
python3 -m src.interface
```

Na interface, escolhe o cenário e usa «Avançar 1 passo» para observar a sequência.

Para correr a comparação das heurísticas e gerar o CSV:

```bash
python3 -m src.experiments.experiments --mode search
```

Para executar 30 sementes por configuração e guardar os resultados e um resumo:

```bash
python3 -m src.experiments.experiments \
  --mode simulation \
  --runs 30 \
  --summary-output results/summary.csv
```

Os resultados são escritos na pasta `results/`. Usa `python3 -m src.experiments.experiments --help` para consultar as opções disponíveis.

## Ler o código

1. `src/graph.py` define os nós, as arestas e os estados transitáveis. `src/maps.py` contém os mapas.
2. `src/agents.py` representa os agentes e `src/scenarios.py` prepara as posições e entradas.
3. `src/simulation.py` apresenta o ciclo principal em `passo`. `src/events.py` aplica as alterações agendadas.
4. `src/intruder_movement.py` escolhe movimentos e recolhe bens. `src/evasion.py` calcula a rota com penalizações de proximidade.
5. `src/coordinator.py` distribui os objetivos. `src/drone_movement.py` trata da deteção, movimento e recarga, com apoio de `src/recharge.py`.
6. `src/search.py` contém DFS, BFS, UCS, Greedy e A*. `src/heuristics.py` reúne todas as heurísticas, incluindo a de zonas.
7. `src/experiments/experiments.py` recebe as opções da linha de comandos. `src/experiments/search_comparison.py` executa a comparação de procura e `src/experiments/csv_report.py` escreve e resume os resultados.

## Elementos do grupo

- Guilherme Belchior Alves — a111418
- Daniela Filipa Costa Mota — a110636
- Diogo Alves da Silva — a
