"""Agente escavador "cego" estocástico (variante D1).

Baseado no pseudocódigo de Shaker et al. (2016, p. 39-40):

    Pc = 5 (chance de mudar de direção), Pr = 5 (chance de criar sala)
    posicionar o agente e sortear uma direção
    repetir:
        escavar na direção atual
        sortear Nc em [0, 100): se Nc < Pc, sortear nova direção e Pc = 0;
                                 senão Pc += 5
        sortear Nr em [0, 100): se Nr < Pr, criar sala 3..7 x 3..7 em volta
                                 do agente e Pr = 0; senão Pr += 5
    até a masmorra ficar "grande o suficiente"

As chances são dadas em pontos percentuais: "Pc += 5" soma 5 pontos (de 5%
para 10%), e não 5% do valor atual.

Decisões de implementação:
- o agente parte do centro da grade;
- "grande o suficiente" = piso ocupando a fração `cobertura_alvo` de todas as
  células da grade (borda incluída no denominador); a meta em células é
  floor(cobertura_alvo x largura x altura);
- teto de passos = 50 x número de células. O teto garante o término do
  programa, mas não garante atingir a cobertura (o resultado informa se ela
  foi atingida);
- a sala é centrada no agente e recortada dos dois lados pelo interior da
  grade (a versão original deslocava a sala nas bordas superior e esquerda e
  a recortava nas outras duas; ver resultados/original).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .grade import DIRECOES, Grade, Sala


@dataclass
class ParametrosDigger:
    cobertura_alvo: float = 0.35       # fração das células da grade que deve virar piso
    chance_inicial_direcao: int = 5    # Pc inicial (pontos percentuais)
    incremento_direcao: int = 5        # pontos somados a Pc a cada passo sem mudança
    chance_inicial_sala: int = 5       # Pr inicial (pontos percentuais)
    incremento_sala: int = 5           # pontos somados a Pr a cada passo sem sala
    sala_min: int = 3                  # lado mínimo da sala
    sala_max: int = 7                  # lado máximo da sala
    fator_teto_passos: int = 50        # teto = fator x número de células


@dataclass
class ResultadoDigger:
    """Informações da execução, além da grade (usadas nas métricas)."""

    passos: int
    atingiu_cobertura: bool


def _direcoes_validas(grade: Grade, x: int, y: int):
    return [(dx, dy) for dx, dy in DIRECOES if grade.interior(x + dx, y + dy)]


def _validar(largura: int, altura: int, p: ParametrosDigger) -> None:
    interior = (largura - 2) * (altura - 2)
    if not 0 < p.cobertura_alvo <= 1:
        raise ValueError(f"cobertura_alvo ({p.cobertura_alvo}) precisa estar em (0, 1]")
    if int(p.cobertura_alvo * largura * altura) > interior:
        raise ValueError(
            f"cobertura_alvo {p.cobertura_alvo} inatingível em {largura}x{altura}: "
            f"o interior tem só {interior} células"
        )
    if not 1 <= p.sala_min <= p.sala_max:
        raise ValueError("é preciso 1 <= sala_min <= sala_max")


def _sala_centrada(x: int, y: int, larg: int, alt: int, largura: int, altura: int) -> Sala:
    """Sala larg x alt centrada em (x, y), recortada pelo interior da grade."""
    x0, y0 = x - larg // 2, y - alt // 2
    x1, y1 = x0 + larg - 1, y0 + alt - 1
    x0, y0 = max(1, x0), max(1, y0)
    x1, y1 = min(largura - 2, x1), min(altura - 2, y1)
    return Sala(x0, y0, x1 - x0 + 1, y1 - y0 + 1)


def gerar_digger(
    largura: int, altura: int, semente: int, parametros: ParametrosDigger | None = None
) -> tuple[Grade, ResultadoDigger]:
    """Gera uma masmorra pelo agente escavador. Mesma semente produz o mesmo mapa."""
    p = parametros or ParametrosDigger()
    _validar(largura, altura, p)
    rng = random.Random(semente)
    grade = Grade(largura, altura)

    alvo = int(p.cobertura_alvo * grade.total_celulas())
    teto = p.fator_teto_passos * grade.total_celulas()

    x, y = largura // 2, altura // 2
    grade.escavar(x, y)
    direcao = rng.choice(DIRECOES)
    pc, pr = p.chance_inicial_direcao, p.chance_inicial_sala
    piso = grade.total_piso()
    passos = 0

    while piso < alvo and passos < teto:
        passos += 1

        # ao encontrar a borda, o agente sorteia outra direção válida
        if not grade.interior(x + direcao[0], y + direcao[1]):
            validas = _direcoes_validas(grade, x, y)
            if not validas:  # grade sem espaço para andar (ex.: 3 x 3)
                break
            direcao = rng.choice(validas)

        # escava um passo na direção atual
        x, y = x + direcao[0], y + direcao[1]
        piso += grade.escavar(x, y)

        # mudança de direção
        if rng.randrange(100) < pc:
            direcao = rng.choice(DIRECOES)
            pc = 0
        else:
            pc += p.incremento_direcao

        # criação de sala em volta da posição atual
        if rng.randrange(100) < pr:
            larg = rng.randint(p.sala_min, p.sala_max)
            alt = rng.randint(p.sala_min, p.sala_max)
            piso += grade.escavar_sala(_sala_centrada(x, y, larg, alt, largura, altura))
            pr = 0
        else:
            pr += p.incremento_sala

    return grade, ResultadoDigger(passos=passos, atingiu_cobertura=piso >= alvo)
