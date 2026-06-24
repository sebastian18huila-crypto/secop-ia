"""Helpers para construir enlaces inteligentes de SECOP II."""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote, unquote


SECOP_LOGIN_URL = "https://community.secop.gov.co/STS/Users/Login/Index?SkinName=CCE"
SECOP_CONTRACT_NOTICE_URL = "https://www.secop.gov.co/CO1BusinessLine/Tendering/ContractNoticeView/Index?notice="
SECOP_PUBLIC_OPPORTUNITY_URL = "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID="


def build_secop_expediente_url(notice_uid: str) -> str:
    return f"{SECOP_CONTRACT_NOTICE_URL}{quote(str(notice_uid), safe='')}"


def build_secop_public_url(notice_uid: str) -> str:
    return f"{SECOP_PUBLIC_OPPORTUNITY_URL}{quote(str(notice_uid), safe='')}"


def build_secop_redireccion_inteligente_url(url_objetivo: str) -> str:
    return f"{SECOP_LOGIN_URL}&ReturnUrl={quote(str(url_objetivo), safe='')}"


def build_secop_redireccion_inteligente(notice_uid: str) -> str:
    return build_secop_redireccion_inteligente_url(build_secop_expediente_url(notice_uid))


def _extraer_url_bruta(valor: Any) -> str | None:
    if isinstance(valor, dict):
        url = valor.get("url") or valor.get("URL")
        return str(url).strip() if url else None
    if not valor:
        return None
    texto = str(valor).strip()
    if not texto:
        return None
    if texto.startswith("{") and texto.endswith("}"):
        try:
            data = json.loads(texto)
            if isinstance(data, dict):
                return _extraer_url_bruta(data)
        except Exception:
            pass
    return texto


def extraer_url_publica_secop(valor: Any) -> str | None:
    url = _extraer_url_bruta(valor)
    if not url:
        return None
    if "community.secop.gov.co" in url or "secop.gov.co" in url:
        return url
    return None


def extraer_notice_uid_secop(valor: Any) -> str | None:
    url = _extraer_url_bruta(valor)
    if not url:
        return None
    match = re.search(r"[?&](?:noticeUID|notice)=([^&#]+)", url, flags=re.IGNORECASE)
    if match:
        return unquote(match.group(1)).strip() or None
    return None


def resolver_url_secop_publica(valor: Any, fallback_notice_uid: str | None = None) -> str | None:
    url_publica = extraer_url_publica_secop(valor)
    if url_publica:
        return url_publica
    notice_uid = extraer_notice_uid_secop(valor) or fallback_notice_uid
    if notice_uid:
        return build_secop_expediente_url(notice_uid)
    return None
