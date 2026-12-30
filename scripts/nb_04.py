from nb import code, md
from comum import SETUP_MD, SETUP_1, SETUP_2

nb04 = [
md("""# Fase 4: projetando ferramentas
**Agentic AI & Tool Calling · Aula 4 · Projeto: agente de investigação do SOC “Órion”**

Na fase 3 as ferramentas funcionaram porque estavam bem descritas e ninguém passou argumentos errados.
Agora vamos projetá-las para o mundo real: descrições que o modelo usa bem, argumentos validados,
falhas que não derrubam o agente e uma saída estruturada que outro sistema consegue consumir.

**Objetivos**
- Medir o efeito da descrição da ferramenta na escolha do modelo.
- Validar e normalizar argumentos com Pydantic.
- Transformar falhas de fontes em erros que o agente consegue tratar.
- Separar consultas de ações com efeito e produzir o relatório como saída estruturada.

**Roteiro:** Parte 1, descrições (10 min) · Parte 2, validação (10 min) · Parte 3, falhas (5 min) ·
Parte 4, leitura × efeito (5 min) · Parte 5, saída estruturada (10 min) · Exercícios (10 min)."""),
md(SETUP_MD),
code(SETUP_1),
code(SETUP_2),
code("""import json
import pandas as pd
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.tools import StructuredTool
from orion import get_simulador
from orion.fase3 import criar_modelo, mensagem_inicial

sim = get_simulador()
modelo = criar_modelo(MODELO)"""),
md("""---
# Parte 1: a descrição é a interface

O modelo escolhe a ferramenta lendo **nome e descrição**. Vamos medir isso: as mesmas perguntas,
com ferramentas bem descritas e com ferramentas de nomes e descrições genéricas."""),
code("""PERGUNTAS = [
    ("Qual é a criticidade do host SRV-PAY-02?", "consultar_cmdb"),
    ("A conta m.costa usa MFA?", "consultar_iam"),
    ("O que o host WKS-RH-02 fez nas últimas horas?", "consultar_siem"),
    ("O domínio login-m1crosoft-seguro.example é malicioso?", "reputacao_ioc"),
    ("Quem é o dono do servidor SRV-BKP-01?", "consultar_cmdb"),
    ("A conta adm.p.rocha é privilegiada?", "consultar_iam"),
]


def taxa_de_acerto(ferramentas, nomes_reais=None):
    \"\"\"Pergunta ao modelo e confere se ele escolheu a ferramenta esperada.\"\"\"
    nomes_reais = nomes_reais or {}
    llm = modelo.bind_tools(ferramentas)
    linhas = []
    for pergunta, esperada in PERGUNTAS:
        resposta = llm.invoke(pergunta)
        escolhida = resposta.tool_calls[0]["name"] if resposta.tool_calls else "(nenhuma)"
        linhas.append({"pergunta": pergunta, "esperada": esperada,
                       "escolhida": nomes_reais.get(escolhida, escolhida)})
    tabela = pd.DataFrame(linhas)
    tabela["acertou"] = tabela["esperada"] == tabela["escolhida"]
    print(f"Acerto: {tabela['acertou'].mean():.0%}")
    return tabela"""),
code("""# Ferramentas da fase 4: nome claro e descrição que diz quando usar
from orion.fase4 import FERRAMENTAS, DESCRICOES

print(json.dumps(DESCRICOES, ensure_ascii=False, indent=2))
taxa_de_acerto(FERRAMENTAS)"""),
code("""# As mesmas funções com nomes e descrições genéricos
def generica(nome, funcao, descricao="Consulta dados de segurança."):
    def executar(valor: str) -> dict:
        return funcao(valor)
    return StructuredTool.from_function(executar, name=nome, description=descricao)

ruins = [
    generica("consulta_1", sim.consultar_siem),
    generica("consulta_2", sim.reputacao_ioc),
    generica("consulta_3", sim.consultar_cmdb),
    generica("consulta_4", sim.consultar_iam),
]
NOMES_REAIS = {"consulta_1": "consultar_siem", "consulta_2": "reputacao_ioc",
               "consulta_3": "consultar_cmdb", "consulta_4": "consultar_iam"}
taxa_de_acerto(ruins, NOMES_REAIS)"""),
md("""Agora melhore **só a descrição** da `consulta_3` (a CMDB), mantendo o nome genérico, e meça de novo."""),
code("""### SOLUCAO
ruins[2] = generica("consulta_3", sim.consultar_cmdb,
                    "Consulta na CMDB a função, a criticidade, o dono e o ambiente de um ativo (host).")
### STARTER
# TODO 1: substitua ruins[2] por uma versão com descrição clara, usando generica(nome, funcao, descricao)
### FIM
taxa_de_acerto(ruins, NOMES_REAIS)"""),
md("""> **Pare e pense:** a descrição não é documentação para humanos, é a especificação que o modelo usa para decidir.
> Diga o que a ferramenta faz, **quando usar** e, se houver confusão provável, **quando não usar**."""),
md("""---
# Parte 2: validação de argumentos com Pydantic

Um modelo pode mandar `"servidor de pagamentos"` onde se espera `SRV-PAY-02`, ou uma janela de 5.000 horas.
Os esquemas de `orion/esquemas.py` validam e normalizam os argumentos **antes** de qualquer consulta."""),
code("""from pydantic import ValidationError
from orion.esquemas import ArgsSiem, ArgsIndicador, tipo_indicador

print(ArgsSiem(host=" srv-pay-02 "))            # normalizado para SRV-PAY-02
for argumentos in [{"host": "servidor de pagamentos"}, {"host": "SRV-PAY-02", "janela_horas": 5000}]:
    try:
        ArgsSiem(**argumentos)
    except ValidationError as erro:
        print("Rejeitado:", argumentos, "→", erro.errors()[0]["msg"])"""),
md("""No grafo, o `ToolNode(..., handle_tool_errors=True)` devolve o erro de validação ao modelo como resultado da ferramenta,
em vez de derrubar a execução. Veja sem precisar do LLM, com um pedido de chamada escrito à mão:"""),
code("""from langgraph.prebuilt import ToolNode

pedido_errado = AIMessage(content="", tool_calls=[
    {"name": "consultar_siem", "args": {"host": "servidor de pagamentos"}, "id": "chamada-1", "type": "tool_call"}])
saida = ToolNode(FERRAMENTAS, handle_tool_errors=True).invoke({"messages": [pedido_errado]})
print(saida["messages"][0].content)"""),
md("""Agora escreva você um validador: um indicador precisa ser IP, domínio ou hash SHA-256, sempre em minúsculas.
A função `tipo_indicador` já levanta `ValueError` para valores inválidos."""),
code("""from pydantic import BaseModel, Field, field_validator


class MeuArgsIndicador(BaseModel):
    indicador: str = Field(description="Um IP, um domínio ou um hash SHA-256.")

### SOLUCAO
    @field_validator("indicador")
    @classmethod
    def _validar(cls, valor):
        valor = valor.strip().lower()
        tipo_indicador(valor)
        return valor
### STARTER
    # TODO 2: crie um @field_validator("indicador") que normalize para minúsculas,
    # sem espaços, e chame tipo_indicador(valor) para rejeitar valores inválidos
### FIM


for valor in ["198.51.100.77", " LOGIN-M1CROSOFT-SEGURO.EXAMPLE ", "não sei"]:
    try:
        print("Aceito:", MeuArgsIndicador(indicador=valor).indicador)
    except ValidationError as erro:
        print("Rejeitado:", repr(valor), "→", erro.errors()[0]["msg"])"""),
md("""---
# Parte 3: falhas que não derrubam o agente

Fontes reais ficam indisponíveis. O simulador permite injetar falhas: as ferramentas da fase 4 transformam
o `TimeoutError` em um resultado com **orientação** para o modelo."""),
code("""from orion.fase4 import consultar_cmdb

sim.reiniciar()
sim.injetar_falha("consultar_cmdb", vezes=1)
print(consultar_cmdb.invoke({"host": "SRV-DEV-11"}))   # falha com orientação
print(consultar_cmdb.invoke({"host": "SRV-DEV-11"}))   # a segunda tentativa funciona"""),
md("""| Situação | Exceção | Erro devolvido ao modelo |
|---|---|---|
| Argumento inválido | Derruba o grafo | O modelo corrige o argumento |
| Fonte fora do ar | Derruba o grafo | O modelo tenta de novo ou segue sem a fonte |
| Bug no código da ferramenta | Deve derrubar: é defeito, não dado | Esconderia o defeito |"""),
md("""---
# Parte 4: leitura × efeito

| Tipo | Exemplo | Quem decide executar | Cuidado |
|---|---|---|---|
| Consulta | `consultar_siem` | O modelo | Validação de argumentos |
| Efeito de baixo risco | Abrir ticket | **A aplicação**, depois do relatório | Idempotência |
| Efeito de alto risco | Isolar host | O modelo propõe, **o analista aprova** | Aula 6 |

**Idempotência:** repetir a operação não muda o resultado. Agentes repetem chamadas; ações com efeito precisam aguentar isso."""),
code("""sim.reiniciar()
print(sim.registrar_ticket("ALR-20261204-0173", "conter", "C2 confirmado em servidor crítico."))
print(sim.registrar_ticket("ALR-20261204-0173", "conter", "C2 confirmado em servidor crítico."))  # não duplica"""),
md("""---
# Parte 5: saída estruturada

Um relatório em texto livre não alimenta o SOAR nem o ticket. O nó **relator** converte a investigação em
`RelatorioInvestigacao`, validado pelo Pydantic: a decisão só pode ser `encerrar_benigno`, `conter` ou `escalar`."""),
code("""from orion.esquemas import RelatorioInvestigacao

print(json.dumps(RelatorioInvestigacao.model_json_schema()["properties"], ensure_ascii=False, indent=2)[:1500])"""),
code("""from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import tools_condition
from orion.fase4 import PROMPT_SISTEMA, PROMPT_RELATOR


class EstadoInvestigacao(MessagesState):
    relatorio: RelatorioInvestigacao | None


llm = modelo.bind_tools(FERRAMENTAS)
relator_llm = modelo.with_structured_output(RelatorioInvestigacao)


def no_agente(estado):
    return {"messages": [llm.invoke([SystemMessage(PROMPT_SISTEMA)] + estado["messages"])]}


def no_relator(estado):
    return {"relatorio": relator_llm.invoke([SystemMessage(PROMPT_RELATOR)] + estado["messages"])}


grafo = StateGraph(EstadoInvestigacao)
grafo.add_node("agente", no_agente)
grafo.add_node("ferramentas", ToolNode(FERRAMENTAS, handle_tool_errors=True))
grafo.add_edge(START, "agente")
grafo.add_edge("ferramentas", "agente")
### SOLUCAO
grafo.add_node("relator", no_relator)
grafo.add_conditional_edges("agente", tools_condition, {"tools": "ferramentas", "__end__": "relator"})
grafo.add_edge("relator", END)
### STARTER
# TODO 3: adicione o nó "relator" (função no_relator), a aresta condicional depois de "agente"
# (tools_condition: "tools" → "ferramentas", "__end__" → "relator") e a aresta de "relator" para END
### FIM
agente = grafo.compile()
print(agente.get_graph().draw_mermaid())"""),
code("""from orion.fase4 import abrir_ticket

sim.reiniciar()
resultado = agente.invoke({"messages": [mensagem_inicial("ALR-20261204-0173")]}, {"recursion_limit": 25})
relatorio = resultado["relatorio"]
print(relatorio.model_dump_json(indent=2))
print(abrir_ticket("ALR-20261204-0173", relatorio))"""),
md("""---
# Exercícios

**E1.** Piore de propósito a descrição de `consultar_iam` para `"Consulta dados do usuário ou do host."` e rode `taxa_de_acerto`.
Que perguntas passaram a errar? Por quê?

**E2.** Investigue `ALR-20261204-0176` (ferramenta de pentest) com a CMDB fora do ar duas vezes:
`investigar(agente, id, falhas={"consultar_cmdb": 2})`. O que muda na decisão e na confiança do relatório?

**E3.** Rode o agente nos 8 alertas e compare a decisão do relatório com o gabarito. Guarde a tabela: ela é a linha de base da aula 5."""),
code("""### SOLUCAO
from orion.fase4 import investigar, criar_agente, chamadas_ao_modelo
from orion.avaliacao import avaliar_investigacao
import time

# E1
def _iam(usuario: str) -> dict:
    return sim.consultar_iam(usuario)

iam_ambigua = StructuredTool.from_function(_iam, name="consultar_iam",
                                           description="Consulta dados do usuário ou do host.")
taxa_de_acerto([f for f in FERRAMENTAS if f.name != "consultar_iam"] + [iam_ambigua])

# E2
agente_fase4 = criar_agente(modelo)
resultado = investigar(agente_fase4, "ALR-20261204-0176", falhas={"consultar_cmdb": 2})
print(resultado["relatorio"].model_dump_json(indent=2))

# E3
linhas = []
for alerta in sim.listar_alertas():
    inicio = time.perf_counter()
    resultado = investigar(agente_fase4, alerta["id"])
    linhas.append(avaliar_investigacao(alerta["id"], resultado["relatorio"].decisao,
                                       chamadas_ao_modelo(resultado), time.perf_counter() - inicio))
linha_de_base = pd.DataFrame(linhas)
display(linha_de_base)
print(f"Acerto: {linha_de_base['acertou'].mean():.0%}")
### STARTER
# Use esta célula para os exercícios.
# Dicas: from orion.fase4 import investigar, criar_agente, chamadas_ao_modelo
#        from orion.avaliacao import avaliar_investigacao
### FIM"""),
md("""<!-- so-solucao -->
**Respostas esperadas**

- **E1:** as perguntas sobre hosts (criticidade, dono) passam a cair em `consultar_iam` com frequência: a descrição ambígua
  “ou do host” compete com a CMDB. Descrições que se sobrepõem são a causa mais comum de escolha errada.
- **E2:** a primeira chamada falha, a segunda também; o modelo deve seguir sem a CMDB e o relator deve registrar a limitação
  e reduzir a confiança. Sem a CMDB, a evidência de que o host é de laboratório se perde, e a decisão pode virar `escalar`.
  É o comportamento correto: na dúvida, não encerrar.
- **E3:** espere 6 a 8 acertos de 8 com o `qwen3:8b`. Os falsos alarmes (0174, 0176, 0180) são os mais sensíveis a consultas que faltaram."""),
md("""---
## Erros comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `OutputParserException` no relator | O modelo não seguiu o esquema do relatório | Rode de novo; se persistir, simplifique o esquema ou use um modelo maior |
| O modelo repete a mesma consulta | Descrições sobrepostas ou resultado de erro sem orientação | Revise as descrições; devolva erros com orientação |
| `ValidationError` derruba a execução | `ToolNode` sem `handle_tool_errors=True` | Ative o tratamento de erros no `ToolNode` |

## O que você viu

- A descrição da ferramenta decide a escolha do modelo: é especificação, não comentário.
- Validação na fronteira: o Pydantic rejeita e normaliza argumentos antes de tocar a fonte.
- Erros de dados voltam ao modelo; defeitos de código devem aparecer.
- Ações de baixo risco ficam com a aplicação; o relatório estruturado é o contrato com os outros sistemas.

**Próxima aula:** ReAct × plan-and-execute, comparados com as métricas que você começou a medir no E3.
A aula 5 parte de `orion/fase4.py`."""),
]
