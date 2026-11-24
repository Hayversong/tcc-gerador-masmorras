"""Gera as figuras do TCC em figuras/ (PNG 300 dpi e PDF vetorial).

Ilustrações (não dependem do experimento):
  fig01_representacao_grade   grade 0/1 e o mapa correspondente
  fig02_bsp_particoes_arvore  partições do BSP e a árvore binária
  fig03_bsp_etapas            partições -> salas -> corredores
  fig04_digger_etapas         digger com 10%, 20% e 35% de piso
  fig05_exemplos_mapas        BSP e Digger nos três tamanhos de grade
  fig12_visao_geral           módulos da solução e fluxo de dados

Resultados (lêem resultados/revisado/):
  fig06_tempo                 ensaio de desempenho (grades 16:9)
  fig07_topologia             métricas do grafo agregado
  fig08_estrutura             estrutura de salas e corredores
  fig13_grafo_agregado        mapas com o grafo agregado sobreposto
  fig14_sensibilidade         piloto de sensibilidade a parâmetros
  fig15_faixa_expressiva      faixa expressiva das configurações do piloto
  fig16_estabilidade          medianas com amostras crescentes
  fig17_casos_validade        casos construídos à mão para validar as métricas

Uso (requer matplotlib; ver requirements-analise.txt):
    python -m analise.graficos
"""
from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from masmorras.bsp import No, ParametrosBSP, _dividir, gerar_bsp  # noqa: E402
from masmorras.digger import ParametrosDigger, gerar_digger  # noqa: E402

PASTA = Path("figuras")
REVISADO = Path("resultados/revisado")
RESULTADOS = REVISADO / "metricas.csv"
GRADES = ((40, 30), (80, 45), (160, 90))
SEMENTE_EXEMPLO = 7

# cores: categóricas validadas (daltonismo e contraste) sobre fundo branco
COR = {"bsp": "#2a78d6", "digger": "#eb6834"}
NOME = {"bsp": "BSP", "digger": "Digger"}
PAREDE, PISO = "#2b2b33", "#ece6d6"
MAPA_CORES = ListedColormap([PAREDE, PISO])
TINTA, TINTA_2, GRADE_EIXO = "#1f1f1f", "#5c5c5c", "#d9d9d9"

plt.rcParams.update({
    "font.family": "Liberation Sans",
    "font.size": 9,
    "axes.edgecolor": GRADE_EIXO,
    "axes.labelcolor": TINTA,
    "axes.titlesize": 9.5,
    "axes.titleweight": "bold",
    "xtick.color": TINTA_2,
    "ytick.color": TINTA_2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.facecolor": "white",
})


def virgula(fmt: str = "{:g}"):
    """Formatador de eixo com vírgula decimal (padrão brasileiro)."""
    return FuncFormatter(lambda v, _: fmt.format(v).replace(".", ","))


def salvar(fig, nome: str) -> None:
    PASTA.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(PASTA / f"{nome}.{ext}")
    plt.close(fig)
    print("  ", nome)


def matriz(grade) -> list[list[int]]:
    return [[grade.obter(x, y) for x in range(grade.largura)] for y in range(grade.altura)]


def desenhar_mapa(ax, grade, titulo: str | None = None) -> None:
    ax.imshow(matriz(grade), cmap=MAPA_CORES, vmin=0, vmax=1, interpolation="nearest")
    ax.set_xticks([])
    ax.set_yticks([])
    for lado in ax.spines.values():
        lado.set_visible(False)
    if titulo:
        ax.set_title(titulo, loc="left")


def folhas(no: No) -> list[No]:
    return [no] if no.folha else folhas(no.esquerda) + folhas(no.direita)


def arvore_bsp(largura: int, altura: int, semente: int, p: ParametrosBSP | None = None) -> No:
    """Refaz a fase de partição de gerar_bsp com a mesma semente (mesma sequência
    aleatória), obtendo exatamente as partições usadas no mapa final."""
    p = p or ParametrosBSP()
    raiz = No(1, 1, largura - 2, altura - 2)
    _dividir(raiz, random.Random(semente), p)
    return raiz


