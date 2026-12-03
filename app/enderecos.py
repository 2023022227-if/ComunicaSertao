"""Separa um endereço escrito em uma linha nos campos rua, número e bairro.
Usado ao converter dados antigos e quando o painel envia o endereço em texto único."""

import re
from typing import Optional, Tuple

_SUFIXO_CIDADE = re.compile(r"[\s,\-]*sert[aã]o\s*(?:/|-|,)\s*rs\s*$", re.IGNORECASE)
_NUMERO_FINAL = re.compile(r"^(?P<rua>.*?\S)[,\s]+(?:n[º°o.]*\s*)?(?P<num>\d{1,5}[A-Za-z]?)$")


def separar_endereco(texto: str) -> Tuple[str, Optional[str], Optional[str]]:
    """Devolve (rua, numero, bairro). Na dúvida, o texto inteiro fica em 'rua'."""
    t = _SUFIXO_CIDADE.sub("", (texto or "").strip()).strip(" ,-")
    bairro = None

    if " - Bairro:" in t:
        t, _, bairro = t.partition(" - Bairro:")
    elif " - " in t:
        t, _, bairro = t.rpartition(" - ")
    elif "," in t:
        primeiro, _, resto = t.partition(",")
        # "Rua X, 150" -> o que vem depois da vírgula é número, não bairro
        if not re.fullmatch(r"\s*(?:n[º°o.]*\s*)?\d{1,5}[A-Za-z]?\s*", resto):
            t, bairro = primeiro, resto

    bairro = re.sub(r"^\s*bairro\s+", "", bairro or "", flags=re.IGNORECASE).strip(" ,-") or None

    numero = None
    achou = _NUMERO_FINAL.match(t.strip())
    if achou:
        t, numero = achou.group("rua"), achou.group("num")

    return (t.strip(" ,-") or (texto or "").strip() or "Não informada"), numero, bairro
