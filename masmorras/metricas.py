"""Métricas de conectividade e de estrutura de uma masmorra em grade.

O tempo de geração é medido fora daqui (experimentos/), para que o cálculo
das métricas não entre na medição.

Representações usadas (ver testes/test_validade_metricas.py):
- grafo de células: células de piso, vizinhança de 4 direções;
- regiões de sala: componentes (vizinhança 4) das células cobertas pelos
  retângulos registrados pelo gerador; salas que se sobrepõem ou se encostam
  formam uma região. Dependem, portanto, dos metadados do gerador;
- grafo agregado: grafo simples e bipartido entre regiões de sala e
  componentes de corredor (piso fora de sala), com uma aresta quando alguma
  célula do corredor é vizinha da região. Vários contatos entre o mesmo par
  viram uma única aresta, e ciclos internos de uma região ou de um corredor
  não aparecem nele.

Os valores não são arredondados: o arredondamento é feito só na apresentação.
Valores indefinidos são devolvidos como None.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import comb
from statistics import mean, pstdev

from .grade import DIRECOES, PISO, Grade

# muda sempre que uma definição muda, mesmo que os mapas sejam os mesmos
VERSAO_METRICAS = 2

# setores (SETORES x SETORES) usados na concentração espacial do piso
SETORES = 4


def _rotular(grade: Grade, mascara: bytearray) -> tuple[list[int], int]:
    """Rotula componentes conexos (vizinhança 4) das células com mascara[i] == 1.

    Retorna (rotulos, quantidade); rótulo -1 indica célula fora da máscara.
    """
    L, A = grade.largura, grade.altura
    rotulos = [-1] * (L * A)
    n = 0
    for inicio in range(L * A):
        if not mascara[inicio] or rotulos[inicio] != -1:
            continue
        rotulos[inicio] = n
        fila = deque([inicio])
        while fila:
            i = fila.popleft()
            x, y = i % L, i // L
            for dx, dy in DIRECOES:
                nx, ny = x + dx, y + dy
                if 0 <= nx < L and 0 <= ny < A:
                    j = ny * L + nx
                    if mascara[j] and rotulos[j] == -1:
                        rotulos[j] = n
                        fila.append(j)
        n += 1
    return rotulos, n


def _distancias(grade: Grade, origem: int) -> list[int]:
    """Distância em passos (BFS, vizinhança 4) de `origem` até cada célula de piso."""
    L, A = grade.largura, grade.altura
    dist = [-1] * (L * A)
    dist[origem] = 0
    fila = deque([origem])
    cel = grade.celulas
    while fila:
        i = fila.popleft()
        x, y = i % L, i // L
        for dx, dy in DIRECOES:
            nx, ny = x + dx, y + dy
            if 0 <= nx < L and 0 <= ny < A:
                j = ny * L + nx
                if cel[j] == PISO and dist[j] == -1:
                    dist[j] = dist[i] + 1
                    fila.append(j)
    return dist


def _representantes(rot_regiao: list[int], n_regioes: int, L: int) -> list[int]:
    """Para cada região de sala, a célula da região mais próxima do seu centroide."""
    somas = [[0, 0, 0] for _ in range(n_regioes)]
    for i, r in enumerate(rot_regiao):
        if r != -1:
            somas[r][0] += i % L
            somas[r][1] += i // L
            somas[r][2] += 1
    centroides = [(sx / n, sy / n) for sx, sy, n in somas]
    melhor = [-1] * n_regioes
    melhor_d = [float("inf")] * n_regioes
    for i, r in enumerate(rot_regiao):
        if r != -1:
            cx, cy = centroides[r]
            d = (i % L - cx) ** 2 + (i // L - cy) ** 2
            if d < melhor_d[r]:
                melhor_d[r], melhor[r] = d, i
    return melhor


def _pontes_e_articulacoes(adjacencia: list[list[int]]) -> tuple[int, int]:
    """Conta pontes e pontos de articulação de um grafo não direcionado simples
    (algoritmo de Tarjan, versão iterativa)."""
    n = len(adjacencia)
    descoberta = [-1] * n
    menor = [0] * n
    tempo = 0
    pontes = 0
    articulacao = [False] * n
    for raiz in range(n):
        if descoberta[raiz] != -1:
            continue
        descoberta[raiz] = menor[raiz] = tempo
        tempo += 1
        filhos_raiz = 0
        pilha = [(raiz, -1, iter(adjacencia[raiz]))]
        while pilha:
            v, pai, vizinhos = pilha[-1]
            avancou = False
            for w in vizinhos:
                if descoberta[w] == -1:
                    descoberta[w] = menor[w] = tempo
                    tempo += 1
                    if v == raiz:
                        filhos_raiz += 1
                    pilha.append((w, v, iter(adjacencia[w])))
                    avancou = True
                    break
                if w != pai:
                    menor[v] = min(menor[v], descoberta[w])
            if avancou:
                continue
            pilha.pop()
            if pai != -1:
                menor[pai] = min(menor[pai], menor[v])
                if menor[v] > descoberta[pai]:
                    pontes += 1
                if pai != raiz and menor[v] >= descoberta[pai]:
                    articulacao[pai] = True
        if filhos_raiz > 1:
            articulacao[raiz] = True
    return pontes, sum(articulacao)


def _componentes_grafo(adjacencia: list[list[int]]) -> int:
    n = len(adjacencia)
    visto = [False] * n
    c = 0
    for v in range(n):
        if visto[v]:
            continue
        c += 1
        visto[v] = True
        pilha = [v]
        while pilha:
            u = pilha.pop()
            for w in adjacencia[u]:
                if not visto[w]:
                    visto[w] = True
                    pilha.append(w)
    return c


def _limites(n_celulas: int, partes: int) -> list[int]:
    """Divide o intervalo interior 1..n_celulas em `partes` faixas quase iguais."""
    return [1 + round(k * n_celulas / partes) for k in range(partes + 1)]


def _cv_setores(grade: Grade, piso_mask: bytearray) -> float:
    """Coeficiente de variação da densidade de piso nos SETORES x SETORES setores
    do interior. 0 = piso distribuído por igual; valores altos = concentrado."""
    L, A = grade.largura, grade.altura
    bx, by = _limites(L - 2, SETORES), _limites(A - 2, SETORES)
    densidades = []
    for j in range(SETORES):
        for i in range(SETORES):
            area = (bx[i + 1] - bx[i]) * (by[j + 1] - by[j])
            if area == 0:
                continue
            piso = sum(piso_mask[y * L + x] for y in range(by[j], by[j + 1]) for x in range(bx[i], bx[i + 1]))
            densidades.append(piso / area)
    m = mean(densidades)
    return pstdev(densidades) / m if m else 0.0


@dataclass
class GrafoAgregado:
    rot_regiao: list[int]       # região de sala de cada célula (-1 = nenhuma)
    n_regioes: int
    n_corredores: int
    arestas: set                # pares (região, componente de corredor)
    celulas_sala: int
    celulas_corredor: int

    @property
    def vertices(self) -> int:
        return self.n_regioes + self.n_corredores

    @property
    def adjacencia(self) -> list[list[int]]:
        """Vértices 0..n_regioes-1 são regiões; os seguintes, corredores."""
        adj = [[] for _ in range(self.vertices)]
        for r, c in self.arestas:
            adj[r].append(self.n_regioes + c)
            adj[self.n_regioes + c].append(r)
        return adj


def grafo_agregado(grade: Grade, piso_mask: bytearray | None = None) -> GrafoAgregado:
    """Extrai as regiões de sala, os componentes de corredor e o grafo agregado."""
    L, A = grade.largura, grade.altura
    total = L * A
    if piso_mask is None:
        piso_mask = bytearray(1 if c == PISO else 0 for c in grade.celulas)
    sala_mask = bytearray(total)
    for s in grade.salas:
        for x, y in s.celulas():
            sala_mask[y * L + x] = 1
    rot_regiao, n_regioes = _rotular(grade, sala_mask)
    corredor_mask = bytearray(1 if piso_mask[i] and not sala_mask[i] else 0 for i in range(total))
    rot_corr, n_corr = _rotular(grade, corredor_mask)
    arestas = set()
    for i in range(total):
        if corredor_mask[i]:
            x, y = i % L, i // L
            for dx, dy in DIRECOES:
                nx, ny = x + dx, y + dy
                if 0 <= nx < L and 0 <= ny < A:
                    r = rot_regiao[ny * L + nx]
                    if r != -1:
                        arestas.add((r, rot_corr[i]))
    return GrafoAgregado(rot_regiao, n_regioes, n_corr, arestas, sum(sala_mask), sum(corredor_mask))


def calcular(grade: Grade) -> dict:
    L, A = grade.largura, grade.altura
    total = L * A
    piso_mask = bytearray(1 if c == PISO else 0 for c in grade.celulas)
    piso = sum(piso_mask)

    # ---------------- conectividade no grafo de células ----------------
    rot_piso, n_comp = _rotular(grade, piso_mask)

    salas = grade.salas
    if salas:
        cx, cy = salas[0].centro
        comp_ref = rot_piso[cy * L + cx]
        alcancaveis = sum(1 for s in salas if rot_piso[s.centro[1] * L + s.centro[0]] == comp_ref)
        fracao_alcancaveis = alcancaveis / len(salas)
    else:
        fracao_alcancaveis = None

    # ---------------- regiões de sala, corredores e grafo agregado ----------------
    g = grafo_agregado(grade, piso_mask)
    rot_regiao, n_regioes = g.rot_regiao, g.n_regioes
    celulas_sala, corredor = g.celulas_sala, g.celulas_corredor

    areas = [s.area for s in salas]
    sobrepostas = sum(
        1 for i in range(len(salas)) for j in range(i + 1, len(salas)) if salas[i].sobrepoe(salas[j])
    )

    # células de piso com exatamente um vizinho de piso (grau 1 no grafo de células)
    grau_um = 0
    for i in range(total):
        if piso_mask[i]:
            x, y = i % L, i // L
            if sum(1 for _ in grade.vizinhos_piso(x, y)) == 1:
                grau_um += 1

    # ---------------- topologia do grafo agregado ----------------
    arestas, vertices, adjacencia = g.arestas, g.vertices, g.adjacencia
    c_grafo = _componentes_grafo(adjacencia)
    # número ciclomático = E - V + C: dimensão do espaço de ciclos (ciclos
    # independentes de uma base), e não o total de ciclos simples
    ciclomatico = len(arestas) - vertices + c_grafo
    pontes, articulacoes = _pontes_e_articulacoes(adjacencia)

    # ---------------- distâncias entre representantes de regiões ----------------
    # definidas só com duas ou mais regiões (pares de regiões distintas)
    representantes = _representantes(rot_regiao, n_regioes, L)
    distancias = []
    for k, origem in enumerate(representantes):
        d = _distancias(grade, origem)
        for destino in representantes[k + 1:]:
            if d[destino] >= 0:
                distancias.append(d[destino])

    # ---------------- extensão e concentração do piso ----------------
    xs = [i % L for i in range(total) if piso_mask[i]]
    ys = [i // L for i in range(total) if piso_mask[i]]
    caixa = (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1) if xs else 0

    return {
        # conectividade no grafo de células (verificações das garantias)
        "componentes_piso": n_comp,
        "totalmente_conectado": int(n_comp == 1),
        "fracao_salas_alcancaveis": fracao_alcancaveis,
        # topologia do grafo agregado
        "vertices_grafo": vertices,
        "arestas_grafo": len(arestas),
        "numero_ciclomatico": ciclomatico,
        "pontes": pontes,
        "fracao_pontes": pontes / len(arestas) if arestas else None,
        "pontos_articulacao": articulacoes,
        "fracao_articulacao": articulacoes / vertices if vertices else None,
        # acessibilidade espacial
        "distancia_media_representantes": mean(distancias) if distancias else None,
        "maior_distancia_representantes": max(distancias) if distancias else None,
        # indicadores do processo de construção (retângulos registrados)
        "salas_criadas": len(salas),
        "area_media_sala": mean(areas) if areas else None,
        "desvio_area_sala": pstdev(areas) if areas else None,
        "pares_salas_sobrepostas": sobrepostas,
        "fracao_pares_sobrepostos": sobrepostas / comb(len(salas), 2) if len(salas) >= 2 else None,
        "fracao_area_sobreposta": 1 - celulas_sala / sum(areas) if areas else None,
        # geometria condicionada aos metadados (depende dos retângulos de sala
        # registrados) e geometria obtida só do piso
        "regioes_sala": n_regioes,
        "cobertura_piso": piso / total,
        "proporcao_corredor": corredor / piso if piso else None,
        "celulas_grau_um": grau_um,
        "extensao_caixa": caixa / ((L - 2) * (A - 2)),
        "cv_piso_setores": _cv_setores(grade, piso_mask),
    }
