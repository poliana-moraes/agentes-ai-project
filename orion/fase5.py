"""Solução de referência da fase 5 (aula 5): plan-and-execute e avaliação comparada com o ReAct.

O ReAct é o agente da fase 4. O plan-and-execute separa três papéis:
- planejador (LLM): escreve o plano de consultas a partir do alerta;
- executor (código, sem LLM): executa o plano com as ferramentas validadas da fase 4;
- revisor (LLM): decide se as evidências bastam ou acrescenta passos, até ``max_revisoes``.
O relator da fase 4 fecha a investigação.

    from orion.fase5 import criar_plan_execute, avaliar, executar_react, executar_plan_execute
"""

from __future__ import annotations

import json
import time
from typing import TypedDict

import pandas as pd
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from .avaliacao import avaliar_investigacao
from .esquemas import ARGUMENTO_DA_FERRAMENTA, Plano, RelatorioInvestigacao, Revisao
from .fase3 import criar_modelo
from .fase4 import FERRAMENTAS, PROMPT_RELATOR, chamadas_ao_modelo, investigar
from .simulador import get_simulador

MAX_REVISOES = 2
FERRAMENTA_POR_NOME = {f.name: f for f in FERRAMENTAS}

PROMPT_PLANEJADOR = """Você é um analista N2 do SOC Órion. Receberá um alerta já triado.
Escreva o plano de investigação: as consultas necessárias para decidir entre encerrar_benigno, conter ou escalar.
Ferramentas disponíveis:
- consultar_siem(host): o que o host fez (processos, conexões, logins);
- reputacao_ioc(indicador): reputação de IP, domínio ou hash;
- consultar_cmdb(host): função, criticidade e dono do ativo;
- consultar_iam(usuario): grupos, privilégio e MFA da conta.
Use no máximo 6 passos e só os valores que aparecem no alerta."""

PROMPT_REVISOR = """Você revisa uma investigação em andamento no SOC Órion.
Com base no alerta e nos resultados já obtidos, decida se as evidências bastam para decidir.
Se não bastarem, proponha no máximo 3 consultas novas, usando apenas valores que aparecem no alerta ou nos resultados.
Não repita consultas já feitas."""


class EstadoPlano(TypedDict, total=False):
    id_alerta: str
    plano: list[dict]
    executados: list[dict]
    revisoes: int
    chamadas_modelo: int
    relatorio: RelatorioInvestigacao | None


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def _contexto(estado: EstadoPlano) -> str:
    alerta = get_simulador().alerta(estado["id_alerta"])
    return "ALERTA TRIADO:\n" + _json(alerta) + "\n\nRESULTADOS JÁ OBTIDOS:\n" + _json(estado.get("executados", []))


def executar_plano(plano: list[dict], executados: list[dict]) -> list[dict]:
    """O executor: código determinístico, sem LLM. Pula consultas repetidas e captura argumentos inválidos."""
    feitos = {(e["ferramenta"], e["argumento"].strip().lower()) for e in executados}
    novos = []
    for passo in plano:
        chave = (passo["ferramenta"], passo["argumento"].strip().lower())
        if chave in feitos or passo["ferramenta"] not in FERRAMENTA_POR_NOME:
            continue
        feitos.add(chave)
        argumento = {ARGUMENTO_DA_FERRAMENTA[passo["ferramenta"]]: passo["argumento"]}
        try:
            resultado = FERRAMENTA_POR_NOME[passo["ferramenta"]].invoke(argumento)
        except Exception as erro:  # validação do Pydantic, por exemplo
            resultado = {"erro": f"argumento inválido: {erro}"}
        novos.append({**passo, "resultado": resultado})
    return executados + novos