def contorno_particoes(ax, raiz: No, cor: str = COR["bsp"]) -> None:
    for f in folhas(raiz):
        ax.add_patch(Rectangle((f.x - 0.5, f.y - 0.5), f.largura, f.altura,
                               fill=False, edgecolor=cor, linewidth=1.2))


# ------------------------------------------------------------------ ilustrações
def fig01_representacao_grade() -> None:
    p = ParametrosBSP(folha_minima=6)
    g = gerar_bsp(20, 12, 3, p)
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 2.3))
    a.imshow(matriz(g), cmap=ListedColormap(["#f4f4f4", PISO]), vmin=0, vmax=1)
    for y in range(g.altura):
        for x in range(g.largura):
            a.text(x, y, str(g.obter(x, y)), ha="center", va="center", fontsize=6,
                   color=TINTA if g.obter(x, y) else "#9a9a9a",
                   fontweight="bold" if g.obter(x, y) else "normal")
    a.set_xticks([])
    a.set_yticks([])
    a.set_title("(a) Matriz: 0 = parede, 1 = piso", loc="left")
    desenhar_mapa(b, g, "(b) Mapa correspondente (1 célula = 1 tile)")
    salvar(fig, "fig01_representacao_grade")


def _layout_arvore(no: No, prof: int, pos: dict, contador: list) -> float:
    if no.folha:
        x = contador[0]
        contador[0] += 1
    else:
        x = (_layout_arvore(no.esquerda, prof + 1, pos, contador)
             + _layout_arvore(no.direita, prof + 1, pos, contador)) / 2
    pos[id(no)] = (x, -prof)
    return x


def fig02_bsp_particoes_arvore() -> None:
    raiz = arvore_bsp(40, 30, SEMENTE_EXEMPLO)
    rotulos, letras = {}, iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")

    def rotular(no):  # pré-ordem: A é a raiz, como em Shaker et al. (2016)
        rotulos[id(no)] = next(letras)
        if not no.folha:
            rotular(no.esquerda)
            rotular(no.direita)
    rotular(raiz)

    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 2.8), gridspec_kw={"width_ratios": [1, 1.15]})
    a.imshow([[0] * 40 for _ in range(30)], cmap=ListedColormap([PISO]))
    contorno_particoes(a, raiz)
    for f in folhas(raiz):
        a.text(f.x + f.largura / 2 - 0.5, f.y + f.altura / 2 - 0.5, rotulos[id(f)],
               ha="center", va="center", fontsize=8, color=TINTA)
    a.set_xticks([])
    a.set_yticks([])
    a.set_title("(a) Partições (folhas da árvore)", loc="left")

    pos = {}
    _layout_arvore(raiz, 0, pos, [0])

    def ligar(no):
        if no.folha:
            return
        for filho in (no.esquerda, no.direita):
            (x1, y1), (x2, y2) = pos[id(no)], pos[id(filho)]
            b.plot([x1, x2], [y1, y2], color=GRADE_EIXO, linewidth=1.2, zorder=1)
            ligar(filho)
    ligar(raiz)

    def nos(no):
        yield no
        if not no.folha:
            yield from nos(no.esquerda)
            yield from nos(no.direita)
    for no in nos(raiz):
        x, y = pos[id(no)]
        b.scatter([x], [y], s=150, zorder=2, color=COR["bsp"] if no.folha else "white",
                  edgecolors=COR["bsp"], linewidths=1.2)
        b.text(x, y, rotulos[id(no)], ha="center", va="center", fontsize=7, zorder=3,
               color="white" if no.folha else TINTA)
    b.axis("off")
    b.set_title("(b) Árvore BSP (folhas preenchidas)", loc="left")
    salvar(fig, "fig02_bsp_particoes_arvore")


