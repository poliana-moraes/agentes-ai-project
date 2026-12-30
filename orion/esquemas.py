"""Esquemas Pydantic do agente (fase 4 em diante).

Ficam fora dos módulos de LangChain para poderem ser testados e reaproveitados:
- argumentos das ferramentas, com validação e normalização;
- o relatório estruturado da investigação;
- o plano usado pelo padrão plan-and-execute (fase 5).
"""

from __future__ import annotations

import ipaddress
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

PADRAO_HOST = re.compile(r"^[A-Z]{2,4}-[A-Z0-9]+(-[A-Z0-9]+)*$")       # SRV-PAY-02, DC-01, WKS-MKT-14
PADRAO_USUARIO = re.compile(r"^[a-z0-9][a-z0-9._-]{1,39}$")             # m.costa, adm.p.rocha, svc_web
PADRAO_DOMINIO = re.compile(r"^(?=.{4,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,63}$")
PADRAO_SHA256 = re.compile(r"^[a-f0-9]{64}$")

Decisao = Literal["encerrar_benigno", "conter", "escalar"]
NomeConsulta = Literal["consultar_siem", "reputacao_ioc", "consultar_cmdb", "consultar_iam"]


def tipo_indicador(valor: str) -> str:
    """Classifica um indicador como ip, hash ou dominio; levanta ValueError se não for nenhum."""
    try:
        ipaddress.ip_address(valor)
        return "ip"
    except ValueError:
        pass
    if PADRAO_SHA256.fullmatch(valor):
        return "hash"
    if PADRAO_DOMINIO.fullmatch(valor):
        return "dominio"
    raise ValueError("indicador inválido: use um IP, um domínio ou um hash SHA-256")


# ------------------------------------------------------------------ argumentos
class ArgsHost(BaseModel):
    host: str = Field(description="Nome do host no inventário, por exemplo SRV-PAY-02.")

    @field_validator("host")
    @classmethod
    def _host(cls, valor: str) -> str:
        valor = valor.strip().upper()
        if not PADRAO_HOST.fullmatch(valor):
            raise ValueError("host fora do padrão do inventário (exemplo: SRV-PAY-02)")
        return valor


class ArgsSiem(ArgsHost):
    janela_horas: int = Field(24, ge=1, le=168, description="Horas para trás a consultar, de 1 a 168. Padrão: 24.")


class ArgsIndicador(BaseModel):
    indicador: str = Field(description="Um IP, um domínio ou um hash SHA-256.")

    @field_validator("indicador")
    @classmethod
    def _indicador(cls, valor: str) -> str:
        valor = valor.strip().lower()
        tipo_indicador(valor)
        return valor


class ArgsUsuario(BaseModel):
    usuario: str = Field(description="Login do usuário, por exemplo m.costa.")

    @field_validator("usuario")
    @classmethod
    def _usuario(cls, valor: str) -> str:
        valor = valor.strip().lower()
        if not PADRAO_USUARIO.fullmatch(valor):
            raise ValueError("login inválido (exemplo: m.costa)")
        return valor


class _Motivo(BaseModel):
    motivo: str = Field(min_length=10, max_length=300, description="Por que a ação é necessária, citando a evidência.")


class ArgsIsolarHost(ArgsHost, _Motivo):
    pass


class ArgsBloquear(_Motivo):
    indicador: str = Field(description="IP ou domínio a bloquear. Hash não é bloqueável no perímetro.")

    @field_validator("indicador")
    @classmethod
    def _bloqueavel(cls, valor: str) -> str:
        valor = valor.strip().lower()
        if tipo_indicador(valor) == "hash":
            raise ValueError("hash não pode ser bloqueado no perímetro: bloqueie o IP ou o domínio")
        return valor


class ArgsDesabilitar(ArgsUsuario, _Motivo):
    pass


# ----------------------------------------------------------------- relatório
class Evidencia(BaseModel):
    fonte: Literal["SIEM", "threat_intel", "CMDB", "IAM", "memoria"] = Field(description="De qual ferramenta veio a evidência.")
    descricao: str = Field(description="O fato observado, em uma frase.")


class RelatorioInvestigacao(BaseModel):
    """Relatório final da investigação de um alerta triado."""

    resumo: str = Field(description="O que aconteceu, em até 3 frases.")
    evidencias: list[Evidencia] = Field(min_length=1, description="Somente fatos devolvidos pelas ferramentas.")
    decisao: Decisao = Field(description="encerrar_benigno, conter ou escalar.")
    acao_recomendada: str = Field(description="O que o analista deve aprovar ou fazer.")
    confianca: Literal["alta", "media", "baixa"] = Field(description="Confiança na decisão, dadas as evidências.")


# --------------------------------------------------------- plan-and-execute
class PassoPlano(BaseModel):
    ferramenta: NomeConsulta = Field(description="Ferramenta de consulta a usar.")
    argumento: str = Field(description="O host, o indicador ou o usuário a consultar.")
    motivo: str = Field(description="O que se espera descobrir com esta consulta.")


class Plano(BaseModel):
    passos: list[PassoPlano] = Field(min_length=1, max_length=6, description="Consultas, na ordem de execução.")


class Revisao(BaseModel):
    concluir: bool = Field(description="True se as evidências já bastam para decidir.")
    novos_passos: list[PassoPlano] = Field(default_factory=list, max_length=3,
                                           description="Consultas adicionais, se concluir for False.")
    justificativa: str = Field(description="Por que concluir ou continuar.")


ARGUMENTO_DA_FERRAMENTA = {
    "consultar_siem": "host",
    "reputacao_ioc": "indicador",
    "consultar_cmdb": "host",
    "consultar_iam": "usuario",
}
