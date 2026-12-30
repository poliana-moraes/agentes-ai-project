from nb import code, md
from comum import SETUP_MD, SETUP_1, SETUP_2

nb05 = [
md("""# Fase 5: ReAct e planejamento
**Agentic AI & Tool Calling · Aula 5 · Projeto: agente de investigação do SOC “Órion”**

Dois padrões da aula 2 para o mesmo problema. O **ReAct** decide um passo de cada vez; o **plan-and-execute**
escreve o plano inteiro, executa e revisa. Qual é melhor para o SOC “Órion”? A resposta vem de métricas,
não de opinião.

**Objetivos**
- Implementar o plan-and-execute em LangGraph, com planejador, executor e revisor.
- Avaliar os dois padrões nos 8 incidentes: acerto, cobertura das consultas mínimas e custo.
- Interpretar as diferenças a partir das trajetórias.

**Roteiro:** Parte 1, linha de base ReAct (10 min) · Parte 2, plan-and-execute (20 min) ·
Parte 3, comparação (10 min) · Parte 4, agentevals (opcional) · Exercícios (10 min).

> A avaliação dos 8 incidentes leva alguns minutos por padrão na T4. Para testar rápido, use `IDS = IDS[:3]`."""),
md(SETUP_MD),
code(SETUP_1),
code(SETUP_2),
code("""import json
from functools import partial
import pandas as pd
from orion import get_simulador
from orion.fase3 import criar_modelo

sim = get_simulador()
modelo = criar_modelo(MODELO)
IDS = [a["id"] for a in sim.listar_alertas()]"""),
md("""## As métricas

| Métrica | O que mede | Como |
|---|---|---|
| Acerto | A decisão do relatório é a do gabarito? | `decisao == gabarito["decisao"]` |
| Cobertura | A trajetória passou pelas evidências necessárias? | Fração das `consultas_minimas` feitas |
| Redundantes | Consultas repetidas | Mesma ferramenta com o mesmo argumento |
| Custo | Chamadas ao modelo e tempo | Contagem e cronômetro |

Acerto sem cobertura é sorte: o agente pode acertar a decisão sem ter olhado a evidência que a justifica."""),
md("""---
# Parte 1: linha de base, o ReAct da fase 4"""),
code("""from orion.fase4 import criar_agente
from orion.fase5 import avaliar, executar_react

agente_react = criar_agente(modelo)
tabela_react = avaliar(partial(executar_react, agente_react), IDS)
tabela_react"""),
md("""---
# Parte 2: plan-and-execute

Três papéis, três nós:

```
INÍCIO → planejador (LLM) → executor (código) → revisor (LLM) ──(concluir?)── não → executor
                                                              └─ sim → relator (LLM) → FIM
```

O executor **não usa LLM**: executa o plano com as ferramentas validadas da fase 4. É a variação mais barata do padrão.

### 2.1 O plano é um esquema"""),
code("""from orion.esquemas import Plano, Revisao, PassoPlano

print(json.dumps(Plano.model_json_schema()["$defs"]["PassoPlano"]["properties"], ensure_ascii=False, indent=2))"""),
md("""### 2.2 O executor é código

Um plano escrito à mão, sem LLM, para ver o executor funcionando. Note que a consulta repetida é ignorada
e o argumento inválido vira um erro registrado, sem derrubar nada."""),
code("""from orion.fase5 import executar_plano

sim.reiniciar()
plano_manual = [
    {"ferramenta": "reputacao_ioc", "argumento": "198.51.100.77", "motivo": "o IP é malicioso?"},
    {"ferramenta": "consultar_siem", "argumento": "SRV-PAY-02", "motivo": "o que o host fez?"},
    {"ferramenta": "consultar_siem", "argumento": "srv-pay-02", "motivo": "repetida"},
    {"ferramenta": "consultar_cmdb", "argumento": "servidor de pagamentos", "motivo": "argumento inválido"},
]
for passo in executar_plano(plano_manual, []):
    print(passo["ferramenta"], passo["argumento"], "→", str(passo["resultado"])[:90])"""),
md("""### 2.3 O grafo"""),
code("""from typing import TypedDict
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from orion.esquemas import RelatorioInvestigacao
from orion.fase4 import PROMPT_RELATOR
from orion.fase5 import PROMPT_PLANEJADOR, PROMPT_REVISOR, _contexto, _json

MAX_REVISOES = 2


class EstadoPlano(TypedDict, total=False):
    id_alerta: str
    plano: list[dict]
    executados: list[dict]
    revisoes: int
    chamadas_modelo: int
    relatorio: RelatorioInvestigacao | None


planejador_llm = modelo.with_structured_output(Plano)
revisor_llm = modelo.with_structured_output(Revisao)
relator_llm = modelo.with_structured_output(RelatorioInvestigacao)


def planejador(estado):
    alerta = sim.alerta(estado["id_alerta"])
### SOLUCAO
    plano = planejador_llm.invoke([SystemMessage(PROMPT_PLANEJADOR), HumanMessage(_json(alerta))])
    return {"plano": [p.model_dump() for p in plano.passos], "executados": [], "revisoes": 0, "chamadas_modelo": 1}
### STARTER
    # TODO 1: chame planejador_llm com o PROMPT_PLANEJADOR (SystemMessage) e o alerta em JSON
    # (HumanMessage(_json(alerta))). Devolva: "plano" (lista de dicts: p.model_dump()),
    # "executados" vazio, "revisoes" 0 e "chamadas_modelo" 1.
    raise NotImplementedError("Complete o TODO 1")
### FIM


def executor(estado):
    return {"executados": executar_plano(estado["plano"], estado["executados"]), "plano": []}


def revisor(estado):
    revisao = revisor_llm.invoke([SystemMessage(PROMPT_REVISOR), HumanMessage(_contexto(estado))])
    atualizacao = {"revisoes": estado["revisoes"] + 1, "chamadas_modelo": estado["chamadas_modelo"] + 1}
    if not revisao.concluir and estado["revisoes"] < MAX_REVISOES:
        atualizacao["plano"] = [p.model_dump() for p in revisao.novos_passos]
    return atualizacao


def rota_revisao(estado):
### SOLUCAO
    return "executor" if estado.get("plano") else "relator"
### STARTER
    # TODO 2: volte para o "executor" se o revisor deixou passos novos em estado["plano"];
    # caso contrário, siga para o "relator"
    raise NotImplementedError("Complete o TODO 2")
### FIM


def relator(estado):
    relatorio = relator_llm.invoke([SystemMessage(PROMPT_RELATOR), HumanMessage(_contexto(estado))])
    return {"relatorio": relatorio, "chamadas_modelo": estado["chamadas_modelo"] + 1}


grafo = StateGraph(EstadoPlano)
for nome, funcao in [("planejador", planejador), ("executor", executor), ("revisor", revisor), ("relator", relator)]:
    grafo.add_node(nome, funcao)
grafo.add_edge(START, "planejador")
grafo.add_edge("planejador", "executor")
grafo.add_edge("executor", "revisor")
grafo.add_conditional_edges("revisor", rota_revisao, ["executor", "relator"])
grafo.add_edge("relator", END)
agente_pe = grafo.compile()
print(agente_pe.get_graph().draw_mermaid())"""),
md("""### 2.4 Uma investigação"""),
code("""sim.reiniciar()
resultado = agente_pe.invoke({"id_alerta": "ALR-20261204-0173"}, {"recursion_limit": 25})

print("Revisões:", resultado["revisoes"], "| chamadas ao modelo:", resultado["chamadas_modelo"])
for passo in resultado["executados"]:
    print(f"- {passo['ferramenta']}({passo['argumento']}): {passo['motivo']}")
print(resultado["relatorio"].model_dump_json(indent=2))"""),
md("""> **Pare e pense:** o plano é um artefato. Ele pode ser registrado, auditado e até aprovado por um humano
> **antes** de qualquer consulta. No ReAct, a sequência só existe depois que aconteceu."""),
md("""---
# Parte 3: comparação"""),
code("""from orion.fase5 import executar_plan_execute, resumo

tabela_pe = avaliar(partial(executar_plan_execute, agente_pe), IDS)
display(tabela_pe)
resumo({"ReAct": tabela_react, "Plan-and-execute": tabela_pe})"""),
code("""# Onde os dois padrões divergiram
comparacao = tabela_react[["alerta", "esperada", "decisao", "cobertura"]].merge(
    tabela_pe[["alerta", "decisao", "cobertura"]], on="alerta", suffixes=("_react", "_pe"))
divergentes = comparacao[(comparacao["decisao_react"] != comparacao["decisao_pe"]) |
                         (comparacao["cobertura_react"] != comparacao["cobertura_pe"])]
divergentes"""),
md("""**Para discutir**
- Qual padrão acertou mais? E qual teve **cobertura** maior? Os dois rankings coincidem?
- Qual custou menos chamadas ao modelo? Por que o plan-and-execute tende a ser mais previsível no custo?
- Em qual tipo de incidente o ReAct leva vantagem? (Dica: quando uma descoberta muda o rumo da investigação.)
- Modelos pequenos variam entre execuções mesmo com temperatura 0: rode duas vezes antes de concluir."""),
md("""---
# Parte 4 (opcional): avaliação de trajetória com `agentevals`

O pacote open source `agentevals` compara a trajetória do agente (a sequência de chamadas de ferramenta)
com uma trajetória de referência. No modo `superset`, o agente precisa ter feito **pelo menos** as chamadas da referência.
Aqui a referência vem das consultas mínimas do gabarito."""),
code("""!pip install -q agentevals
from agentevals.trajectory.match import create_trajectory_match_evaluator
from orion.esquemas import ARGUMENTO_DA_FERRAMENTA
from orion.fase4 import investigar


def trajetoria_de_referencia(id_alerta):
    chamadas = []
    for minima in sim.gabarito(id_alerta)["consultas_minimas"]:
        ferramenta, valor = minima.split(":", 1)
        chamadas.append({"function": {"name": ferramenta,
                                      "arguments": json.dumps({ARGUMENTO_DA_FERRAMENTA[ferramenta]: valor})}})
    return [{"role": "user", "content": "Investigue o alerta."},
            {"role": "assistant", "content": "", "tool_calls": chamadas}]


avaliador = create_trajectory_match_evaluator(trajectory_match_mode="superset", tool_args_match_mode="ignore")
for id_alerta in IDS[:3]:
    resultado = investigar(agente_react, id_alerta)
    nota = avaliador(outputs=resultado["messages"], reference_outputs=trajetoria_de_referencia(id_alerta))
    print(id_alerta, nota["score"])"""),
md("""`tool_args_match_mode="ignore"` compara só os nomes das ferramentas. Troque para `"exact"` e veja o efeito
de diferenças de grafia (`SRV-PAY-02` × `srv-pay-02`). A métrica de cobertura do `orion.avaliacao` normaliza esses valores."""),
md("""---
# Exercícios

**E1.** Recrie o plan-and-execute com `MAX_REVISOES = 0` (sem revisão) e avalie de novo. A cobertura caiu? Em quais alertas?

**E2.** Escolha um alerta em que os padrões divergiram e compare as trajetórias: qual consulta um fez e o outro não?
Por que essa consulta mudou a decisão?

**E3.** Com os tempos médios medidos, estime quanto tempo cada padrão levaria para investigar 200 alertas críticos por dia
na mesma T4. O que isso diz sobre usar um modelo menor no executor ou no revisor?"""),
code("""### SOLUCAO
from orion.fase5 import criar_plan_execute

# E1
agente_sem_revisao = criar_plan_execute(modelo, max_revisoes=0)
tabela_sem_revisao = avaliar(partial(executar_plan_execute, agente_sem_revisao), IDS)
display(resumo({"P&E com revisão": tabela_pe, "P&E sem revisão": tabela_sem_revisao}))

# E2: trajetórias lado a lado de um alerta divergente
id_divergente = divergentes.iloc[0]["alerta"] if len(divergentes) else IDS[0]
investigar(agente_react, id_divergente)
print("ReAct:", [r["ferramenta"] for r in sim.registro])
executar_plan_execute(agente_pe, id_divergente)
print("P&E:  ", [r["ferramenta"] for r in sim.registro])

# E3
for nome, tabela in {"ReAct": tabela_react, "Plan-and-execute": tabela_pe}.items():
    horas = tabela["segundos"].mean() * 200 / 3600
    print(f"{nome}: {horas:.1f} h por dia para 200 alertas")
### STARTER
# Use esta célula para os exercícios.
# Dica: from orion.fase5 import criar_plan_execute
### FIM"""),
md("""<!-- so-solucao -->
**Respostas esperadas**

- **E1:** sem revisão, o agente fica preso ao primeiro plano. A cobertura cai nos incidentes em que uma descoberta
  pede outra consulta (por exemplo, o hash que aparece no SIEM do ALR-0173 ou a conta criada no ALR-0177).
- **E2:** a divergência quase sempre está em uma consulta de contexto (CMDB ou IAM) que um padrão julgou desnecessária.
  É a evidência que separa “atividade autorizada” de “ataque” nos falsos alarmes.
- **E3:** a ordem de grandeza mostra que custo por alerta é decisão de arquitetura. No plan-and-execute, o executor
  já não usa LLM; o revisor e o relator são candidatos naturais a um modelo menor."""),
md("""---
## Erros comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `OutputParserException` no planejador | O modelo não seguiu o esquema `Plano` | Rode de novo; reduza o número máximo de passos |
| Plano com valores que não estão no alerta | O planejador inventou hosts ou indicadores | O executor registra o erro; reforce no prompt “só valores do alerta” |
| Avaliação muito lenta | 8 alertas × 2 padrões na T4 | Use `IDS[:3]` para testar e rode a avaliação completa uma vez |

## O que você viu

- ReAct e plan-and-execute resolvem o mesmo problema com custos, previsibilidade e auditabilidade diferentes.
- Avaliação de agente olha a **trajetória**, não só a resposta: cobertura das consultas mínimas.
- O plano explícito é um ponto de controle, o que importa na aula 6.

**Próxima aula:** autonomia com limites: estado, parada controlada e aprovação humana antes da contenção.
A aula 6 parte de `orion/fase4.py`."""),
]