def fig03_bsp_etapas() -> None:
    largura, altura = 80, 45
    raiz = arvore_bsp(largura, altura, SEMENTE_EXEMPLO)
    final = gerar_bsp(largura, altura, SEMENTE_EXEMPLO)

    fig, eixos = plt.subplots(1, 3, figsize=(6.3, 1.45))
    vazio = [[0] * largura for _ in range(altura)]
    eixos[0].imshow(vazio, cmap=MAPA_CORES, vmin=0, vmax=1)
    contorno_particoes(eixos[0], raiz, cor="#86b6ef")
    so_salas = [[0] * largura for _ in range(altura)]
    for s in final.salas:
        for x, y in s.celulas():
            so_salas[y][x] = 1
    eixos[1].imshow(so_salas, cmap=MAPA_CORES, vmin=0, vmax=1)
    contorno_particoes(eixos[1], raiz, cor="#86b6ef")
    eixos[2].imshow(matriz(final), cmap=MAPA_CORES, vmin=0, vmax=1)
    for ax, t in zip(eixos, ("(a) Partição recursiva", "(b) Uma sala por folha", "(c) Corredores entre irmãos")):
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(t, loc="left", fontsize=8.5)
        for lado in ax.spines.values():
            lado.set_visible(False)
    salvar(fig, "fig03_bsp_etapas")


