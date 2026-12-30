"""Células comuns a todos os notebooks."""

SETUP_MD = """## 0. Configuração do ambiente

Execute as duas células abaixo **antes da aula**. A primeira clona o projeto e instala as dependências;
a segunda instala o Ollama e baixa o modelo (cerca de 5 GB). O runtime precisa ser **GPU T4**
(menu *Ambiente de execução › Alterar o tipo de ambiente de execução*).

> Dica: para não baixar o modelo a cada sessão, monte o Google Drive e passe
> `pasta_modelos="/content/drive/MyDrive/ollama-models"` para `iniciar_ollama`."""

SETUP_1 = """# Clona o repositório do projeto e instala as dependências
REPO_URL = "https://github.com/poliana-moraes/agentes-ai-project.git"

import os, sys
if not os.path.exists("/content/agentes-ai-project"):
    !git clone -q {REPO_URL} /content/agentes-ai-project
%cd /content/agentes-ai-project
!pip install -q -r requirements.txt
sys.path.insert(0, "/content/agentes-ai-project")"""

SETUP_2 = """# Instala e inicia o Ollama e baixa o modelo (qwen3:8b por padrão)
from orion.ambiente import iniciar_ollama, testar_modelo, OLLAMA_URL

MODELO = iniciar_ollama()
print("Teste do modelo:", testar_modelo(MODELO))"""

