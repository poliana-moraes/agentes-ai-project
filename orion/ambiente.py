"""Preparação do ambiente no Google Colab: instala e inicia o Ollama e baixa o modelo.

Uso no notebook:

    from orion.ambiente import iniciar_ollama
    MODELO = iniciar_ollama()          # qwen3:8b por padrão

Para não baixar o modelo a cada sessão, passe ``pasta_modelos`` apontando para
uma pasta do Google Drive montado (ex.: "/content/drive/MyDrive/ollama-models").
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import requests

OLLAMA_URL = "http://localhost:11434"
MODELO_PADRAO = "qwen3:8b"
LOG_OLLAMA = Path("ollama.log")


def ollama_ativo() -> bool:
    """True se o servidor do Ollama responde."""
    try:
        return requests.get(f"{OLLAMA_URL}/api/tags", timeout=2).ok
    except requests.RequestException:
        return False


def instalar_ollama() -> None:
    """Instala o Ollama. O instalador atual exige o pacote zstd."""
    if shutil.which("ollama"):
        return
    comando = (
        "apt-get -qq update > /dev/null && apt-get -qq install -y zstd > /dev/null && "
        "curl -fsSL https://ollama.com/install.sh | sh > /dev/null"
    )
    subprocess.run(comando, shell=True, check=True)


def iniciar_ollama(modelo: str = MODELO_PADRAO, pasta_modelos: str | None = None, espera_s: int = 60) -> str:
    """Instala (se preciso), inicia o servidor em segundo plano e baixa o modelo."""
    instalar_ollama()
    if pasta_modelos:
        Path(pasta_modelos).mkdir(parents=True, exist_ok=True)
        os.environ["OLLAMA_MODELS"] = pasta_modelos
    if not ollama_ativo():
        log = open(LOG_OLLAMA, "w")
        subprocess.Popen(["ollama", "serve"], stdout=log, stderr=subprocess.STDOUT,
                         env=os.environ.copy(), start_new_session=True)
        inicio = time.time()
        while not ollama_ativo():
            if time.time() - inicio > espera_s:
                raise RuntimeError(f"Ollama não iniciou em {espera_s}s. Veja {LOG_OLLAMA}.")
            time.sleep(1)
    subprocess.run(["ollama", "pull", modelo], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Ollama ativo em {OLLAMA_URL} com o modelo {modelo}.")
    return modelo


def testar_modelo(modelo: str = MODELO_PADRAO) -> str:
    """Uma chamada simples, sem ferramentas, para confirmar que o modelo responde."""
    corpo = {
        "model": modelo,
        "messages": [{"role": "user", "content": "Responda apenas: pronto."}],
        "stream": False,
        "think": False,
        "options": {"temperature": 0},
    }
    resposta = requests.post(f"{OLLAMA_URL}/api/chat", json=corpo, timeout=300)
    resposta.raise_for_status()
    return resposta.json()["message"]["content"]
