from nb import code, md
from comum import SETUP_MD, SETUP_1, SETUP_2

# =====================================================================
# Notebook 02: ambiente e ferramentas simuladas
# =====================================================================
nb02 = [
md("""# Fase 2: ambiente e ferramentas simuladas
**Agentic AI & Tool Calling · Aula 3 · Projeto: agente de investigação do SOC “Órion”**

Nesta fase você prepara o ambiente e conhece as quatro fontes de dados que o agente vai consultar.
Antes de deixar um modelo decidir, você mesmo faz a investigação: é a forma mais rápida de entender
o que o agente precisa fazer.

**Objetivos**
- Subir um modelo aberto com suporte a tool calling no Colab.
- Conhecer o dataset de incidentes e as ferramentas simuladas (SIEM, threat intel, CMDB, IAM).
- Investigar um alerta manualmente e registrar a trajetória.

**Tempo estimado:** 15 minutos (sem contar o download do modelo)."""),
md(SETUP_MD),
code("""# Confere a GPU disponível
!nvidia-smi --query-gpu=name,memory.total --format=csv"""),
code(SETUP_1),
code(SETUP_2),
md("""## 1. O dataset de incidentes

Cada incidente tem três partes:

| Parte | Conteúdo | Quem vê |
|---|---|---|
| `alerta` | O alerta já triado: veredito, severidade e justificativa | O agente (é a entrada) |
| `mundo` | O que SIEM, threat intel, CMDB e IAM devolvem para esse incidente | O agente, só por meio das ferramentas |
| `gabarito` | Decisão esperada e consultas mínimas | Ninguém durante a investigação; usado na avaliação da aula 5 |

Todos os dados são fictícios: IPs de faixas de documentação (RFC 5737) e domínios `.example`."""),
code("""import json
import pandas as pd
from orion import get_simulador

sim = get_simulador()
pd.DataFrame(sim.listar_alertas())"""),
code("""# O alerta triado que abre o caso da disciplina
alerta = sim.alerta("ALR-20261204-0173")
print(json.dumps(alerta, ensure_ascii=False, indent=2))"""),
md("""## 2. As ferramentas simuladas

| Ferramenta | Entrada | Devolve |
|---|---|---|
| `consultar_siem(host, janela_horas=24)` | Nome do host | Eventos do host na janela (processos, conexões, logins) |
| `reputacao_ioc(indicador)` | IP, domínio ou hash SHA-256 | Classificação, confiança e categorias |
| `consultar_cmdb(host)` | Nome do host | Função, criticidade, dono e ambiente do ativo |
| `consultar_iam(usuario)` | Login | Área, grupos, privilégio e MFA |

Todas são **somente leitura**. As ferramentas que agem no ambiente (bloquear, isolar) chegam nas aulas 4 e 6,
com validação e aprovação humana."""),
code("""print(json.dumps(sim.reputacao_ioc("198.51.100.77"), ensure_ascii=False, indent=2))"""),
code("""print(json.dumps(sim.consultar_siem("SRV-PAY-02"), ensure_ascii=False, indent=2))"""),
code("""print(json.dumps(sim.consultar_cmdb("SRV-PAY-02"), ensure_ascii=False, indent=2))
print(json.dumps(sim.consultar_iam("m.costa"), ensure_ascii=False, indent=2))"""),
code("""# Um indicador que não existe também é uma resposta válida
print(sim.reputacao_ioc("8.8.8.8"))"""),
md("""## 3. Exercício: você é o agente

Investigue o alerta **ALR-20261204-0174** usando apenas as ferramentas acima.
Decida entre `encerrar_benigno`, `conter` ou `escalar` e anote as evidências.

Observe: **a próxima consulta depende do resultado da anterior?** É exatamente isso que justifica um agente."""),
code("""sim.limpar_registro()
alerta = sim.alerta("ALR-20261204-0174")
print(json.dumps(alerta, ensure_ascii=False, indent=2))

### SOLUCAO
print(sim.reputacao_ioc("203.0.113.20"))   # CDN legítima: reduz a suspeita
print(sim.consultar_siem("WKS-MKT-14"))    # instalador assinado logo após o download
print(sim.consultar_iam("j.silva"))        # usuária autorizada a instalar software
decisao = "encerrar_benigno"
### STARTER
# TODO: chame as ferramentas necessárias, na ordem que fizer sentido para você
decisao = ""  # encerrar_benigno, conter ou escalar
### FIM"""),
code("""# A trajetória que você percorreu: é isso que o agente vai produzir na fase 3
pd.DataFrame(sim.registro)"""),
code("""# Compare com o gabarito
print("Sua decisão:", decisao)
print(json.dumps(sim.gabarito("ALR-20261204-0174"), ensure_ascii=False, indent=2))"""),
md("""## O que você viu

- O modelo roda localmente no Colab, sem API paga.
- O agente não acessa o dataset diretamente: só enxerga o que as ferramentas devolvem.
- Você precisou de 2 a 3 consultas, e a escolha de cada uma dependeu do resultado anterior.

**Próximo passo:** notebook `03_tool_calling`, em que o modelo faz essa investigação por você."""),
]

