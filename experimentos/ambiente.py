"""Registro do ambiente e da versão do código junto com os dados."""
from __future__ import annotations

import os
import platform
import subprocess
from datetime import datetime
from pathlib import Path

from masmorras.metricas import VERSAO_METRICAS


def _modelo_cpu() -> str:
    try:
        for linha in Path("/proc/cpuinfo").read_text().splitlines():
            if linha.startswith("model name"):
                return linha.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "desconhecido"


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True,
                              cwd=Path(__file__).resolve().parent.parent).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "desconhecido"


def descrever_ambiente(**extra) -> dict:
    """Máquina, Python, commit do código e versão das métricas."""
    return {
        "data": datetime.now().isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "sistema": platform.platform(),
        "cpu": _modelo_cpu(),
        "nucleos_logicos": os.cpu_count(),
        "commit": _git("rev-parse", "HEAD"),
        "alteracoes_nao_registradas": bool(_git("status", "--porcelain", "--", "masmorras", "experimentos")),
        "versao_metricas": VERSAO_METRICAS,
        **extra,
    }
