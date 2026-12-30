"""Gera notebooks .ipynb (nbformat 4) a partir de listas de células.

Em células de código, blocos marcados assim viram TODO na versão starter:

    ### SOLUCAO
    código da solução
    ### STARTER
    código incompleto para o aluno
    ### FIM
"""
import json
import re

BLOCO = re.compile(r"### SOLUCAO\n(.*?)### STARTER\n(.*?)### FIM\n?", re.S)


def md(texto):
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip("\n")}


def code(texto):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": texto.strip("\n")}


def versao(celulas, starter):
    saida = []
    for c in celulas:
        c = dict(c)
        if c["cell_type"] == "code":
            c["source"] = BLOCO.sub(lambda m: m.group(2) if starter else m.group(1), c["source"] + "\n").rstrip("\n")
        elif starter and c["source"].startswith("<!-- so-solucao -->"):
            continue
        elif c["source"].startswith("<!-- so-solucao -->"):
            c["source"] = c["source"].replace("<!-- so-solucao -->\n", "", 1)
        c["source"] = [l + "\n" for l in c["source"].split("\n")]
        c["source"][-1] = c["source"][-1].rstrip("\n")
        saida.append(c)
    return saida


def salvar(celulas, caminho, starter=False, gpu=True):
    metadata = {
        "colab": {"provenance": []},
        "kernelspec": {"name": "python3", "display_name": "Python 3"},
        "language_info": {"name": "python"},
    }
    if gpu:
        metadata["accelerator"] = "GPU"
        metadata["colab"]["gpuType"] = "T4"
    nb = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": metadata,
        "cells": versao(celulas, starter),
    }
    for i, c in enumerate(nb["cells"]):
        c["id"] = f"c{i:03d}"
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
