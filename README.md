# Gerador de masmorras: BSP e Digger

Geradores de masmorras 2D em grade (BSP e agente escavador "cego"), métricas de
conectividade e de estrutura, experimentos comparativos e um demonstrador na
Godot Engine.

## Requisitos

| Uso | Necessário | Versão dos resultados |
|---|---|---|
| Geradores, métricas, experimentos, `gerar_mapa.py` | Python 3.10 ou mais novo, só biblioteca padrão | Python 3.14.10 |
| Análise estatística, gráficos e conferências externas | `requirements-analise.txt` (NumPy, SciPy, Matplotlib, NetworkX) | versões fixadas no arquivo |
| Demonstrador | Godot Engine 4.x com Python no PATH | Godot 4.7.2 |

Os mesmos mapas só são garantidos com a mesma versão do Python, porque a
documentação do módulo `random` não garante a mesma sequência entre versões.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-analise.txt
```

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `masmorras/` | grade, BSP, Digger, métricas (`VERSAO_METRICAS`) e exportação em JSON |
| `experimentos/` | experimento estrutural, ensaio de desempenho, piloto de sensibilidade, visualização e exportação |
| `analise/` | análises estatísticas e gráficos |
| `testes/` | testes automáticos, incluindo casos de validade das métricas |
| `godot/` | projeto Godot (carregador, interface, testes e medição de latência) |
| `resultados/original/` | dados da primeira execução (13/11/2026, tag `experimento-original`) |
| `resultados/revisado/` | dados da execução revisada (24/11/2026, tag `experimento-revisado`) |

As tags podem ser movidas; os commits completos são:

| Versão | Commit |
|---|---|
| `experimento-original` (código e dados publicados da primeira execução, que não gravava o commit do código) | `02d42ac64d14db330cbc1fa1255fb53ecd2f9b42` |
| Código executado na execução revisada (gravado em `*_ambiente.json`) | `802c2f8c8d572888f6c86b3fa763af2103b548c0` |
| `experimento-revisado` (dados, análise e instruções da execução revisada) | `d8e3e17d8eb82217ff28a739a52705727134fd20` |
| `tcc1-banca` (piloto reanalisado com reamostragem pareada, sobre os mesmos mapas) | o commit desta tag |

## Teste rápido (cerca de 1 minuto)

```bash
.venv/bin/python -m unittest discover -s testes -t .      # 37 testes, OK
.venv/bin/python -m experimentos.visualizar --algoritmo bsp --largura 40 --altura 30 --semente 5
.venv/bin/python -m experimentos.executar --sementes 20 --saida /tmp/teste/metricas.csv
.venv/bin/python -m analise.analisar --entrada /tmp/teste/metricas.csv
```

Sem as dependências da análise, os testes de conferência externa são pulados
(`OK (skipped=5)`).

## Reprodução completa

Cada etapa lê os arquivos da anterior; a análise e os gráficos podem ser
refeitos sem gerar os mapas de novo. Tempos medidos em um Intel Core
i5-12450H; a etapa 1 é a mais longa porque as distâncias entre as regiões de
sala do BSP na grade de 160 × 90 exigem uma busca por região.

| Etapa | Comando | Tempo | Saída | Conferência |
|---|---|---|---|---|
| 1. Experimento estrutural | `python -m experimentos.executar` | ~9 min | `resultados/revisado/metricas.csv` | 6.001 linhas (cabeçalho + 6 × 1.000) |
| 2. Ensaio de desempenho | `python -m experimentos.desempenho` | ~3,5 min | `desempenho.csv` | 5.001 linhas (5 sessões × 5 grades × 2 × 100) |
| 3. Piloto de sensibilidade | `python -m experimentos.sensibilidade` | ~1 min | `sensibilidade.csv` | 2.001 linhas (10 configurações × 200) |
| 4. Latência na Godot | `godot --headless --path godot --script res://ferramentas/medir_latencia.gd` | ~20 s | `latencia_godot.csv` | 181 linhas (6 combinações × 30) |
| 5. Análises | `python -m analise.analisar`, `python -m analise.desempenho`, `python -m analise.sensibilidade`, `python -m analise.latencia` | ~1 min | `resumo.csv`, `estabilidade.csv`, `regiao_unica.json`, `desempenho_resumo.csv`, `sensibilidade_resumo.csv`, `latencia_resumo.csv` | a análise recusa arquivos com colunas ou mapas faltando |
| 6. Gráficos | `python -m analise.graficos` | ~1 min | `figuras/` | — |

Cada experimento grava um `*_ambiente.json` com data, máquina, versão do
Python, commit do código, versão das métricas, parâmetros e sementes. Para
conferir os dados publicados sem regenerar nada, rode a etapa 5 e verifique
que `git status` continua limpo. O ensaio de desempenho deve rodar com a
máquina sem outras tarefas pesadas; os tempos variam entre máquinas.

## Demonstrador na Godot

```bash
godot --path godot                                                       # ferramenta
godot --headless --path godot --script res://testes/teste_carregador.gd  # 15 verificações
```

A Godot chama `gerar_mapa.py` como processo externo (sem travar a interface,
com tempo limite configurável) e lê o JSON gerado. Se o Python não estiver no
PATH, indique o executável em `comando_python` no nó `Masmorra`.

## Licença

Código sob a licença MIT (arquivo `LICENSE`). O demonstrador não usa recursos
visuais de terceiros: os tiles são gerados em código.