def fig04_digger_etapas() -> None:
    largura, altura = 80, 45
    fig, eixos = plt.subplots(1, 3, figsize=(6.3, 1.45))
    for ax, alvo, rot in zip(eixos, (0.10, 0.20, 0.35), "abc"):
        # mesma semente: cada execução é um prefixo exato da execução com 35%
        g, r = gerar_digger(largura, altura, SEMENTE_EXEMPLO, ParametrosDigger(cobertura_alvo=alvo))
        desenhar_mapa(ax, g, f"({rot}) {int(alvo * 100)}% de piso\n{r.passos} passos do agente")
        ax.title.set_fontsize(8.5)
        ax.scatter([largura // 2], [altura // 2], s=14, color=COR["digger"], edgecolors="white",
                   linewidths=0.8, zorder=3)
    eixos[0].legend(handles=[Patch(color=COR["digger"], label="início do agente (centro)")],
                    loc="lower left", fontsize=7, frameon=False, bbox_to_anchor=(0, -0.32))
    salvar(fig, "fig04_digger_etapas")


def fig05_exemplos_mapas() -> None:
    fig, eixos = plt.subplots(3, 2, figsize=(6.3, 6.2),
                              gridspec_kw={"height_ratios": [h / w for w, h in GRADES]})
    for i, (largura, altura) in enumerate(GRADES):
        desenhar_mapa(eixos[i][0], gerar_bsp(largura, altura, SEMENTE_EXEMPLO), f"BSP, {largura}×{altura}")
        desenhar_mapa(eixos[i][1], gerar_digger(largura, altura, SEMENTE_EXEMPLO)[0],
                      f"Digger, {largura}×{altura}")
    for ax in eixos.flat:
        ax.title.set_fontsize(8.5)
    fig.tight_layout(h_pad=1.2)
    salvar(fig, "fig05_exemplos_mapas")


# ------------------------------------------------------------------ resultados
def carregar_resultados() -> dict:
    dados = defaultdict(list)  # (algoritmo, (l, a), métrica) -> valores
    with RESULTADOS.open(encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            chave = (int(linha["largura"]), int(linha["altura"]))
            for m, v in linha.items():
                if m not in ("algoritmo", "largura", "altura") and v not in ("", None):
                    dados[(linha["algoritmo"], chave, m)].append(float(v))
    return dados


def boxplots(ax, dados, metrica: str, titulo: str, rotulo_y: str, log: bool = False) -> None:
    largura_caixa, deslocamento = 0.32, 0.19
    for k, alg in enumerate(("bsp", "digger")):
        series = [dados[(alg, g, metrica)] for g in GRADES]
        posicoes = [i + (deslocamento if k else -deslocamento) for i in range(len(GRADES))]
        bp = ax.boxplot(series, positions=posicoes, widths=largura_caixa, patch_artist=True,
                        showfliers=False, medianprops={"color": "white", "linewidth": 1.5},
                        whiskerprops={"color": COR[alg], "linewidth": 1},
                        capprops={"color": COR[alg], "linewidth": 1})
        for caixa in bp["boxes"]:
            caixa.set(facecolor=COR[alg], edgecolor=COR[alg])
        # ponto na mediana: mantém visível uma caixa de altura quase zero
        medianas = [sorted(v)[len(v) // 2] for v in series]
        ax.scatter(posicoes, medianas, s=16, color=COR[alg], edgecolors="white",
                   linewidths=0.8, zorder=4)
    ax.set_xticks(range(len(GRADES)), [f"{w}×{h}" for w, h in GRADES])
    ax.set_title(titulo, loc="left")
    ax.set_ylabel(rotulo_y)
    if log:
        ax.set_yscale("log")
    ax.yaxis.set_major_formatter(virgula())
    ax.grid(axis="y", color=GRADE_EIXO, linewidth=0.6)
    ax.set_axisbelow(True)


def legenda_algoritmos(fig) -> None:
    fig.legend(handles=[Patch(color=COR[a], label=NOME[a]) for a in ("bsp", "digger")],
               loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.04))



def fig12_visao_geral() -> None:
    """Diagrama dos módulos da solução: geração, experimento e aplicação na Godot."""
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 56)
    ax.axis("off")

    def caixa(x, y, w, h, titulo, detalhe, cor="#f4f4f4", borda=GRADE_EIXO):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    facecolor=cor, edgecolor=borda, linewidth=1))
        ax.text(x + w / 2, y + h * 0.66, titulo, ha="center", va="center",
                fontsize=8.2, fontweight="bold", color=TINTA)
        ax.text(x + w / 2, y + h * 0.28, detalhe, ha="center", va="center",
                fontsize=6.8, color=TINTA_2)

    def seta(x1, y1, x2, y2, rotulo=None, lado="direita"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=9,
                                     color=TINTA_2, linewidth=0.9))
        if rotulo:
            dx = 1.2 if lado == "direita" else -1.2
            ax.text((x1 + x2) / 2 + dx, (y1 + y2) / 2, rotulo, va="center",
                    ha="left" if lado == "direita" else "right",
                    fontsize=6.5, color=TINTA_2, style="italic")

    def faixa(y, h, texto):
        ax.add_patch(Rectangle((0, y), 100, h, facecolor="none", edgecolor=GRADE_EIXO,
                               linewidth=0.8, linestyle=(0, (4, 3))))
        ax.text(1.2, y + h - 1.2, texto, ha="left", va="top", fontsize=7, color=TINTA_2,
                fontweight="bold")

    faixa(19, 37, "Python: geração e experimento")
    faixa(0, 17, "Godot Engine: aplicação")

    azul, laranja = "#e3eefb", "#fde9df"
    caixa(3, 41, 15, 8, "BSP", "bsp.py", azul, COR["bsp"])
    caixa(3, 25, 15, 8, "Digger", "digger.py", laranja, COR["digger"])
    caixa(24, 33, 15, 8, "Grade", "grade.py")
    caixa(46, 41, 16, 8, "Métricas", "metricas.py")
    caixa(68, 41, 14, 8, "Experimento", "executar.py")
    caixa(86, 41, 12, 8, "Análise", "analisar.py")
    caixa(68, 24, 30, 8, "Dados e figuras", "metricas.csv, resumo.csv, graficos.py")
    caixa(46, 24, 16, 8, "Exportação", "gerar_mapa.py")
    caixa(40, 3, 26, 9, "Carregador", "carregador_masmorra.gd")
    caixa(72, 3, 26, 9, "Mapa de tiles", "TileMapLayer, painel, personagem")

    seta(18.6, 45, 23.6, 39)
    seta(18.6, 29, 23.6, 35)
    seta(39.6, 38, 45.6, 44)
    seta(39.6, 36, 45.6, 29)
    seta(62.6, 45, 67.6, 45)
    seta(82.6, 45, 85.6, 45)
    seta(92, 40.6, 92, 32.6, "6.000 mapas", lado="esquerda")
    seta(50, 12.6, 50, 23.6, "OS.execute", lado="esquerda")
    seta(58, 23.6, 58, 12.6, "JSON")
    seta(66.6, 7.5, 71.6, 7.5)
    salvar(fig, "fig12_visao_geral")

def ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fig06_tempo() -> None:
    linhas = ler_csv(REVISADO / "desempenho_resumo.csv")
    fig, ax = plt.subplots(figsize=(4.6, 2.8))
    celulas = [int(l["celulas"]) for l in linhas]
    for alg in ("bsp", "digger"):
        med = [float(l[f"{alg}_mediana"]) for l in linhas]
        ax.plot(celulas, med, color=COR[alg], linewidth=2, marker="o", markersize=5,
                markeredgecolor="white", markeredgewidth=1, label=NOME[alg])
        ax.fill_between(celulas, [float(l[f"{alg}_q1"]) for l in linhas], [float(l[f"{alg}_q3"]) for l in linhas],
                        color=COR[alg], alpha=0.18, linewidth=0)
        ax.scatter(celulas, [float(l[f"{alg}_max"]) for l in linhas], marker="_", s=60, color=COR[alg], zorder=4)
        ax.annotate(NOME[alg], (celulas[-1], med[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8, color=TINTA)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(celulas, [l["grade"].replace("x", "×") for l in linhas], fontsize=7.5)
    ax.minorticks_off()
    ax.set_yticks([0.2, 0.5, 1, 2, 5, 10, 20, 50])
    ax.yaxis.set_major_formatter(virgula())
    ax.set_ylabel("Tempo por mapa (ms, escala log)")
    ax.set_xlabel("Grade (razão 16:9; eixo proporcional ao número de células)")
    ax.grid(color=GRADE_EIXO, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    salvar(fig, "fig06_tempo")


def fig07_topologia(dados) -> None:
    fig, eixos = plt.subplots(2, 2, figsize=(6.3, 4.4))
    boxplots(eixos[0][0], dados, "numero_ciclomatico", "(a) Número ciclomático do grafo agregado", "E − V + C")
    boxplots(eixos[0][1], dados, "fracao_pontes", "(b) Fração de pontes", "Fração das arestas")
    boxplots(eixos[1][0], dados, "fracao_articulacao", "(c) Fração de pontos de articulação", "Fração dos vértices")
    boxplots(eixos[1][1], dados, "vertices_grafo", "(d) Vértices do grafo agregado", "Quantidade", log=True)
    legenda_algoritmos(fig)
    fig.tight_layout()
    salvar(fig, "fig07_topologia")


def fig08_estrutura(dados) -> None:
    fig, eixos = plt.subplots(2, 3, figsize=(6.3, 4.2))
    boxplots(eixos[0][0], dados, "regioes_sala", "(a) Regiões de sala", "Quantidade", log=True)
    boxplots(eixos[0][1], dados, "fracao_area_sobreposta", "(b) Área sobreposta", "Fração")
    boxplots(eixos[0][2], dados, "proporcao_corredor", "(c) Proporção de corredor", "Fração do piso")
    boxplots(eixos[1][0], dados, "celulas_grau_um", "(d) Células de grau um", "Células")
    boxplots(eixos[1][1], dados, "extensao_caixa", "(e) Extensão da caixa", "Fração do interior")
    boxplots(eixos[1][2], dados, "cv_piso_setores", "(f) Concentração do piso", "CV entre setores")
    for ax in eixos.flat:
        ax.title.set_fontsize(8)
        ax.tick_params(axis="x", labelsize=7)
    legenda_algoritmos(fig)
    fig.tight_layout()
    salvar(fig, "fig08_estrutura")


def _desenhar_grafo(ax, grade) -> None:
    """Sobrepõe ao mapa o grafo agregado: regiões (círculos) e corredores (quadrados)."""
    from masmorras.metricas import _rotular, grafo_agregado
    from masmorras.grade import PISO as P
    L = grade.largura
    g = grafo_agregado(grade)
    sala = bytearray(1 if r != -1 else 0 for r in g.rot_regiao)
    corr = bytearray(1 if grade.celulas[i] == P and not sala[i] else 0 for i in range(len(sala)))
    rot_c, _ = _rotular(grade, corr)
    def centros(rot, n):
        s = [[0.0, 0.0, 0] for _ in range(n)]
        for i, r in enumerate(rot):
            if r != -1:
                s[r][0] += i % L; s[r][1] += i // L; s[r][2] += 1
        return [(a / c, b / c) for a, b, c in s]
    cr, cc = centros(g.rot_regiao, g.n_regioes), centros(rot_c, g.n_corredores)
    for (r, c) in g.arestas:
        (x1, y1), (x2, y2) = cr[r], cc[c]
        ax.plot([x1, x2], [y1, y2], color="#7a1fa2", linewidth=0.9, zorder=3)
    ax.scatter([x for x, _ in cr], [y for _, y in cr], s=22, color="#2a78d6", edgecolors="white", linewidths=0.6, zorder=4)
    ax.scatter([x for x, _ in cc], [y for _, y in cc], s=14, marker="s", color="#eb6834", edgecolors="white", linewidths=0.6, zorder=4)


def fig13_grafo_agregado() -> None:
    from masmorras.geradores import gerar
    from masmorras.metricas import calcular
    fig, eixos = plt.subplots(1, 2, figsize=(6.4, 2.5))
    for ax, (alg, semente, rot) in zip(eixos, (("bsp", 3, "(a) BSP"), ("digger", 1_000_003, "(b) Digger"))):
        grade, _ = gerar(alg, 40, 30, semente)
        m = calcular(grade)
        desenhar_mapa(ax, grade)
        _desenhar_grafo(ax, grade)
        ax.set_title(f"{rot}: V = {m['vertices_grafo']}, E = {m['arestas_grafo']}, "
                     f"E − V + C = {m['numero_ciclomatico']}", loc="left", fontsize=8)
    fig.legend(handles=[plt.Line2D([], [], marker="o", color="w", markerfacecolor="#2a78d6", markersize=6, label="Região de sala"),
                        plt.Line2D([], [], marker="s", color="w", markerfacecolor="#eb6834", markersize=6, label="Componente de corredor"),
                        plt.Line2D([], [], color="#7a1fa2", label="Aresta (contato)")],
               loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.06), fontsize=7.5)
    fig.tight_layout()
    salvar(fig, "fig13_grafo_agregado")


ROTULOS_CONF = {
    ("bsp", "referência"): "BSP ref. (folha 8, sorteada)", ("bsp", "6"): "BSP folha 6", ("bsp", "12"): "BSP folha 12",
    ("bsp", "proximas"): "BSP ligação próximas", ("digger", "referência"): "Digger ref. (35%, +5)",
    ("digger", "0.25"): "Digger cobertura 25%", ("digger", "0.45"): "Digger cobertura 45%",
    ("digger", "2"): "Digger incremento sala +2", ("digger", "10"): "Digger incremento sala +10",
}


def _rotulo(l: dict) -> str:
    if l["fator"] == "calibrado":
        return f"Digger calibrado ({float(l['nivel']) * 100:.1f}%)".replace(".", ",")
    return ROTULOS_CONF[(l["algoritmo"], l["nivel"])]


def fig14_sensibilidade() -> None:
    linhas = ler_csv(REVISADO / "sensibilidade_resumo.csv")
    metricas = (("cobertura_piso", "(a) Cobertura\nde piso"), ("numero_ciclomatico", "(b) Número\nciclomático"),
                ("proporcao_corredor", "(c) Proporção\nde corredor"), ("celulas_grau_um", "(d) Células\nde grau um"))
    confs = list(dict.fromkeys((l["algoritmo"], l["fator"], l["nivel"]) for l in linhas))
    fig, eixos = plt.subplots(1, 4, figsize=(6.6, 3.4), sharey=True)
    for ax, (m, titulo) in zip(eixos, metricas):
        for k, conf in enumerate(confs):
            l = next(x for x in linhas if (x["algoritmo"], x["fator"], x["nivel"]) == conf and x["metrica"] == m)
            y = len(confs) - 1 - k
            cor = COR[conf[0]]
            ax.plot([float(l["q1"]), float(l["q3"])], [y, y], color=cor, alpha=0.35, linewidth=4, solid_capstyle="butt")
            ax.scatter([float(l["mediana"])], [y], color=cor, s=16, zorder=3,
                       marker="D" if conf[1] in ("referência",) else "o", edgecolors="white", linewidths=0.5)
        ax.set_title(titulo, loc="left", fontsize=7.5)
        ax.grid(axis="x", color=GRADE_EIXO, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", labelsize=7)
        ax.xaxis.set_major_formatter(virgula())
    rot = [_rotulo(next(x for x in linhas if (x["algoritmo"], x["fator"], x["nivel"]) == c)) for c in confs]
    eixos[0].set_yticks(range(len(confs)), list(reversed(rot)), fontsize=7)
    fig.tight_layout()
    salvar(fig, "fig14_sensibilidade")


def fig15_faixa_expressiva() -> None:
    linhas = ler_csv(REVISADO / "sensibilidade.csv")
    grupos = [("bsp", "folha_minima", "6"), ("bsp", "referência", "referência"), ("bsp", "folha_minima", "12"),
              ("digger", "incremento_sala", "2"), ("digger", "referência", "referência"), ("digger", "incremento_sala", "10")]
    fig, eixos = plt.subplots(2, 3, figsize=(6.4, 4.3), sharex=True, sharey=True)
    for ax, grupo in zip(eixos.flat, grupos):
        x = [float(l["proporcao_corredor"]) for l in linhas if (l["algoritmo"], l["fator"], l["nivel"]) == grupo]
        y = [float(l["extensao_caixa"]) for l in linhas if (l["algoritmo"], l["fator"], l["nivel"]) == grupo]
        ax.hist2d(x, y, bins=[20, 20], range=[[0, 0.3], [0.4, 1.0]], cmap="Blues" if grupo[0] == "bsp" else "Oranges", cmin=1)
        ax.set_title(ROTULOS_CONF[(grupo[0], grupo[2])], loc="left", fontsize=7.5)
        ax.xaxis.set_major_formatter(virgula())
        ax.yaxis.set_major_formatter(virgula())
        ax.tick_params(labelsize=7)
    for ax in eixos[1]:
        ax.set_xlabel("Proporção de corredor", fontsize=7.5)
    for ax in eixos[:, 0]:
        ax.set_ylabel("Extensão da caixa", fontsize=7.5)
    fig.tight_layout()
    salvar(fig, "fig15_faixa_expressiva")


def fig16_estabilidade() -> None:
    linhas = ler_csv(REVISADO / "estabilidade.csv")
    metricas = (("numero_ciclomatico", "(a) Número ciclomático"), ("fracao_pontes", "(b) Fração de pontes"),
                ("proporcao_corredor", "(c) Proporção de corredor"), ("extensao_caixa", "(d) Extensão da caixa"))
    fig, eixos = plt.subplots(1, 4, figsize=(6.6, 2.3))
    estilos = {"40x30": ":", "80x45": "--", "160x90": "-"}
    for ax, (m, titulo) in zip(eixos, metricas):
        for g, est in estilos.items():
            for alg in ("bsp", "digger"):
                sel = [l for l in linhas if l["grade"] == g and l["algoritmo"] == alg and l["metrica"] == m]
                ax.plot([int(l["n"]) for l in sel], [float(l["mediana"]) for l in sel], est, color=COR[alg], linewidth=1.2)
        ax.set_title(titulo, loc="left", fontsize=7.5)
        ax.tick_params(labelsize=6.5)
        ax.yaxis.set_major_formatter(virgula())
        ax.set_xlabel("Mapas", fontsize=7)
        ax.grid(color=GRADE_EIXO, linewidth=0.5)
    fig.legend(handles=[Patch(color=COR[a], label=NOME[a]) for a in ("bsp", "digger")] +
               [plt.Line2D([], [], color=TINTA_2, linestyle=e, label=g.replace("x", "×")) for g, e in estilos.items()],
               loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.1), fontsize=7)
    fig.tight_layout()
    salvar(fig, "fig16_estabilidade")


def fig17_casos_validade() -> None:
    from matplotlib.colors import ListedColormap as LC
    from testes.casos_validade import CASOS, montar
    cores = LC([PAREDE, "#d9c9a3", "#7fb2e5"])  # parede, corredor, sala registrada
    nomes = list(CASOS)
    fig, eixos = plt.subplots(2, 4, figsize=(6.6, 2.9))
    for ax, nome in zip(eixos.flat, nomes):
        g = montar(nome)
        m = [[0] * g.largura for _ in range(g.altura)]
        for y in range(g.altura):
            for x in range(g.largura):
                if g.eh_piso(x, y):
                    m[y][x] = 1
        for s_ in g.salas:
            for x, y in s_.celulas():
                m[y][x] = 2
        ax.imshow(m, cmap=cores, vmin=0, vmax=2, interpolation="nearest")
        for s_ in g.salas:
            ax.add_patch(Rectangle((s_.x - 0.5, s_.y - 0.5), s_.largura, s_.altura, fill=False,
                                   edgecolor="#1f4e8c", linewidth=1.2))
        ax.set_xticks([]); ax.set_yticks([])
        for lado in ax.spines.values():
            lado.set_visible(False)
        ax.set_title(CASOS[nome]["titulo"], fontsize=7, loc="left", wrap=True)
    eixos.flat[-1].axis("off")
    eixos.flat[-1].legend(handles=[Patch(color="#7fb2e5", label="Sala registrada"),
                                   Patch(color="#d9c9a3", label="Corredor"),
                                   Patch(color=PAREDE, label="Parede")], loc="center", frameon=False, fontsize=7)
    fig.tight_layout()
    salvar(fig, "fig17_casos_validade")


def main() -> None:
    print("ilustrações:")
    fig01_representacao_grade()
    fig02_bsp_particoes_arvore()
    fig03_bsp_etapas()
    fig04_digger_etapas()
    fig05_exemplos_mapas()
    fig12_visao_geral()
    fig17_casos_validade()
    print("resultados:")
    fig13_grafo_agregado()
    if RESULTADOS.exists():
        dados = carregar_resultados()
        fig07_topologia(dados)
        fig08_estrutura(dados)
    for arquivo, funcao in (("desempenho_resumo.csv", fig06_tempo), ("sensibilidade_resumo.csv", fig14_sensibilidade),
                            ("sensibilidade.csv", fig15_faixa_expressiva), ("estabilidade.csv", fig16_estabilidade)):
        if (REVISADO / arquivo).exists():
            funcao()
        else:
            print(f"   {arquivo} não encontrado: figura ignorada")


if __name__ == "__main__":
    main()