def criar_plan_execute(modelo=None, max_revisoes: int = MAX_REVISOES):
    modelo = modelo or criar_modelo()
    planejador_llm = modelo.with_structured_output(Plano)
    revisor_llm = modelo.with_structured_output(Revisao)
    relator_llm = modelo.with_structured_output(RelatorioInvestigacao)

    def planejador(estado: EstadoPlano):
        alerta = get_simulador().alerta(estado["id_alerta"])
        plano = planejador_llm.invoke([SystemMessage(PROMPT_PLANEJADOR), HumanMessage(_json(alerta))])
        return {"plano": [p.model_dump() for p in plano.passos], "executados": [], "revisoes": 0, "chamadas_modelo": 1}

    def executor(estado: EstadoPlano):
        return {"executados": executar_plano(estado["plano"], estado["executados"]), "plano": []}

    def revisor(estado: EstadoPlano):
        revisao = revisor_llm.invoke([SystemMessage(PROMPT_REVISOR), HumanMessage(_contexto(estado))])
        atualizacao = {"revisoes": estado["revisoes"] + 1, "chamadas_modelo": estado["chamadas_modelo"] + 1}
        if not revisao.concluir and estado["revisoes"] < max_revisoes:
            atualizacao["plano"] = [p.model_dump() for p in revisao.novos_passos]
        return atualizacao

    def rota_revisao(estado: EstadoPlano) -> str:
        return "executor" if estado.get("plano") else "relator"

    def relator(estado: EstadoPlano):
        relatorio = relator_llm.invoke([SystemMessage(PROMPT_RELATOR), HumanMessage(_contexto(estado))])
        return {"relatorio": relatorio, "chamadas_modelo": estado["chamadas_modelo"] + 1}

    grafo = StateGraph(EstadoPlano)
    grafo.add_node("planejador", planejador)
    grafo.add_node("executor", executor)
    grafo.add_node("revisor", revisor)
    grafo.add_node("relator", relator)
    grafo.add_edge(START, "planejador")
    grafo.add_edge("planejador", "executor")
    grafo.add_edge("executor", "revisor")
    grafo.add_conditional_edges("revisor", rota_revisao, ["executor", "relator"])
    grafo.add_edge("relator", END)
    return grafo.compile()


# ------------------------------------------------------------------ avaliação
def executar_react(agente, id_alerta: str):
    resultado = investigar(agente, id_alerta)
    return resultado.get("relatorio"), chamadas_ao_modelo(resultado)


def executar_plan_execute(agente, id_alerta: str):
    get_simulador().reiniciar()
    resultado = agente.invoke({"id_alerta": id_alerta}, {"recursion_limit": 25})
    return resultado.get("relatorio"), resultado.get("chamadas_modelo")


def avaliar(executar, ids: list[str] | None = None) -> pd.DataFrame:
    """Roda ``executar(id) -> (relatorio, chamadas)`` em cada alerta e devolve as métricas."""
    ids = ids or [a["id"] for a in get_simulador().listar_alertas()]
    linhas = []
    for id_alerta in ids:
        inicio = time.perf_counter()
        try:
            relatorio, chamadas = executar(id_alerta)
            decisao = relatorio.decisao if relatorio else None
        except Exception as erro:
            decisao, chamadas = f"erro: {type(erro).__name__}", None
        linhas.append(avaliar_investigacao(id_alerta, decisao, chamadas, time.perf_counter() - inicio))
    return pd.DataFrame(linhas)


def resumo(tabelas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Uma linha por padrão: taxa de acerto, cobertura e custo médios."""
    return pd.DataFrame({
        nome: {
            "acerto (%)": round(100 * t["acertou"].mean(), 0),
            "cobertura média": round(t["cobertura"].mean(), 2),
            "consultas por alerta": round(t["consultas"].mean(), 1),
            "redundantes (total)": int(t["redundantes"].sum()),
            "chamadas ao modelo por alerta": round(pd.to_numeric(t["chamadas_modelo"]).mean(), 1),
            "segundos por alerta": round(t["segundos"].mean(), 1),
        }
        for nome, t in tabelas.items()
    }).T


__all__ = ["criar_plan_execute", "executar_plano", "avaliar", "resumo", "executar_react", "executar_plan_execute"]
