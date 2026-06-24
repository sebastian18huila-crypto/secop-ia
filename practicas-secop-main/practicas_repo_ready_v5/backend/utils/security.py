"""Helpers de validacion defensiva para entradas configurables."""
from __future__ import annotations

import ipaddress
import re
from typing import Iterable, Optional
from urllib.parse import urlparse

from config import settings


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def clean_text(value: Optional[str], *, max_length: int, field: str, required: bool = False) -> Optional[str]:
    if value is None:
        if required:
            raise ValueError(f"{field} es obligatorio")
        return None
    cleaned = " ".join(str(value).strip().split())
    if not cleaned:
        if required:
            raise ValueError(f"{field} no puede estar vacio")
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"{field} no puede superar {max_length} caracteres")
    return cleaned


def _is_private_host(hostname: str) -> bool:
    host = hostname.strip().lower()
    if host in _LOCAL_HOSTS or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
    except ValueError:
        return False


def validate_public_https_url(
    value: Optional[str],
    *,
    field: str,
    max_length: int = 500,
    allowed_hosts: Optional[Iterable[str]] = None,
    allowed_paths: Optional[Iterable[str]] = None,
) -> Optional[str]:
    url = clean_text(value, max_length=max_length, field=field)
    if not url:
        return None

    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc or not parsed.hostname:
        raise ValueError(f"{field} debe ser una URL HTTPS valida")
    if parsed.username or parsed.password:
        raise ValueError(f"{field} no debe incluir credenciales")
    if _is_private_host(parsed.hostname):
        raise ValueError(f"{field} no puede apuntar a hosts locales o privados")

    allowed = {h.strip().lower() for h in (allowed_hosts or []) if h and h.strip()}
    if allowed and parsed.hostname.lower() not in allowed:
        raise ValueError(f"{field} no esta en la lista de hosts permitidos")

    paths = {p.strip() for p in (allowed_paths or []) if p and p.strip()}
    if paths and parsed.path not in paths:
        raise ValueError(f"{field} no usa una ruta permitida")

    return url


def validate_public_http_url(value: Optional[str], *, field: str, max_length: int = 500) -> Optional[str]:
    url = clean_text(value, max_length=max_length, field=field)
    if not url:
        return None

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or not parsed.hostname:
        raise ValueError(f"{field} debe ser una URL HTTP/HTTPS valida")
    if parsed.username or parsed.password:
        raise ValueError(f"{field} no debe incluir credenciales")
    if _is_private_host(parsed.hostname):
        raise ValueError(f"{field} no puede apuntar a hosts locales o privados")
    return url


def validate_whatsapp_api_url(value: Optional[str]) -> Optional[str]:
    hosts = settings.get_whatsapp_allowed_hosts()
    return validate_public_https_url(
        value,
        field="url_api_whatsapp",
        allowed_hosts=hosts,
        allowed_paths={"/whatsapp.php"},
    )


def normalizar_whatsapp_colombia(telefono: Optional[str]) -> Optional[str]:
    if not telefono:
        return None
    digitos = re.sub(r"\D", "", telefono)
    if not digitos:
        return None
    if len(digitos) == 10 and digitos.startswith("3"):
        digitos = f"57{digitos}"
    if not (8 <= len(digitos) <= 15):
        raise ValueError("telefono_whatsapp debe tener entre 8 y 15 digitos")
    return digitos
