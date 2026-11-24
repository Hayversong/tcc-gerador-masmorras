"""Casos construídos à mão para validar o modelo de medição (Apêndice C do TCC).

Cada caso tem um desenho ('#' parede, '.' piso), os retângulos de sala
registrados (x, y, largura, altura) e uma descrição.
"""
from masmorras.grade import Grade, Sala

CASOS = {
    "sala_terminal": {
        "titulo": "Sala terminal",
        "linhas": ["#############",
                   "#...#####...#",
                   "#...........#",
                   "#...#####...#",
                   "#############"],
        "salas": [(1, 1, 3, 3), (9, 1, 3, 3)],
    },
    "corredor_anular": {
        "titulo": "Corredor anular",
        "linhas": ["#######",
                   "#.....#",
                   "#.###.#",
                   "#.....#",
                   "#######"],
        "salas": [(1, 1, 1, 1)],
    },
    "duas_portas": {
        "titulo": "Duas portas para o mesmo corredor",
        "linhas": ["#########",
                   "#.......#",
                   "#.#####.#",
                   "#.#...#.#",
                   "#...#...#",
                   "#########"],
        "salas": [(3, 3, 3, 1)],
    },
    "regioes_encostadas": {
        "titulo": "Regiões que se encostam",
        "linhas": ["########",
                   "#......#",
                   "#......#",
                   "########"],
        "salas": [(1, 1, 3, 2), (4, 1, 3, 2)],
    },
    "sala_unica": {
        "titulo": "Sala única",
        "linhas": ["#####",
                   "#...#",
                   "#...#",
                   "#####"],
        "salas": [(1, 1, 3, 2)],
    },
    "metadados_uma_sala": {
        "titulo": "Mesmo piso, uma sala registrada",
        "linhas": ["#########",
                   "#.......#",
                   "#.......#",
                   "#########"],
        "salas": [(1, 1, 7, 2)],
    },
    "metadados_duas_salas": {
        "titulo": "Mesmo piso, duas salas registradas",
        "linhas": ["#########",
                   "#.......#",
                   "#.......#",
                   "#########"],
        "salas": [(1, 1, 3, 2), (5, 1, 3, 2)],
    },
}


def montar(nome: str) -> Grade:
    caso = CASOS[nome]
    linhas = caso["linhas"]
    g = Grade(len(linhas[0]), len(linhas))
    for y, linha in enumerate(linhas):
        for x, c in enumerate(linha):
            if c == ".":
                g.escavar(x, y)
    g.salas.extend(Sala(*s) for s in caso["salas"])
    return g
