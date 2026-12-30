"""Métricas de avaliação do agente (fase 4 em diante). Python puro, sem LangChain.

Comparam uma investigação com o gabarito do incidente:
- acerto da decisão;
- cobertura das consultas mínimas (a trajetória passou pelas evidências necessárias?);
- consultas redundantes (a mesma consulta repetida);
- custo: chamadas ao modelo e tempo.
"""

from __future__ import annotations

from collections import Counter

from .simulador import get_simulador

CONSULTAS = {"consultar_siem", "reputacao_ioc", "consultar_cmdb", "consultar_iam"}


def _chave(item: dict) -> str:
    """Normaliza uma chamada do registro como 'ferramenta:argumento'."""
    args = item["argumentos"]
    valor = args.get("host") or args.get("indicador") or args.get("usuario") or ""
    valor = str(valor).strip()
    valor = valor.upper() if item["ferramenta"] in {"consultar_siem", "consultar_cmdb"} else valor.lower()
    return f"{item['ferramenta']}:{valor}"


def consultas_feitas(registro: list[dict]) -> list[str]:
    return [_chave(r) for r in registro if r["ferramenta"] in CONSULTAS]


def _normalizar_minima(chave: str) -> str:
    ferramenta, valor = chave.split(":", 1)
    valor = valor.upper() if ferramenta in {"consultar_siem", "consultar_cmdb"} else valor.lower()
    return f"{ferramenta}:{valor}"


def cobertura(registro: list[dict], consultas_minimas: list[str]) -> float:
    """Fração das consultas mínimas do gabarito que aparecem na trajetória."""
    feitas = set(consultas_feitas(registro))
    minimas = {_normalizar_minima(c) for c in consultas_minimas}
    return round(len(minimas & feitas) / len(minimas), 2) if minimas else 1.0


def redundantes(registro: list[dict]) -> int:
    """Quantas consultas repetiram exatamente uma consulta anterior."""
    return sum(n - 1 for n in Counter(consultas_feitas(registro)).values() if n > 1)


def avaliar_investigacao(id_alerta: str, decisao: str | None, chamadas_modelo: int, segundos: float) -> dict:
    """Linha de métricas para uma investigação, a partir do registro atual do simulador."""
    sim = get_simulador()
    gabarito = sim.gabarito(id_alerta)
    return {
        "alerta": id_alerta,
        "decisao": decisao,
        "esperada": gabarito["decisao"],
        "acertou": decisao == gabarito["decisao"],
        "cobertura": cobertura(sim.registro, gabarito["consultas_minimas"]),
        "consultas": len(consultas_feitas(sim.registro)),
        "redundantes": redundantes(sim.registro),
        "chamadas_modelo": chamadas_modelo,
        "segundos": round(segundos, 1),
    }
