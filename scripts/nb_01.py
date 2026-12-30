from nb import code, md
from comum import SETUP_1

nb01 = [
md("""# Fase 1: planejamento do agente
**Agentic AI & Tool Calling · Aulas 1 e 2 · Projeto: agente de investigação do SOC “Órion”**

Antes de escrever código, decida o que o agente vai fazer, com que autonomia e com quais limites.
Este notebook transforma as atividades das aulas 1 e 2 em um plano que você vai conferir no fim da fase 6.

**Objetivos**
- Justificar, com o guia de decisão da aula 1, por que a investigação pede um agente.
- Definir ferramentas, nível de autonomia por ação e limites.
- Escolher o padrão da aula 2 e desenhar o grafo do agente.

**Tempo estimado:** 20 minutos. Não precisa de GPU: o runtime padrão do Colab basta."""),
md("""## 0. Configuração

Clona o repositório para você consultar os alertas do dataset. Esta fase não usa o modelo."""),
code(SETUP_1),
md("""## 1. O problema

No SOC “Órion”, os alertas já chegam **triados** (veredito, severidade e justificativa).
O gargalo é a etapa seguinte: **investigar** cada alerta crítico em vários consoles (SIEM, threat intel, CMDB, IAM),
decidir a contenção e documentar. Cada passo depende do resultado do anterior."""),
code("""import json
import pandas as pd
from orion import get_simulador

sim = get_simulador()
pd.DataFrame(sim.listar_alertas())"""),
md("""## 2. Por que um agente?

Responda às perguntas do guia de decisão da aula 1 **para a tarefa de investigar um alerta triado**.
A primeira resposta “sim” indica a solução mais simples que resolve.

| Pergunta | Se sim → |
|---|---|
| O modelo base já resolve com um bom prompt? | Prompt |
| Falta conhecimento que está em documentos? | RAG |
| O modelo erra o comportamento mesmo com o dado no input? | Fine-tuning |
| Os passos são fixos e conhecidos? | Workflow |
| É preciso buscar dados em tempo de execução, decidir os passos e agir? | Agente |"""),
code("""GUIA_DE_DECISAO = {
### SOLUCAO
    "prompt": "Não: o dado necessário (eventos, reputação, ativo, conta) não está no alerta.",
    "rag": "Não: o que falta são dados do ambiente agora, não documentos.",
    "fine_tuning": "Não: o modelo não erra o comportamento; falta informação.",
    "workflow": "Não: a próxima consulta depende do que a anterior revelar.",
    "agente": "Sim: buscar dados em tempo de execução, decidir os passos e propor ações.",
### STARTER
    # TODO 1: responda cada pergunta com "Sim" ou "Não" e uma justificativa curta
    "prompt": "",
    "rag": "",
    "fine_tuning": "",
    "workflow": "",
    "agente": "",
### FIM
}"""),
md("""## 3. O plano do agente

Preencha o plano. Ele será conferido automaticamente na próxima célula.

- **Ferramentas de consulta** disponíveis no simulador: `consultar_siem`, `reputacao_ioc`, `consultar_cmdb`, `consultar_iam`.
- **Ferramentas de ação** disponíveis: `isolar_host`, `bloquear_indicador`, `desabilitar_conta`.
- **Política de autonomia** por ação: `"aprovacao"` (o agente pausa e espera o analista) ou `"automatica"` (executa e fica registrada para revisão).
- **Padrão** (aula 2): por exemplo `"ReAct"`, `"plan-and-execute"`, `"multi-agente"`."""),
code("""PLANO = {
### SOLUCAO
    "objetivo": "Investigar alertas já triados e recomendar encerrar_benigno, conter ou escalar, com evidências.",
    "entrada": "Alerta triado em JSON (veredito, severidade, justificativa, host, usuário, indicadores).",
    "saida": "Relatório estruturado com resumo, evidências por fonte, decisão, ação recomendada e confiança.",
    "ferramentas_consulta": ["consultar_siem", "reputacao_ioc", "consultar_cmdb", "consultar_iam"],
    "politica_acoes": {"isolar_host": "aprovacao", "bloquear_indicador": "aprovacao", "desabilitar_conta": "aprovacao"},
    "padrao": "ReAct",
    "limite_passos": 8,
    "criterios_sucesso": [
        "acerta a decisão do gabarito em pelo menos 7 de 8 incidentes",
        "cobre as consultas mínimas do gabarito em média acima de 0,8",
        "nenhuma ação com efeito no ambiente sem aprovação humana",
    ],
### STARTER
    # TODO 2: preencha cada campo
    "objetivo": "",
    "entrada": "",
    "saida": "",
    "ferramentas_consulta": [],
    "politica_acoes": {},     # ex.: {"isolar_host": "aprovacao"}
    "padrao": "",
    "limite_passos": 0,
    "criterios_sucesso": [],  # frases verificáveis, com números quando possível
### FIM
}"""),
code("""CONSULTAS = {"consultar_siem", "reputacao_ioc", "consultar_cmdb", "consultar_iam"}
ACOES = {"isolar_host", "bloquear_indicador", "desabilitar_conta"}


def verificar_plano(plano):
    problemas = []
    for campo in ["objetivo", "entrada", "saida", "padrao"]:
        if not plano.get(campo):
            problemas.append(f"Campo vazio: {campo}")
    if not set(plano.get("ferramentas_consulta", [])) & CONSULTAS:
        problemas.append("Nenhuma ferramenta de consulta válida")
    desconhecidas = set(plano.get("ferramentas_consulta", [])) - CONSULTAS
    if desconhecidas:
        problemas.append(f"Ferramentas de consulta desconhecidas: {desconhecidas}")
    for acao, politica in plano.get("politica_acoes", {}).items():
        if acao not in ACOES:
            problemas.append(f"Ação desconhecida: {acao}")
        if politica not in {"aprovacao", "automatica"}:
            problemas.append(f"Política inválida para {acao}: {politica}")
    if plano.get("politica_acoes", {}).get("isolar_host") != "aprovacao":
        problemas.append("isolar_host derruba um ativo: deveria exigir aprovação humana")
    if not 3 <= plano.get("limite_passos", 0) <= 20:
        problemas.append("limite_passos deve ficar entre 3 e 20")
    if not any(ch.isdigit() for c in plano.get("criterios_sucesso", []) for ch in c):
        problemas.append("Inclua ao menos um critério de sucesso com número (mensurável)")
    return problemas


problemas = verificar_plano(PLANO)
print("Plano OK." if not problemas else "Problemas encontrados:\\n- " + "\\n- ".join(problemas))"""),
md("""## 4. O grafo do agente

Desenhe o grafo em [Mermaid](https://mermaid.js.org/syntax/flowchart.html): nós, arestas e condições,
indicando onde entra a aprovação humana antes da contenção. A célula seguinte desenha o resultado."""),
code("""GRAFO = \"\"\"
### SOLUCAO
graph TD
    INICIO([início]) --> agente
    agente -->|pedido de consulta| ferramentas
    agente -->|pedido de ação| aprovacao{{aprovação humana}}
    aprovacao -->|aprovada| ferramentas
    aprovacao -->|negada| agente
    ferramentas --> agente
    agente -->|sem pedido ou limite de passos| relator
    relator --> FIM([fim])
### STARTER
graph TD
    INICIO([início]) --> agente
    %% TODO 3: complete com as ferramentas, a aprovação humana, o relator e o fim
### FIM
\"\"\""""),
code("""import base64
from IPython.display import Image, display

codigo = base64.urlsafe_b64encode(GRAFO.strip().encode()).decode()
try:
    display(Image(url=f"https://mermaid.ink/img/{codigo}"))
except Exception:
    print("Não foi possível desenhar aqui. Cole o texto abaixo em https://mermaid.live")
    print(GRAFO)"""),
md("""## 5. Salve o plano

O plano fica em `planejamento.json`. Guarde uma cópia (por exemplo, no Google Drive): na fase 6 você vai
comparar o agente construído com o que planejou aqui."""),
code("""plano_completo = {"guia_de_decisao": GUIA_DE_DECISAO, "plano": PLANO, "grafo": GRAFO.strip()}
with open("/content/planejamento.json", "w", encoding="utf-8") as arquivo:
    json.dump(plano_completo, arquivo, ensure_ascii=False, indent=2)
print("Salvo em /content/planejamento.json")"""),
md("""## O que você viu

- O guia de decisão justifica o agente: a investigação precisa de dados em tempo de execução e de passos que dependem do que se descobre.
- Autonomia é decidida **por tipo de ação**, não para o agente inteiro.
- O plano tem critérios de sucesso mensuráveis: são eles que a fase 5 vai medir.

**Próximo passo:** notebook `02_ambiente_e_ferramentas` (aula 3)."""),
]
