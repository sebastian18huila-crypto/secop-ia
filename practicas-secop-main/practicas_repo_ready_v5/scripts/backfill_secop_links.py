"""Completa notice_uid y url_proceso_secop en oportunidades historicas.

Busca el registro exacto en los endpoints publicos de SECOP II usando
id_del_proceso y reconstruye el enlace publico correcto.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable

import requests

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from database import MatchOportunidad, SessionLocal  # noqa: E402
from utils.secop_links import extraer_notice_uid_secop, resolver_url_secop_publica  # noqa: E402


SECOP_URLS = [
    "https://www.datos.gov.co/resource/p6dx-8zbt.json",
    "https://www.datos.gov.co/resource/jbjy-vk9h.json",
]


def _buscar_registro(id_proceso: str) -> dict | None:
    filtros = [
        f"id_del_proceso='{id_proceso}'",
        f"proceso_de_compra='{id_proceso}'",
    ]
    for base in SECOP_URLS:
        for filtro in filtros:
            try:
                r = requests.get(base, params={"$where": filtro, "$limit": 5}, timeout=30)
                if r.status_code != 200:
                    continue
                for row in r.json():
                    if str(row.get("id_del_proceso") or row.get("proceso_de_compra") or "").strip() == id_proceso:
                        return row
            except Exception:
                continue
    return None


def _iter_rows(db) -> Iterable[MatchOportunidad]:
    return (
        db.query(MatchOportunidad)
        .filter(
            (MatchOportunidad.notice_uid.is_(None))
            | (MatchOportunidad.url_proceso_secop.is_(None))
            | (MatchOportunidad.url_proceso_secop.like("%CO1.REQ.%"))
        )
        .all()
    )


def main() -> int:
    db = SessionLocal()
    actualizados = 0
    try:
        rows = _iter_rows(db)
        for row in rows:
            registro = _buscar_registro(row.id_proceso_secop)
            if not registro:
                continue
            notice_uid = extraer_notice_uid_secop(registro.get("urlproceso"))
            url_publica = resolver_url_secop_publica(registro.get("urlproceso"), fallback_notice_uid=notice_uid)
            if not notice_uid and not url_publica:
                continue
            if notice_uid:
                row.notice_uid = notice_uid
            if url_publica:
                row.url_proceso_secop = url_publica
            actualizados += 1
        db.commit()
        print(f"Registros actualizados: {actualizados}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
