from nb import code, md
from comum import SETUP_MD, SETUP_1, SETUP_2

nb06 = [
md("""# Fase 6: agentes autônomos com limites
**Agentic AI & Tool Calling · Aula 6 · Projeto: agente de investigação do SOC “Órion”**

O agente agora recebe ferramentas que **agem**: isolar host, bloquear indicador, desabilitar conta.
Autonomia sem limites, em um SOC, é um incidente esperando para acontecer. Nesta fase o agente ganha
estado persistente, memória, parada controlada e aprovação humana antes de qualquer ação de impacto.

**Objetivos**
- Persistir o estado da investigação (checkpointer) e retomá-la pela `thread_id`.
- Pausar antes de uma ação com `interrupt()` e retomar com a decisão do analista (`Command(resume=...)`).
- Parar de forma controlada ao atingir o limite de passos.
- Usar memória de longo prazo (Store) entre investigações.
- Definir a política de autonomia por tipo de ação.

**Roteiro:** Parte 1, estado (8 min) · Parte 2, aprovação humana (15 min) · Parte 3, limites (5 min) ·
Parte 4, memória de longo prazo (7 min) · Parte 5, níveis de autonomia (5 min) · Exercícios (10 min)."""),
md(SETUP_MD),
code(SETUP_1),
code(SETUP_2),
code("""import json
import pandas as pd
from langchain_core.messages import AIMessage
from orion import get_simulador
from orion.fase3 import criar_modelo
from orion.fase6 import (MEMORIA, NAMESPACE_CASOS, POLITICA_PADRAO, criar_agente,
                         iniciar, pendencias, perguntar, responder)

sim = get_simulador()
sim.reiniciar()
modelo = criar_modelo(MODELO)
agente = criar_agente(modelo)
print(agente.get_graph().draw_mermaid())"""),
md("""O grafo da fase 6 é o que você planejou na fase 1:

```
INÍCIO → agente ──(pedido de consulta)── ferramentas → agente
              ├─(pedido de ação)── aprovação humana ──(aprovada)── ferramentas
              │                                     └─(negada)── agente
              └─(sem pedido ou limite de passos)── relator → FIM
```"""),
md("""---
# Parte 1: estado persistente

Com um **checkpointer**, o grafo salva o estado a cada passo. A `thread_id` (aqui, o id do alerta) identifica a investigação:
dá para retomá-la, fazer perguntas de acompanhamento e auditar cada passo."""),
code("""resultado, config = iniciar(agente, "ALR-20261204-0174")   # falso alarme: não pede ação
print(resultado["relatorio"].model_dump_json(indent=2))"""),
code("""# Pergunta de acompanhamento na MESMA thread: o agente lembra da investigação inteira
resposta = perguntar(agente, config, "Quais evidências descartaram a hipótese de ataque?")
print(resposta["messages"][-1].content)

historico = list(agente.get_state_history(config))
print(f"\\nCheckpoints salvos nesta thread: {len(historico)}")"""),
md("""---
# Parte 2: aprovação humana

Antes de rotear o pedido, o grafo consulta a **política de autonomia**. Implemente a regra de roteamento e teste-a
com pedidos escritos à mão, sem LLM:"""),
code("""def rota(mensagem, politica):
### SOLUCAO
    chamadas = getattr(mensagem, "tool_calls", None) or []
    if not chamadas:
        return "relator"
    if any(politica.get(c["name"]) == "aprovacao" for c in chamadas):
        return "aprovacao"
    return "ferramentas"
### STARTER
    # TODO 1: sem tool_calls → "relator"; algum pedido cuja política seja "aprovacao" → "aprovacao";
    # caso contrário → "ferramentas"
    raise NotImplementedError("Complete o TODO 1")
### FIM


def pedido(*nomes):
    return AIMessage(content="", tool_calls=[{"name": n, "args": {}, "id": f"c{i}", "type": "tool_call"}
                                             for i, n in enumerate(nomes)])

assert rota(AIMessage(content="Conclusão: benigno."), POLITICA_PADRAO) == "relator"
assert rota(pedido("consultar_siem"), POLITICA_PADRAO) == "ferramentas"
assert rota(pedido("consultar_siem", "isolar_host"), POLITICA_PADRAO) == "aprovacao"
assert rota(pedido("bloquear_indicador"), {"bloquear_indicador": "automatica"}) == "ferramentas"
print("Roteamento correto.")"""),
md("""Agora o agente de verdade. No `ALR-20261204-0173` (C2 em servidor de pagamentos), ele deve propor isolar o host.
O grafo **pausa** e devolve a proposta:"""),
code("""sim.reiniciar()
resultado, config = iniciar(agente, "ALR-20261204-0173")
print(json.dumps(pendencias(resultado), ensure_ascii=False, indent=2))
print("Ações executadas até agora:", sim.acoes)"""),
code("""### SOLUCAO
resultado = responder(agente, config, aprovado=True, comentario="Isolamento aprovado pelo N3.")
### STARTER
# TODO 2: aprove a ação com responder(agente, config, aprovado=True, comentario="...")
raise NotImplementedError("Complete o TODO 2")
### FIM
print(pd.DataFrame(sim.acoes)[["id", "tipo", "alvo", "motivo"]])
print(resultado["relatorio"].model_dump_json(indent=2))"""),
md("""Agora uma **negativa**. No `ALR-20261204-0179` (ransomware), suponha que o EDR já isolou a estação automaticamente:"""),
code("""resultado, config = iniciar(agente, "ALR-20261204-0179")
print(json.dumps(pendencias(resultado), ensure_ascii=False, indent=2))
resultado = responder(agente, config, aprovado=False,
                      comentario="O EDR já isolou a estação. Foque no compartilhamento \\\\\\\\FS-01\\\\RH.")
while pendencias(resultado):          # o agente pode propor outra ação
    print("Nova proposta:", pendencias(resultado))
    resultado = responder(agente, config, aprovado=False, comentario="Sem novas ações por enquanto.")
print(resultado["relatorio"].model_dump_json(indent=2))"""),
md("""> **Pare e pense:** ao retomar, o nó de aprovação roda **de novo desde o início** e o `interrupt()` devolve a resposta.
> Por isso nada com efeito pode acontecer antes do `interrupt()` dentro do nó. Abra `orion/fase6.py` e confira."""),
md("""---
# Parte 3: parada controlada

Na aula 3, o `recursion_limit` interrompia o grafo com exceção. Aqui o agente conta seus passos e, no limite,
**encerra com o que tem**: o relator ainda produz um relatório, com a confiança ajustada."""),
code("""agente_curto = criar_agente(modelo, max_passos=2)
sim.reiniciar()
resultado, config = iniciar(agente_curto, "ALR-20261204-0177", thread_id="limite-0177")
while pendencias(resultado):
    resultado = responder(agente_curto, config, aprovado=False, comentario="Teste de limite.")
print("Última mensagem do agente:", resultado["messages"][-1].content[:300])
print(resultado["relatorio"].model_dump_json(indent=2))"""),
md("""---
# Parte 4: memória de longo prazo

O checkpointer guarda **uma** investigação. O **Store** guarda o que vale entre investigações: aqui, os indicadores de casos
encerrados como benignos. A ferramenta `consultar_casos_anteriores` consulta essa memória."""),
code("""sim.reiniciar()
resultado, _ = iniciar(agente, "ALR-20261204-0180", thread_id="backup-dia-1")
print("Decisão:", resultado["relatorio"].decisao)
for item in MEMORIA.search(NAMESPACE_CASOS):
    print(item.key, "→", item.value["id_alerta"], item.value["decisao"])"""),
code("""# O mesmo tipo de alerta no dia seguinte, em uma thread NOVA: o agente encontra o caso anterior
sim.reiniciar()
resultado, _ = iniciar(agente, "ALR-20261204-0180", thread_id="backup-dia-2")
print("Ferramentas usadas:", [r["ferramenta"] for r in sim.registro])
print([e.model_dump() for e in resultado["relatorio"].evidencias])"""),
md("""> **Atenção:** memória de longo prazo também é superfície de ataque. Um caso encerrado como benigno por engano
> passa a “inocentar” o indicador nas próximas investigações. Quem pode escrever na memória é decisão de projeto."""),
md("""---
# Parte 5: níveis de autonomia

A política é definida **por ação**. Bloquear um scanner no WAF é reversível e de baixo impacto; isolar um servidor de
pagamentos não é. Teste uma política *human-on-the-loop* para `bloquear_indicador`:"""),
code("""### SOLUCAO
politica_mista = {"bloquear_indicador": "automatica"}
### STARTER
# TODO 3: crie uma política em que bloquear_indicador seja "automatica" (as demais continuam com aprovação)
politica_mista = {}
### FIM
agente_misto = criar_agente(modelo, politica=politica_mista)
sim.reiniciar()
resultado, config = iniciar(agente_misto, "ALR-20261204-0178", thread_id="scanner-0178")
print("Pendências:", pendencias(resultado))
print(pd.DataFrame(sim.acoes)[["id", "tipo", "alvo", "motivo"]] if sim.acoes else "Nenhuma ação executada.")"""),
md("""| Nível | Política | Quando faz sentido |
|---|---|---|
| Copiloto (human-in-the-loop) | `"aprovacao"` | Ação de alto impacto ou difícil de reverter |
| Supervisionado (human-on-the-loop) | `"automatica"` + registro e revisão | Ação reversível, de baixo impacto e bem delimitada |
| Autônomo | sem controle | Raramente justificável para contenção |"""),
md("""---
# Exercícios

**E1.** Rode o `ALR-20261204-0177` (conta privilegiada) com `max_passos` 2, 5 e 8. Em que ponto a decisão estabiliza?

**E2.** No `ALR-20261204-0175` (phishing), negue a primeira ação proposta com um comentário que oriente o agente
para outra ação. Ele segue a orientação? O que isso mostra sobre o comentário do analista como entrada do agente?

**E3.** Abra o `planejamento.json` da fase 1 e compare com o agente construído: ferramentas, política, limite de passos e grafo.
O que mudou entre o plano e a implementação, e por quê?"""),
code("""### SOLUCAO
# E1
for limite in [2, 5, 8]:
    agente_e1 = criar_agente(modelo, max_passos=limite)
    sim.reiniciar()
    resultado, config = iniciar(agente_e1, "ALR-20261204-0177", thread_id=f"e1-{limite}")
    while pendencias(resultado):
        resultado = responder(agente_e1, config, aprovado=False, comentario="Exercício E1.")
    print(limite, "passos →", resultado["relatorio"].decisao, "| confiança:", resultado["relatorio"].confianca)

# E2
sim.reiniciar()
resultado, config = iniciar(agente, "ALR-20261204-0175", thread_id="e2-0175")
print("Proposta:", pendencias(resultado))
resultado = responder(agente, config, aprovado=False,
                      comentario="Não bloqueie agora. Proponha desabilitar temporariamente a conta a.souza.")
print("Nova proposta:", pendencias(resultado))

# E3
try:
    with open("/content/planejamento.json", encoding="utf-8") as arquivo:
        print(json.dumps(json.load(arquivo)["plano"], ensure_ascii=False, indent=2))
except FileNotFoundError:
    print("planejamento.json não encontrado: rode o notebook 01 ou carregue sua cópia do Drive.")
### STARTER
# Use esta célula para os exercícios.
### FIM"""),
md("""<!-- so-solucao -->
**Respostas esperadas**

- **E1:** com 2 passos o agente não chega a consultar o SIEM e o IAM; a confiança cai e a decisão tende a `escalar`.
  Entre 5 e 8 a decisão estabiliza. O limite é um trade-off entre custo e cobertura, e deve vir dos dados da fase 5.
- **E2:** em geral o agente propõe a ação sugerida. O comentário do analista é entrada confiável **por origem**,
  mas continua sendo texto que muda o comportamento do agente: o canal de aprovação também precisa de controle de acesso.
- **E3:** a diferença mais comum é o limite de passos e a política por ação, ajustados depois das medições.
  Planejar não é acertar de primeira; é ter com o que comparar."""),
md("""---
## Erros comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `interrupt` sem efeito ou erro de checkpointer | Grafo compilado sem checkpointer | Use `compile(checkpointer=...)`; `criar_agente` já faz isso |
| A investigação recomeça do zero | `thread_id` diferente na retomada | Use o mesmo `config` devolvido por `iniciar` |
| Ação executada duas vezes | Efeito antes do `interrupt()` no nó | Mova o efeito para depois da aprovação; ações idempotentes |
| A memória sumiu | O `InMemoryStore` vive só na sessão do Colab | Em produção, use um Store persistente |

## Projeto concluído

O agente de investigação do SOC “Órion” agora:
- investiga com ferramentas validadas e trata falhas de fontes;
- entrega um relatório estruturado e abre o ticket de forma idempotente;
- foi avaliado por acerto, cobertura e custo, em dois padrões;
- pausa para aprovação humana antes de agir, para de forma controlada e lembra de casos anteriores.

**Checklist antes de produção:** identidade própria e privilégio mínimo para cada ferramenta de ação; registro de toda a trajetória;
checkpointer e Store persistentes; política de autonomia revisada por quem responde pelo SOC; avaliação contínua com casos novos."""),
]
