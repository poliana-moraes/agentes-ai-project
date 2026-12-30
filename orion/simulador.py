"""Simulador das fontes de dados do SOC Órion.

Simula, de forma determinística, as quatro fontes que o agente de investigação
consulta: SIEM, threat intel (reputação), CMDB e IAM. Os dados vêm de
``dados/incidentes.json``: cada incidente traz o alerta triado, o "mundo"
(o que cada fonte devolve) e o gabarito usado na avaliação da aula 5.

As funções de consulta são somente leitura. As ações (isolar host, bloquear
indicador, desabilitar conta) e o registro de ticket só alteram o estado em
memória do simulador e são idempotentes. Tudo devolve dicionários
serializáveis em JSON. Cada chamada fica registrada em ``registro``, o que
permite reconstruir e avaliar a trajetória do agente.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

CAMINHO_PADRAO = Path(__file__).resolve().parent.parent / "dados" / "incidentes.json"


class SimuladorOrion:
    """Fontes de dados simuladas do SOC Órion."""

    def __init__(self, caminho: str | Path = CAMINHO_PADRAO) -> None:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
        self.decisoes_possiveis: list[str] = dados["decisoes_possiveis"]
        self._incidentes = {inc["alerta"]["id"]: inc for inc in dados["incidentes"]}
        self._siem: list[dict] = []
        self._reputacao: dict[str, dict] = {}
        self._cmdb: dict[str, dict] = {}
        self._iam: dict[str, dict] = {}
        for inc in dados["incidentes"]:
            mundo = inc["mundo"]
            self._siem.extend(mundo.get("siem", []))
            self._reputacao.update({k.strip().lower(): v for k, v in mundo.get("reputacao", {}).items()})
            self._cmdb.update({k.strip().upper(): v for k, v in mundo.get("cmdb", {}).items()})
            self._iam.update({k.strip().lower(): v for k, v in mundo.get("iam", {}).items()})
        self.registro: list[dict] = []
        self.acoes: list[dict] = []
        self.tickets: dict[str, dict] = {}
        self._falhas: dict[str, int] = {}

    # ------------------------------------------------------------------ alertas
    def listar_alertas(self) -> list[dict]:
        """Resumo de todos os alertas triados disponíveis."""
        return [
            {"id": a["id"], "host": a["host"], "severidade": a["severidade"], "evento": a["evento"]}
            for a in (inc["alerta"] for inc in self._incidentes.values())
        ]

    def alerta(self, id_alerta: str) -> dict:
        """Alerta triado completo (a entrada do agente)."""
        return dict(self._incidentes[id_alerta]["alerta"])

    def gabarito(self, id_alerta: str) -> dict:
        """Decisão esperada e consultas mínimas. Não deve ser exposto ao agente."""
        return dict(self._incidentes[id_alerta]["gabarito"])

    # ------------------------------------------------------------ ferramentas
    def consultar_siem(self, host: str, janela_horas: float = 24) -> dict:
        """Eventos do SIEM de um host nas últimas ``janela_horas`` horas."""
        self._verificar_falha("consultar_siem")
        host_n = str(host).strip().upper()
        eventos = [
            e for e in self._siem
            if e["host"].upper() == host_n and e["horas_antes"] <= float(janela_horas)
        ]
        eventos = sorted(eventos, key=lambda e: e["horas_antes"], reverse=True)
        resultado = {"host": host_n, "janela_horas": float(janela_horas), "total": len(eventos), "eventos": eventos}
        self._registrar("consultar_siem", {"host": host, "janela_horas": janela_horas}, resultado)
        return resultado

    def reputacao_ioc(self, indicador: str) -> dict:
        """Reputação de um IP, domínio ou hash SHA-256 em threat intel."""
        self._verificar_falha("reputacao_ioc")
        chave = str(indicador).strip().lower()
        info = self._reputacao.get(chave)
        resultado = {"indicador": chave, "encontrado": info is not None}
        resultado.update(info or {"classificacao": "desconhecido"})
        self._registrar("reputacao_ioc", {"indicador": indicador}, resultado)
        return resultado

    def consultar_cmdb(self, host: str) -> dict:
        """Função, criticidade, dono e ambiente de um ativo na CMDB."""
        self._verificar_falha("consultar_cmdb")
        host_n = str(host).strip().upper()
        info = self._cmdb.get(host_n)
        resultado = {"host": host_n, "encontrado": info is not None, **(info or {})}
        self._registrar("consultar_cmdb", {"host": host}, resultado)
        return resultado

    def consultar_iam(self, usuario: str) -> dict:
        """Área, grupos, privilégio e MFA de um usuário no IAM."""
        self._verificar_falha("consultar_iam")
        usuario_n = str(usuario).strip().lower()
        info = self._iam.get(usuario_n)
        resultado = {"usuario": usuario_n, "encontrado": info is not None, **(info or {})}
        self._registrar("consultar_iam", {"usuario": usuario}, resultado)
        return resultado


    # ------------------------------------------------------------ ações (efeito)
    def isolar_host(self, host: str, motivo: str) -> dict:
        """Isola um host da rede (simulado). Idempotente."""
        return self._executar_acao("isolar_host", {"host": str(host).strip().upper()}, motivo)

    def bloquear_indicador(self, indicador: str, motivo: str) -> dict:
        """Bloqueia um IP ou domínio no perímetro (simulado). Idempotente."""
        return self._executar_acao("bloquear_indicador", {"indicador": str(indicador).strip().lower()}, motivo)

    def desabilitar_conta(self, usuario: str, motivo: str) -> dict:
        """Desabilita uma conta no IAM (simulado). Idempotente."""
        return self._executar_acao("desabilitar_conta", {"usuario": str(usuario).strip().lower()}, motivo)

    def _executar_acao(self, tipo: str, alvo: dict, motivo: str) -> dict:
        chave = tipo + ":" + json.dumps(alvo, sort_keys=True)
        for acao in self.acoes:
            if acao["chave"] == chave:
                return {**acao, "status": "ja_executada"}
        acao = {"id": f"ACT-{len(self.acoes) + 1:04d}", "tipo": tipo, "alvo": alvo, "motivo": motivo,
                "chave": chave, "momento": datetime.now().isoformat(timespec="seconds")}
        self.acoes.append(acao)
        self._registrar(tipo, {**alvo, "motivo": motivo}, {"encontrado": True})
        return {**acao, "status": "executada"}

    def registrar_ticket(self, id_alerta: str, decisao: str, resumo: str) -> dict:
        """Abre o ticket da investigação. Idempotente: um ticket por alerta."""
        if id_alerta in self.tickets:
            return {**self.tickets[id_alerta], "status": "ja_existente"}
        if decisao not in self.decisoes_possiveis:
            raise ValueError(f"decisão inválida: {decisao}")
        ticket = {"ticket": f"TCK-{len(self.tickets) + 1:04d}", "id_alerta": id_alerta,
                  "decisao": decisao, "resumo": resumo}
        self.tickets[id_alerta] = ticket
        return {**ticket, "status": "criado"}

    # ------------------------------------------------------- falhas simuladas
    def injetar_falha(self, ferramenta: str, vezes: int = 1) -> None:
        """Faz as próximas ``vezes`` chamadas da ferramenta falharem com TimeoutError."""
        self._falhas[ferramenta] = vezes

    def _verificar_falha(self, ferramenta: str) -> None:
        restantes = self._falhas.get(ferramenta, 0)
        if restantes > 0:
            self._falhas[ferramenta] = restantes - 1
            raise TimeoutError(f"{ferramenta}: a fonte de dados não respondeu (falha simulada)")

    # ------------------------------------------------------------- registro
    def _registrar(self, ferramenta: str, argumentos: dict, resultado: dict) -> None:
        self.registro.append({
            "momento": datetime.now().isoformat(timespec="seconds"),
            "ferramenta": ferramenta,
            "argumentos": argumentos,
            "encontrado": resultado.get("encontrado", resultado.get("total", 0) > 0),
        })

    def limpar_registro(self) -> None:
        self.registro.clear()

    def reiniciar(self) -> None:
        """Limpa registro, ações, tickets e falhas: começa uma investigação do zero."""
        self.registro.clear()
        self.acoes.clear()
        self.tickets.clear()
        self._falhas.clear()


_SIMULADOR: SimuladorOrion | None = None


def get_simulador() -> SimuladorOrion:
    """Instância única do simulador, compartilhada pelos notebooks e módulos."""
    global _SIMULADOR
    if _SIMULADOR is None:
        _SIMULADOR = SimuladorOrion()
    return _SIMULADOR


def para_json(obj: Any) -> str:
    """Serializa resultados de ferramentas para devolver ao modelo."""
    return json.dumps(obj, ensure_ascii=False)
