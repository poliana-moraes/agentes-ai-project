"""Gera as versões starter (aluno) e solução de todos os notebooks em notebooks/.

Uso (na raiz do repositório):  python scripts/gerar_notebooks.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from nb import salvar
from nb_01 import nb01
from nb_02_03 import nb02, nb03
from nb_04 import nb04
from nb_05 import nb05
from nb_06 import nb06

NOTEBOOKS = {
    "01_planejamento": nb01,
    "02_ambiente_e_ferramentas": nb02,
    "03_tool_calling": nb03,
    "04_projeto_de_ferramentas": nb04,
    "05_react_e_planejamento": nb05,
    "06_autonomia_com_limites": nb06,
}

if __name__ == "__main__":
    raiz = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notebooks")
    os.makedirs(os.path.join(raiz, "solucoes"), exist_ok=True)
    for nome, celulas in NOTEBOOKS.items():
        gpu = nome != "01_planejamento"
        salvar(celulas, os.path.join(raiz, f"{nome}.ipynb"), starter=True, gpu=gpu)
        salvar(celulas, os.path.join(raiz, "solucoes", f"{nome}_solucao.ipynb"), starter=False, gpu=gpu)
        print("ok", nome)
