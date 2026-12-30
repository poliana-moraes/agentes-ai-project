# Projeto: Agentes de AI para SOC (Security Operations Center)

Projeto da disciplina **Agentic AI & Tool Calling** (Pos Tech, AI para Engenheiros de Cibersegurança).

O SOC fictício "Órion" recebe alertas **já triados** (veredito, severidade e justificativa). O projeto
constrói, em fases, um agente que **investiga** esses alertas: consulta SIEM, threat intel, CMDB e IAM,
correlaciona as evidências e recomenda uma decisão, com aprovação humana antes de qualquer contenção.

Tudo roda no Google Colab com ferramentas open source: LangGraph e um modelo aberto (`qwen3:8b`) servido pelo Ollama.
Não há uso de APIs pagas.

## Fases

| Fase | Conteúdo | Aula | Notebook | Runtime |
|---|---|---|---|---|
| 1 | Planejamento: guia de decisão, ferramentas, autonomia, padrão e grafo | 1 e 2 | `01_planejamento` | CPU |
| 2 | Ambiente e ferramentas simuladas, investigação manual | 3 | `02_ambiente_e_ferramentas` | GPU T4 |
| 3 | Tool calling: do mecanismo ao primeiro agente em LangGraph | 3 | `03_tool_calling` | GPU T4 |
| 4 | Projeto de ferramentas: descrições, validação, falhas, leitura × efeito, saída estruturada | 4 | `04_projeto_de_ferramentas` | GPU T4 |
| 5 | ReAct × plan-and-execute, avaliados por acerto, cobertura e custo | 5 | `05_react_e_planejamento` | GPU T4 |
| 6 | Autonomia com limites: estado, aprovação humana, parada controlada, memória e política | 6 | `06_autonomia_com_limites` | GPU T4 |

Cada notebook existe em duas versões: `notebooks/NN_nome.ipynb` (com `TODO`s para o aluno) e
`notebooks/solucoes/NN_nome_solucao.ipynb`. Cada fase importa a solução de referência da fase anterior
(`orion/faseN.py`), então o aluno pode pular uma fase sem travar as seguintes.

## Estrutura

```
dados/incidentes.json   8 incidentes sintéticos: alerta triado, "mundo" simulado e gabarito
orion/simulador.py      fontes simuladas (SIEM, threat intel, CMDB, IAM), ações, tickets e injeção de falhas
orion/ambiente.py       instala e inicia o Ollama no Colab e baixa o modelo
orion/esquemas.py       esquemas Pydantic: argumentos das ferramentas, relatório, plano e revisão
orion/avaliacao.py      métricas: acerto, cobertura das consultas mínimas, redundância e custo
orion/fase3.py          referência da fase 3: agente ReAct em LangGraph
orion/fase4.py          referência da fase 4: ferramentas validadas, tratamento de falhas, relator estruturado
orion/fase5.py          referência da fase 5: plan-and-execute e avaliação comparativa
orion/fase6.py          referência da fase 6: checkpointer, interrupt, limite de passos, Store e política
notebooks/              notebooks do aluno; notebooks/solucoes/ com as soluções
scripts/                gerador dos notebooks (uso da professora)
```

## Como usar no Colab

1. Abra o notebook da fase em *Arquivo › Abrir notebook › GitHub* e cole a URL deste repositório.
2. Selecione o runtime indicado na tabela (fase 1 roda em CPU; as demais em **GPU T4**).
3. Execute a seção 0 (configuração). Na primeira vez, o download do modelo leva alguns minutos.

## Dataset

8 incidentes sintéticos que cobrem caminhos diferentes de investigação: C2 confirmado, falso alarme por CDN
legítima, phishing com envio de dados, ferramenta de pentest autorizada, conta privilegiada com fadiga de MFA,
varredura sem sucesso, ransomware em execução e backup legítimo. O gabarito de cada incidente traz a decisão
esperada (`encerrar_benigno`, `conter` ou `escalar`) e as consultas mínimas, usadas na avaliação das fases 4 e 5.

Todos os dados são fictícios: IPs de faixas de documentação (RFC 5737) e domínios `.example` (RFC 2606).

## Para a professora: regerar os notebooks

Os notebooks são gerados a partir de `scripts/nb_*.py`. Em células de código, o trecho entre `### SOLUCAO`,
`### STARTER` e `### FIM` vira a solução ou o `TODO`; células markdown que começam com `<!-- so-solucao -->`
aparecem só na versão de solução.

```
python scripts/gerar_notebooks.py
```

## Versões

`requirements.txt` define versões mínimas. Depois de validar os notebooks no Colab, fixe as versões exatas
com `pip freeze` para que as aulas gravadas continuem reproduzíveis.
