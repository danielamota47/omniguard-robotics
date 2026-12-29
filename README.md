## Começar

Executa os comandos na pasta do projeto, com Python 3.10. A interface necessita de Tkinter.

```powershell
python -m src.interface
python -m src.experiments --mode search
python -m src.experiments --mode simulation --runs 30 --summary-output results/resumo.csv
```

Na interface, escolhe o cenário e usa «Avançar 1 passo» para observar a sequência. As experiências escrevem os CSV em `results` por omissão. Usa `python -m src.experiments --help` para consultar as opções.

## Ler o código

1. `src/graph.py` define os nós, as arestas e os estados transitáveis. `src/mapas.py` contém os mapas.
2. `src/agents.py` representa os agentes e `src/cenarios.py` prepara as posições e entradas.
3. `src/simulation.py` apresenta o ciclo principal em `passo`. `src/eventos.py` aplica as alterações agendadas.
4. `src/movimento_intrusos.py` escolhe movimentos e recolhe bens. `src/evasion.py` calcula a rota com penalizações de proximidade.
5. `src/coordinator.py` distribui os objetivos. `src/movimento_drones.py` trata da deteção, movimento e recarga, com apoio de `src/recharge.py`.
6. `src/search.py` contém DFS, BFS, UCS, Greedy e A*. `src/heuristics.py` reúne todas as heurísticas, incluindo a de zonas.
7. `src/experiments.py` recebe as opções da linha de comandos. `src/comparacao_procura.py` executa a comparação de procura e `src/relatorio_csv.py` escreve e resume os resultados.

## Elementos do grupo

- Guilherme Belchior Alves — a111418
- Daniela Filipa Costa Mota — a110636
- Diogo Alves da Silva — número de aluno