# =====================================================================
# Notebook 03: tool calling
# =====================================================================
nb03 = [
md("""# Fase 3: tool calling, do mecanismo ao primeiro agente
**Agentic AI & Tool Calling · Aula 3 · Projeto: agente de investigação do SOC “Órion”**

**Objetivos**
- Implementar o ciclo de tool calling sem framework: o modelo pede, a aplicação executa.
- Construir o mesmo agente em LangGraph, com estado, nós e aresta condicional.
- Comparar o grafo explícito com o agente pronto (`create_agent`).

**Roteiro:** Parte 1, mecanismo sem framework (15 min) · Parte 2, LangGraph (20 min) ·
Parte 3, `create_agent` (5 min) · Exercícios (10 min).

Células com `TODO` são para você completar. A versão `_solucao` deste notebook tem as respostas."""),
md(SETUP_MD),
code(SETUP_1),
code(SETUP_2),
code("""import json
import requests
from orion import get_simulador, para_json

sim = get_simulador()"""),
md("""---
# Parte 1: tool calling sem framework

Uma ferramenta, para o modelo, é só uma descrição: **nome**, **o que faz** e **parâmetros em JSON Schema**.
O modelo nunca executa nada: ele devolve um *pedido de chamada*, e quem executa é o seu código."""),
md("""### 1.1 Descreva a ferramenta"""),
code("""ESQUEMA_REPUTACAO = {
    "type": "function",
    "function": {
        "name": "reputacao_ioc",
        "description": "Consulta a reputação de um indicador (IP, domínio ou hash SHA-256) em fontes de threat intel.",
### SOLUCAO
        "parameters": {
            "type": "object",
            "properties": {
                "indicador": {"type": "string", "description": "O IP, o domínio ou o hash SHA-256 a consultar."}
            },
            "required": ["indicador"],
        },
### STARTER
        # TODO 1: descreva os parâmetros em JSON Schema: um objeto com a propriedade
        # "indicador" (string, obrigatória) e uma descrição clara dela.
        "parameters": {},
### FIM
    },
}"""),
md("""### 1.2 Peça ao modelo e inspecione a resposta"""),
code("""def chat(mensagens, ferramentas=None):
    \"\"\"Uma chamada direta à API do Ollama, sem framework.\"\"\"
    corpo = {"model": MODELO, "messages": mensagens, "stream": False,
             "think": False, "options": {"temperature": 0}}
    if ferramentas:
        corpo["tools"] = ferramentas
    resposta = requests.post(f"{OLLAMA_URL}/api/chat", json=corpo, timeout=300)
    resposta.raise_for_status()
    return resposta.json()["message"]

mensagens = [{"role": "user", "content": "O IP 198.51.100.77 é malicioso?"}]
resposta = chat(mensagens, [ESQUEMA_REPUTACAO])
print(json.dumps(resposta, ensure_ascii=False, indent=2))"""),
md("""Observe a resposta: `content` vazio e um campo `tool_calls` com o nome da ferramenta e os argumentos.
**O modelo pediu; não executou.** Nenhum dado de threat intel foi consultado até agora."""),
md("""### 1.3 Execute a ferramenta e devolva o resultado"""),
code("""mensagens.append(resposta)

### SOLUCAO
for chamada in resposta.get("tool_calls", []):
    nome = chamada["function"]["name"]
    argumentos = chamada["function"]["arguments"]
    resultado = sim.reputacao_ioc(**argumentos)
    mensagens.append({"role": "tool", "tool_name": nome, "content": para_json(resultado)})
### STARTER
# TODO 2: para cada pedido em resposta["tool_calls"], execute sim.reputacao_ioc com os
# argumentos pedidos e anexe o resultado como uma mensagem com role "tool"
# (campos: "role", "tool_name" e "content", com o resultado em JSON via para_json).
### FIM

final = chat(mensagens, [ESQUEMA_REPUTACAO])
print(final["content"])"""),
md("""### 1.4 O ciclo completo

Com mais de uma ferramenta e mais de um passo, o código vira um laço: chamar o modelo, executar o que ele pedir,
devolver o resultado e repetir até ele responder sem pedir ferramenta, ou até o limite de passos."""),
code("""ESQUEMA_SIEM = {
    "type": "function",
    "function": {
        "name": "consultar_siem",
        "description": "Busca no SIEM os eventos de um host (processos, conexões, logins, alterações) em uma janela de tempo.",
        "parameters": {
            "type": "object",
            "properties": {
                "host": {"type": "string", "description": "Nome do host, por exemplo SRV-PAY-02."},
                "janela_horas": {"type": "integer", "description": "Quantas horas para trás consultar. Padrão: 24."},
            },
            "required": ["host"],
        },
    },
}

FUNCOES = {"reputacao_ioc": sim.reputacao_ioc, "consultar_siem": sim.consultar_siem}
PROMPT = ("Você é um analista N2 do SOC Órion. Use as ferramentas para investigar o alerta. "
          "Ao final, responda com a decisão (encerrar_benigno, conter ou escalar) e as evidências.")


def executar_ferramenta(chamada):
    \"\"\"A aplicação executa o pedido. É aqui que entram validações e controles.\"\"\"
    nome = chamada["function"]["name"]
    argumentos = chamada["function"]["arguments"]
    if isinstance(argumentos, str):
        argumentos = json.loads(argumentos)
    if nome not in FUNCOES:
        return nome, {"erro": f"ferramenta desconhecida: {nome}"}
    try:
        return nome, FUNCOES[nome](**argumentos)
    except TypeError as erro:
        return nome, {"erro": f"argumentos inválidos: {erro}"}


def ciclo(pergunta, esquemas, max_passos=6):
    mensagens = [{"role": "system", "content": PROMPT}, {"role": "user", "content": pergunta}]
    for passo in range(1, max_passos + 1):
        resposta = chat(mensagens, esquemas)
        mensagens.append(resposta)
### SOLUCAO
        chamadas = resposta.get("tool_calls") or []
        if not chamadas:
            print(f"[passo {passo}] resposta final:\\n{resposta['content']}")
            return mensagens
        for chamada in chamadas:
            nome, resultado = executar_ferramenta(chamada)
            print(f"[passo {passo}] {nome}({chamada['function']['arguments']})")
            mensagens.append({"role": "tool", "tool_name": nome, "content": para_json(resultado)})
### STARTER
        # TODO 3: se a resposta não tiver tool_calls, imprima o conteúdo final e retorne
        # as mensagens. Caso contrário, execute cada chamada com executar_ferramenta e
        # anexe cada resultado como mensagem "tool".
        raise NotImplementedError("Complete o TODO 3")
### FIM
    print("Limite de passos atingido sem resposta final.")
    return mensagens


sim.limpar_registro()
alerta = sim.alerta("ALR-20261204-0173")
historico = ciclo("Investigue este alerta triado:\\n" + json.dumps(alerta, ensure_ascii=False),
                  [ESQUEMA_REPUTACAO, ESQUEMA_SIEM])"""),
md("""> **Pare e pense**
> - Este laço é o padrão **ReAct** da aula 2, escrito à mão.
> - `max_passos` é a **condição de parada**: sem ela, um modelo confuso fica em ciclo indefinidamente.
> - `executar_ferramenta` é onde a **aplicação** controla o que o modelo pediu. Validações e permissões ficam aqui, nunca no prompt."""),
md("""---
# Parte 2: o mesmo agente em LangGraph

O LangGraph assume as partes repetitivas: gerar o JSON Schema, executar as chamadas e controlar o ciclo.
Você descreve o agente como um **grafo**: estado, nós e arestas."""),
md("""### 2.1 Ferramentas com `@tool`

O decorador gera o JSON Schema a partir da assinatura e da docstring da função."""),
code("""from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool


@tool(parse_docstring=True)
def reputacao_ioc(indicador: str) -> dict:
    \"\"\"Consulta a reputação de um indicador (IP, domínio ou hash SHA-256) em fontes de threat intel.

    Args:
        indicador: O IP, o domínio ou o hash SHA-256 a consultar.
    \"\"\"
    return sim.reputacao_ioc(indicador)


@tool(parse_docstring=True)
def consultar_siem(host: str, janela_horas: int = 24) -> dict:
    \"\"\"Busca no SIEM os eventos de um host (processos, conexões, logins, alterações) em uma janela de tempo.

    Args:
        host: Nome do host, por exemplo SRV-PAY-02.
        janela_horas: Quantas horas para trás consultar, a partir do alerta. Padrão: 24.
    \"\"\"
    return sim.consultar_siem(host, janela_horas)


### SOLUCAO
@tool(parse_docstring=True)
def consultar_cmdb(host: str) -> dict:
    \"\"\"Consulta na CMDB a função, a criticidade, o dono e o ambiente de um ativo.

    Args:
        host: Nome do host, por exemplo SRV-PAY-02.
    \"\"\"
    return sim.consultar_cmdb(host)


@tool(parse_docstring=True)
def consultar_iam(usuario: str) -> dict:
    \"\"\"Consulta no IAM a área, os grupos, se a conta é privilegiada e o uso de MFA de um usuário.

    Args:
        usuario: Login do usuário, por exemplo m.costa.
    \"\"\"
    return sim.consultar_iam(usuario)
### STARTER
# TODO 4: crie as ferramentas consultar_cmdb(host) e consultar_iam(usuario) seguindo o
# mesmo padrão: @tool(parse_docstring=True), tipos nos parâmetros e docstring com Args.
### FIM


FERRAMENTAS = [consultar_siem, reputacao_ioc, consultar_cmdb, consultar_iam]

# O esquema gerado é o mesmo que você escreveu à mão na Parte 1
print(json.dumps(convert_to_openai_tool(reputacao_ioc), ensure_ascii=False, indent=2))"""),
md("""### 2.2 O modelo com as ferramentas"""),
code("""from langchain_ollama import ChatOllama

modelo = ChatOllama(model=MODELO, temperature=0, reasoning=False)
modelo_com_ferramentas = modelo.bind_tools(FERRAMENTAS)

resposta = modelo_com_ferramentas.invoke("Qual a criticidade do host SRV-PAY-02?")
print(resposta.tool_calls)   # o mesmo pedido da Parte 1, agora com id, name e args"""),
md("""### 2.3 O grafo

É o grafo da aula 2: o nó `agente` chama o LLM, o nó `ferramentas` executa os pedidos,
e a aresta condicional decide entre continuar o ciclo ou terminar.

```
INÍCIO → agente ──(tem pedido de chamada?)── sim → ferramentas → agente
                                           └─ não → FIM
```"""),
code("""from langchain_core.messages import SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from orion.fase3 import PROMPT_SISTEMA, mensagem_inicial


def no_agente(estado: MessagesState):
    mensagens = [SystemMessage(PROMPT_SISTEMA)] + estado["messages"]
    return {"messages": [modelo_com_ferramentas.invoke(mensagens)]}


grafo = StateGraph(MessagesState)
### SOLUCAO
grafo.add_node("agente", no_agente)
grafo.add_node("ferramentas", ToolNode(FERRAMENTAS))
grafo.add_edge(START, "agente")
grafo.add_conditional_edges("agente", tools_condition, {"tools": "ferramentas", "__end__": END})
grafo.add_edge("ferramentas", "agente")
### STARTER
# TODO 5: monte o grafo
#  - nó "agente" com a função no_agente
#  - nó "ferramentas" com ToolNode(FERRAMENTAS)
#  - aresta de START para "agente"
#  - aresta condicional depois de "agente" usando tools_condition
#    (ela devolve "tools" ou "__end__": mapeie para "ferramentas" e END)
#  - aresta de "ferramentas" de volta para "agente"
### FIM
agente = grafo.compile()

print(agente.get_graph().draw_mermaid())   # cole em https://mermaid.live para ver o desenho"""),
md("""### 2.4 Investigue o alerta

`stream_mode="updates"` mostra cada passo à medida que acontece: qual nó rodou e o que ele produziu."""),
code("""sim.limpar_registro()
entrada = {"messages": [mensagem_inicial("ALR-20261204-0173")]}

for passo in agente.stream(entrada, {"recursion_limit": 20}, stream_mode="updates"):
    for no, saida in passo.items():
        print(f"\\n===== nó: {no} =====")
        for mensagem in saida["messages"]:
            mensagem.pretty_print()"""),
code("""# A trajetória registrada pelo simulador, comparada às consultas mínimas do gabarito
import pandas as pd
display(pd.DataFrame(sim.registro))
print("Consultas mínimas esperadas:", sim.gabarito("ALR-20261204-0173")["consultas_minimas"])"""),
md("""---
# Parte 3: o agente pronto (`create_agent`)

Para o caso padrão, a LangChain monta esse mesmo grafo em uma linha. Use o grafo explícito quando
precisar de controle: um nó de aprovação humana, por exemplo, como na aula 6."""),
code("""from langchain.agents import create_agent

agente_pronto = create_agent(model=modelo, tools=FERRAMENTAS, system_prompt=PROMPT_SISTEMA)
resultado = agente_pronto.invoke({"messages": [mensagem_inicial("ALR-20261204-0173")]}, {"recursion_limit": 20})
print(resultado["messages"][-1].content)"""),
md("""---
# Exercícios

**E1.** Rode o agente da Parte 2 nos alertas `ALR-20261204-0174` e `ALR-20261204-0180`, dois falsos alarmes.
A decisão bate com o gabarito? Quantas consultas ele fez em cada um?

**E2.** Rode o agente com `recursion_limit=3`. O que acontece e por quê? Por que esse erro é um controle, e não um defeito?

**E3 (desafio).** Conte, em uma investigação, quantas chamadas ao modelo e quantas chamadas de ferramenta aconteceram.
Compare com a triagem, que é uma única chamada."""),
code("""### SOLUCAO
from orion.fase3 import investigar

# E1
for id_alerta in ["ALR-20261204-0174", "ALR-20261204-0180"]:
    resultado = investigar(agente, id_alerta)
    print(f"\\n### {id_alerta}\\n{resultado['messages'][-1].content}")
    print("Consultas feitas:", len(sim.registro), "| gabarito:", sim.gabarito(id_alerta)["decisao"])

# E2: o grafo para com GraphRecursionError antes de concluir
from langgraph.errors import GraphRecursionError
try:
    investigar(agente, "ALR-20261204-0173", limite_passos=3)
except GraphRecursionError as erro:
    print("\\nE2:", type(erro).__name__, "- o limite interrompeu o ciclo antes da conclusão.")

# E3
from langchain_core.messages import AIMessage, ToolMessage
resultado = investigar(agente, "ALR-20261204-0173")
chamadas_modelo = sum(isinstance(m, AIMessage) for m in resultado["messages"])
chamadas_ferramenta = sum(isinstance(m, ToolMessage) for m in resultado["messages"])
print(f"\\nE3: {chamadas_modelo} chamadas ao modelo e {chamadas_ferramenta} chamadas de ferramenta.")
### STARTER
# Use esta célula para os exercícios.
# Dica: from orion.fase3 import investigar
### FIM"""),
md("""<!-- so-solucao -->
**Respostas esperadas**

- **E1:** os dois casos devem terminar em `encerrar_benigno`. A reputação legítima do indicador é a evidência
  principal; a CMDB (backup documentado) ou o IAM (usuária autorizada) confirmam. Modelos pequenos podem variar:
  se a decisão divergir, observe qual evidência ele deixou de consultar.
- **E2:** o grafo lança `GraphRecursionError`. O limite de passos é a condição de parada do agente: em produção,
  é melhor interromper uma investigação do que deixar o agente em ciclo consumindo recursos.
- **E3:** uma investigação típica tem de 3 a 5 chamadas ao modelo, contra 1 da triagem. É o custo da autonomia visto na aula 1."""),
md("""---
## Erros comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `ConnectionError` em `localhost:11434` | O Ollama parou (a sessão do Colab reiniciou) | Rode de novo as células da seção 0 |
| `does not support tools` | O modelo escolhido não tem suporte a tool calling | Use `qwen3:8b` ou outro modelo com a etiqueta *tools* no Ollama |
| O modelo escreve o JSON da chamada no texto em vez de `tool_calls` | Modelo pequeno demais ou ferramenta mal descrita | Confira o esquema; teste um modelo maior |
| Erro sobre o parâmetro `reasoning` no `ChatOllama` | Versão antiga do `langchain-ollama` | Atualize o pacote ou remova o parâmetro |
| `GraphRecursionError` | O agente atingiu o limite de passos | Esperado em E2; nos demais casos, veja em que passo ele repetiu consultas |

## O que você viu

- Tool calling é um contrato: o modelo **pede** com base em uma descrição; a **aplicação** executa e controla.
- O ciclo ReAct é um laço com condição de parada, escrito à mão ou como grafo.
- Em LangGraph, o agente é estado + nós + aresta condicional, e o `create_agent` monta esse grafo padrão.

**Próxima aula:** projetar ferramentas que o modelo usa bem: descrições, validação de parâmetros, erros e saída estruturada.
A aula 4 parte de `orion/fase3.py`, a solução de referência desta fase."""),
]

