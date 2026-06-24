"""pipeline.py - Motor principal de deteccion SECOP II multiempresa."""
from __future__ import annotations

import html
import json
import os
import ssl
import smtplib
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import faiss
import numpy as np
import pandas as pd
import requests

from config import settings
from database import (
    ConfigScheduler,
    DestinatarioNotificacion,
    Empresa,
    EstadoNotificacion,
    MatchOportunidad,
    PerfilComercialEmpresa,
    ServicioCatalogo,
    SessionLocal,
)
from models import MotorIA
from utils.commercial import (
    PerfilComercial,
    calcular_score_comercial,
    evaluar_filtro_comercial,
)
from utils.secop_links import (
    build_secop_expediente_url,
    build_secop_redireccion_inteligente_url,
    extraer_notice_uid_secop,
    resolver_url_secop_publica,
)

os.environ["HF_TOKEN"] = settings.HF_TOKEN


# -- Columnas SECOP -----------------------------------------------------------
def buscar_columna(df: pd.DataFrame, opciones: list[str]) -> str | None:
    for op in opciones:
        if op in df.columns:
            vals = df[op].dropna().astype(str).str.strip().str.lower()
            if len(vals[~vals.isin(["nan", "none", ""])]) > 0:
                return op
    for op in opciones:
        if op in df.columns:
            return op
    return None


def detectar_columnas(df: pd.DataFrame) -> dict:
    return {
        "descripcion": buscar_columna(
            df,
            [
                "descripci_n_del_procedimiento",
                "descripcion_del_procedimiento",
                "descripcion_del_proceso",
                "objeto_del_contrato",
            ],
        ),
        "nombre": buscar_columna(df, ["nombre_del_procedimiento", "nombre_del_proceso"]),
        "estado": buscar_columna(
            df,
            [
                "estado_de_apertura_del_proceso",
                "estado_del_procedimiento",
                "estado_del_proceso",
            ],
        ),
        "fecha": buscar_columna(
            df,
            [
                "fecha_de_apertura_efectiva",
                "fecha_de_apertura_de_respuesta",
                "fecha_de_recepcion_de",
            ],
        ),
        "categoria": buscar_columna(df, ["codigo_principal_de_categoria", "categorias_adicionales"]),
        "id": buscar_columna(df, ["id_del_proceso", "proceso_de_compra"]),
        "entidad": buscar_columna(df, ["entidad"]),
        "departamento": buscar_columna(df, ["departamento_entidad"]),
        "ciudad": buscar_columna(df, ["ciudad_entidad"]),
        "modalidad": buscar_columna(df, ["modalidad_de_contratacion"]),
        "valor": buscar_columna(df, ["precio_base", "valor_total_adjudicacion"]),
        "notice_uid": buscar_columna(df, ["noticeuid", "notice_uid", "noticeuid_del_proceso"]),
    }


def _json_list(valor) -> list[str]:
    if not valor:
        return []
    if isinstance(valor, list):
        return [str(x).strip() for x in valor if str(x).strip()]
    try:
        data = json.loads(valor)
        if isinstance(data, list):
            return [str(x).strip() for x in data if str(x).strip()]
    except Exception:
        pass
    return [x.strip() for x in str(valor).split(",") if x.strip()]


# -- SECOP fetch --------------------------------------------------------------
def fetch_secop(url: str, max_intentos: int = 3) -> list | None:
    import time

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; PracticasSecopBot/1.0)",
        "X-App-Token": settings.SECOP_APP_TOKEN or "",
    }
    for intento in range(1, max_intentos + 1):
        try:
            print(f"  [SECOP] Intento {intento}/{max_intentos}: {url[:60]}...")
            r = requests.get(url, headers=headers, timeout=30)
            if r.status_code == 200:
                data = r.json()
                print(f"  [SECOP] OK - {len(data)} registros recibidos")
                return data
            if r.status_code == 503:
                time.sleep(15 * intento)
            else:
                print(f"  [SECOP] HTTP {r.status_code}")
                return None
        except Exception as e:
            print(f"  [SECOP] Error: {e}")
            time.sleep(10)
    return None


def extraer_fecha(row: pd.Series, cols: dict) -> str:
    for cf in [cols.get("fecha"), "fecha_de_apertura_efectiva", "fecha_de_apertura_de_respuesta"]:
        if cf and cf in row.index:
            v = str(row[cf]).strip()
            if v and v.lower() not in ("nan", "none", ""):
                return v.split("T")[0] if "T" in v else v
    return "Ver pliegos"


# -- Notificaciones -----------------------------------------------------------
def _credenciales_correo(empresa: Empresa) -> tuple[str, str]:
    correo_emisor = empresa.correo_emisor or settings.CORREO_EMISOR
    correo_contrasena = empresa.correo_contrasena or settings.CORREO_CONTRASENA
    return correo_emisor, correo_contrasena


def _logo_empresa(empresa: Empresa) -> str:
    return empresa.logo_url or settings.EMPRESA_LOGO_URL


def _colores_empresa(empresa: Empresa) -> tuple[str, str]:
    return (
        empresa.color_primary or settings.EMPRESA_COLOR_PRIMARY,
        empresa.color_secondary or settings.EMPRESA_COLOR_SECONDARY,
    )


def _destinatarios_empresa(
    empresa: Empresa,
    destinatarios: list[DestinatarioNotificacion],
) -> list[str]:
    correos = [d.email for d in destinatarios if d.activo and d.recibe_email and d.email]
    if settings.CORREO_RECEPTOR and settings.CORREO_RECEPTOR not in correos:
        correos.append(settings.CORREO_RECEPTOR)
    return sorted({c.strip() for c in correos if c and c.strip()})


def enviar_correo(empresa: Empresa, destinatarios: list[DestinatarioNotificacion], matches: list) -> bool:
    correo_emisor, correo_contrasena = _credenciales_correo(empresa)
    correos = _destinatarios_empresa(empresa, destinatarios)

    if not correo_emisor or not correo_contrasena or not correos:
        print(f"[Correo] {empresa.nombre}: sin configuracion o destinatarios")
        return False

    color_primary, color_secondary = _colores_empresa(empresa)
    logo = _logo_empresa(empresa)
    total = len(matches)
    mejor = max((m.get("score", 0) for m in matches), default=0)
    promedio = sum((m.get("score", 0) for m in matches), 0.0) / total if total else 0.0

    filas = []
    for m in matches[:20]:
        url = m.get("url_secop") or build_secop_redireccion_inteligente_url(
            build_secop_expediente_url(m.get("notice_uid") or m["id_proceso"])
        )
        filas.append(
            f"""
            <tr>
              <td style="padding:10px;border-bottom:1px solid #e5e7eb">{html.escape(str(m["entidad"]))}</td>
              <td style="padding:10px;border-bottom:1px solid #e5e7eb;font-family:monospace;font-size:12px">{html.escape(str(m["id_proceso"]))}</td>
              <td style="padding:10px;border-bottom:1px solid #e5e7eb">{html.escape(str(m["servicio"]))}</td>
              <td style="padding:10px;border-bottom:1px solid #e5e7eb;color:#059669;font-weight:700">{round(m["score"] * 100, 1)}%</td>
              <td style="padding:10px;border-bottom:1px solid #e5e7eb">{html.escape(str(m["fecha_limite"]))}</td>
              <td style="padding:10px;border-bottom:1px solid #e5e7eb"><a href="{html.escape(url)}" style="color:{color_primary};text-decoration:none;font-weight:600">Abrir</a></td>
            </tr>
            """
        )

    if matches:
        primer_url = matches[0].get("url_secop") or build_secop_redireccion_inteligente_url(
            build_secop_expediente_url(matches[0].get("notice_uid") or matches[0]["id_proceso"])
        )
    else:
        primer_url = "https://community.secop.gov.co/STS/Users/Login/Index?SkinName=CCE"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[{empresa.nombre}] {total} oportunidades SECOP II"
    msg["From"] = correo_emisor
    msg["To"] = ", ".join(correos)

    html_body = f"""
    <html>
      <body style="margin:0;padding:0;background:#f3f4f6;font-family:Arial,sans-serif;color:#111827">
        <div style="max-width:980px;margin:0 auto;padding:24px">
          <div style="background:linear-gradient(135deg,{color_primary},{color_secondary});border-radius:14px;padding:24px 28px;color:white">
            <div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap">
              <img src="{html.escape(logo)}" alt="{html.escape(empresa.nombre)}" style="height:54px;max-width:220px;object-fit:contain;background:rgba(255,255,255,.15);padding:8px 10px;border-radius:10px">
              <div>
                <div style="font-size:24px;font-weight:700;line-height:1.2">{html.escape(empresa.nombre)} - SECOP II IA</div>
                <div style="font-size:13px;opacity:.95;margin-top:4px">Resumen de oportunidades encontradas por el escaneo</div>
              </div>
            </div>
            <div style="display:flex;gap:14px;flex-wrap:wrap;margin-top:20px">
              <div style="background:rgba(255,255,255,.14);border-radius:12px;padding:12px 14px;min-width:150px">
                <div style="font-size:12px;opacity:.9">Coincidencias</div>
                <div style="font-size:26px;font-weight:700">{total}</div>
              </div>
              <div style="background:rgba(255,255,255,.14);border-radius:12px;padding:12px 14px;min-width:150px">
                <div style="font-size:12px;opacity:.9">Mejor score</div>
                <div style="font-size:26px;font-weight:700">{round(mejor * 100, 1)}%</div>
              </div>
              <div style="background:rgba(255,255,255,.14);border-radius:12px;padding:12px 14px;min-width:150px">
                <div style="font-size:12px;opacity:.9">Promedio</div>
                <div style="font-size:26px;font-weight:700">{round(promedio * 100, 1)}%</div>
              </div>
            </div>
          </div>

          <div style="background:#ffffff;border-radius:14px;margin-top:18px;padding:22px 24px;box-shadow:0 6px 24px rgba(15,23,42,.08)">
            <div style="font-size:16px;font-weight:700;margin-bottom:10px">Oportunidad destacada</div>
            <div style="font-size:14px;line-height:1.6;color:#374151">
              Se detectaron {total} oportunidades nuevas para {html.escape(empresa.nombre)}.
              El listado principal se presenta abajo con el mismo enfoque visual del dashboard.
            </div>
            <div style="margin-top:16px">
              <a href="{html.escape(primer_url)}" style="display:inline-block;background:{color_primary};color:white;text-decoration:none;padding:11px 18px;border-radius:10px;font-weight:700">Abrir primera oportunidad en SECOP II</a>
            </div>
          </div>

          <div style="background:#ffffff;border-radius:14px;margin-top:18px;padding:0 0 8px 0;box-shadow:0 6px 24px rgba(15,23,42,.08);overflow:hidden">
            <table width="100%" style="border-collapse:collapse;font-size:13px">
              <thead>
                <tr style="background:#eef2ff;color:#111827">
                  <th style="padding:12px;text-align:left">Entidad</th>
                  <th style="padding:12px;text-align:left">ID SECOP</th>
                  <th style="padding:12px;text-align:left">Servicio</th>
                  <th style="padding:12px;text-align:left">Match</th>
                  <th style="padding:12px;text-align:left">Cierre</th>
                  <th style="padding:12px;text-align:left">SECOP</th>
                </tr>
              </thead>
              <tbody>
                {''.join(filas)}
              </tbody>
            </table>
          </div>

          <div style="font-size:11px;color:#6b7280;margin-top:14px">
            Este correo fue generado automaticamente por {html.escape(empresa.nombre)}.
          </div>
        </div>
      </body>
    </html>
    """

    msg.attach(MIMEText(html_body, "html"))

    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL(settings.SMTP_SERVER, settings.SMTP_PORT or 465, context=ctx) as s:
            s.login(correo_emisor, correo_contrasena)
            s.sendmail(correo_emisor, correos, msg.as_string())
        print(f"[Correo] {empresa.nombre}: enviado OK")
        return True
    except Exception as e1:
        try:
            s = smtplib.SMTP(settings.SMTP_SERVER, 587, timeout=30)
            s.ehlo()
            s.starttls()
            s.ehlo()
            s.login(correo_emisor, correo_contrasena)
            s.sendmail(correo_emisor, correos, msg.as_string())
            s.quit()
            print(f"[Correo] {empresa.nombre}: enviado OK (587)")
            return True
        except Exception as e2:
            print(f"[Correo] {empresa.nombre}: error {e1} / {e2}")
            return False


def enviar_whatsapp(empresa: Empresa, destinatarios: list[DestinatarioNotificacion], matches: list) -> bool:
    token = empresa.token_whatsapp or settings.TOKEN_WHATSAPP
    url_api = empresa.url_api_whatsapp or settings.URL_API_WHATSAPP
    telefonos = [d.telefono_whatsapp for d in destinatarios if d.activo and d.recibe_whatsapp and d.telefono_whatsapp]

    if not token or token == "TU_TOKEN_AQUI" or not telefonos:
        print(f"[WhatsApp] {empresa.nombre}: sin configuracion o destinatarios")
        return False

    texto = f"*{empresa.nombre} SECOP IA*\n{len(matches)} nuevas licitaciones:\n\n"
    for i, m in enumerate(matches[:5], 1):
        texto += (
            f"*{i}. {m['entidad'][:40]}*\n"
            f"ID: {m['id_proceso']}\n"
            f"Match: {round(m['score'] * 100, 1)}%\n"
            f"Cierre: {m['fecha_limite']}\n\n"
        )

    enviados = 0
    for telefono in telefonos:
        try:
            requests.get(
                url_api,
                params={
                    "phone": telefono,
                    "text": texto,
                    "apikey": token,
                },
                timeout=20,
            )
            enviados += 1
        except Exception as e:
            print(f"[WhatsApp] {empresa.nombre}: error con {telefono}: {e}")
    print(f"[WhatsApp] {empresa.nombre}: enviados {enviados}/{len(telefonos)}")
    return enviados > 0


def guardar_excel(empresa: Empresa, matches: list) -> None:
    try:
        archivo = f"Registro_CRM_{empresa.id}_{empresa.nombre.replace(' ', '_')}.xlsx"
        filas = [
            {
                "Empresa": empresa.nombre,
                "Fecha Deteccion": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Entidad": m["entidad"],
                "ID SECOP II": m["id_proceso"],
                "Servicio Sugerido": m["servicio"],
                "Afinidad IA": f"{round(m['score'] * 100, 1)}%",
                "Fecha Limite": m["fecha_limite"],
                "Descripcion": m["descripcion"][:300],
            }
            for m in matches
        ]
        df_nuevo = pd.DataFrame(filas)
        try:
            df_exist = pd.read_excel(archivo)
            pd.concat([df_exist, df_nuevo], ignore_index=True).to_excel(archivo, index=False)
        except FileNotFoundError:
            df_nuevo.to_excel(archivo, index=False)
        print(f"[Excel] {empresa.nombre}: actualizado OK")
    except Exception as e:
        print(f"[Excel] {empresa.nombre}: error {e}")


# -- Preparacion SECOP --------------------------------------------------------
def _parse_fecha_filtro(valor: str | None) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.strptime(valor, "%Y-%m-%d")
    except Exception:
        return None


def _row_fecha(row: pd.Series, cols: dict) -> datetime | None:
    for cf in [
        cols.get("fecha"),
        "fecha_de_apertura_efectiva",
        "fecha_de_apertura_de_respuesta",
        "fecha_de_recepcion_de",
    ]:
        if cf and cf in row.index:
            valor = str(row.get(cf, "")).strip()
            if valor and valor.lower() not in ("nan", "none", ""):
                try:
                    return datetime.strptime(valor.split("T")[0], "%Y-%m-%d")
                except Exception:
                    pass
    return None


def _obtener_dataframe_secop(
    fecha_desde: str | None = None,
    fecha_hasta: str | None = None,
) -> tuple[pd.DataFrame | None, dict | None]:
    data = None
    for url in settings.get_urls_secop():
        data = fetch_secop(url)
        if data:
            break

    if not data:
        print("[Pipeline] SECOP no disponible")
        return None, None

    df = pd.DataFrame(data)
    cols = detectar_columnas(df)

    if not cols["descripcion"] or not cols["id"]:
        print("[Pipeline] Columnas criticas no encontradas")
        print(f"  Columnas disponibles: {list(df.columns)[:10]}")
        return None, None

    print(f"[Pipeline] Columnas detectadas: desc={cols['descripcion']}, id={cols['id']}")

    df = df.dropna(subset=[cols["descripcion"]])
    hoy = datetime.now()
    fd = _parse_fecha_filtro(fecha_desde)
    fh = _parse_fecha_filtro(fecha_hasta)
    estados_abiertos = [
        "Abierto",
        "abierto",
        "ABIERTO",
        "Presentación de ofertas",
        "Convocatoria",
        "Publicado",
        "En proceso",
        "Activo",
        "Recepción de Ofertas",
    ]

    filtradas = []
    for _, row in df.iterrows():
        estado = str(row.get(cols["estado"], "")).strip() if cols["estado"] else ""
        fecha = str(row.get(cols["fecha"], "")).strip() if cols["fecha"] else ""
        es_abierto = any(e in estado for e in estados_abiertos)
        es_vigente = True
        if fecha and fecha.lower() not in ("nan", "none", ""):
            try:
                if datetime.strptime(fecha.split("T")[0], "%Y-%m-%d") < hoy:
                    es_vigente = False
            except Exception:
                pass
        fecha_row = _row_fecha(row, cols)
        if fd and fecha_row and fecha_row < fd:
            continue
        if fh and fecha_row and fecha_row >= fh + timedelta(days=1):
            continue
        if fd and not fecha_row:
            continue
        if fh and not fecha_row:
            continue
        if es_abierto and es_vigente:
            filtradas.append(row)

    df_f = pd.DataFrame(filtradas).reset_index(drop=True)
    if df_f.empty:
        print("[Pipeline] Sin licitaciones abiertas")
        return None, None
    print(f"[Pipeline] Licitaciones abiertas: {len(df_f)}")
    return df_f, cols


# -- Pipeline por empresa -----------------------------------------------------
def _ejecutar_empresa(
    db,
    empresa: Empresa,
    df_f: pd.DataFrame,
    cols: dict,
    departamento: str | None = None,
) -> None:
    cfg = db.query(ConfigScheduler).filter_by(empresa_id=empresa.id).first()
    umbral = cfg.umbral_ia if cfg else settings.UMBRAL_SIMILITUD
    filtro_depto = departamento or (cfg.filtro_depto if cfg else None)
    perfil_row = db.query(PerfilComercialEmpresa).filter_by(empresa_id=empresa.id).first()

    servicios_db = db.query(ServicioCatalogo).filter_by(empresa_id=empresa.id, activo=True).all()
    if not servicios_db:
        print(f"[Pipeline] {empresa.nombre}: sin servicios activos")
        return

    if perfil_row:
        perfil = PerfilComercial.from_raw(empresa.id, empresa.nombre, {
            "lineas_negocio": perfil_row.lineas_negocio,
            "tipos_contrato_validos": perfil_row.tipos_contrato_validos,
            "tipos_excluir": perfil_row.tipos_excluir,
            "tipo_proceso_validos": perfil_row.tipo_proceso_validos,
            "tipo_proceso_excluir": perfil_row.tipo_proceso_excluir,
            "unspsc_validos": perfil_row.unspsc_validos,
            "unspsc_excluir": perfil_row.unspsc_excluir,
            "valor_minimo_oportunidad": perfil_row.valor_minimo_oportunidad,
        })
    else:
        perfil = PerfilComercial.default(empresa.id, empresa.nombre)

    df_empresa = df_f
    if filtro_depto:
        depto_col = cols.get("departamento")
        if depto_col:
            df_empresa = df_empresa[df_empresa[depto_col].astype(str).str.contains(filtro_depto, case=False, na=False)]
    if df_empresa.empty:
        print(f"[Pipeline] {empresa.nombre}: sin registros para filtros configurados")
        return
    df_empresa = df_empresa.reset_index(drop=True)

    print(
        f"[Pipeline] {empresa.nombre}: servicios={len(servicios_db)}, "
        f"umbral={umbral:.0%}, licitaciones={len(df_empresa)}"
    )

    ia = MotorIA()
    textos_servicios = [
        ia.enriquecer_servicio(
            s.nombre_servicio,
            s.categoria,
            familia=s.familia,
            fabricante=s.fabricante,
            tecnologias=_json_list(s.tecnologias),
            areas_funcionales=_json_list(s.areas_funcionales),
            keywords_obligatorias=_json_list(s.keywords_obligatorias),
            keywords_opcionales=_json_list(s.keywords_opcionales),
        )
        for s in servicios_db
    ]

    candidatos_comerciales = []
    descartadas_comerciales = 0
    for _, row in df_empresa.iterrows():
        row_dict = row.to_dict()
        clasificacion, razones, detalle = evaluar_filtro_comercial(perfil, row_dict, cols)
        if razones and any(
            motivo for motivo in razones
            if "excluido" in motivo.lower()
            or "clasificacion comercial no aplicable" in motivo.lower()
            or "no compatible" in motivo.lower()
            or "valor por debajo" in motivo.lower()
        ):
            descartadas_comerciales += 1
            continue
        if detalle.get("linea") is None:
            descartadas_comerciales += 1
            continue
        candidatos_comerciales.append((row, clasificacion, razones, detalle))

    if not candidatos_comerciales:
        print(f"[Pipeline] {empresa.nombre}: sin oportunidades que pasen el filtro comercial")
        return

    textos_secop = [ia.enriquecer_licitacion(row, cols) for row, _, _, _ in candidatos_comerciales]
    emb_svc = ia.generar_embeddings(textos_servicios, fit=True)
    emb_sec = ia.generar_embeddings(textos_secop)

    idx_faiss = faiss.IndexFlatIP(emb_svc.shape[1])
    idx_faiss.add(np.array(emb_svc))
    k = min(5, len(servicios_db))
    distancias, indices = idx_faiss.search(np.array(emb_sec), k)

    matches = []
    duplicados = 0
    bajo_score = 0

    for i, (row, clasificacion, razones_pre, detalle_pre) in enumerate(candidatos_comerciales):
        id_proc = str(row.get(cols["id"], f"SEC-{i}"))
        texto_secop = textos_secop[i]
        notice_uid = None
        if cols.get("notice_uid") and cols["notice_uid"] in row.index:
            raw_notice = str(row.get(cols["notice_uid"], "")).strip()
            if raw_notice and raw_notice.lower() not in ("nan", "none", ""):
                notice_uid = raw_notice
        if not notice_uid:
            notice_uid = extraer_notice_uid_secop(row.get("urlproceso"))

        if db.query(MatchOportunidad).filter_by(empresa_id=empresa.id, id_proceso_secop=id_proc).first():
            duplicados += 1
            continue

        mejor = None
        for rank in range(k):
            svc = servicios_db[indices[i][rank]]
            score_faiss = float(distancias[i][rank])
            analisis = ia.analizar_match(
                texto_secop=texto_secop,
                texto_servicio=textos_servicios[indices[i][rank]],
                score_base=score_faiss,
                categoria=svc.categoria,
                familia_servicio=svc.familia,
                keywords_obligatorias=_json_list(svc.keywords_obligatorias),
                tecnologias=_json_list(svc.tecnologias),
                areas_funcionales=_json_list(svc.areas_funcionales),
            )
            evaluacion = calcular_score_comercial(
                perfil=perfil,
                clasificacion=clasificacion,
                evaluacion_previa=detalle_pre,
                score_ia=analisis.score,
            )
            if evaluacion.descartar:
                continue
            if mejor is None or evaluacion.score_final > mejor["score_final"]:
                mejor = {
                    "svc": svc,
                    "score_faiss": score_faiss,
                    "score_final": evaluacion.score_final,
                    "analisis": analisis,
                    "evaluacion": evaluacion,
                    "texto_servicio": textos_servicios[indices[i][rank]],
                }

        if mejor is None:
            bajo_score += 1
            continue

        if mejor["score_final"] < umbral:
            bajo_score += 1
            continue

        best_svc = mejor["svc"]
        analisis = mejor["analisis"]
        evaluacion = mejor["evaluacion"]
        best_score = mejor["score_final"]
        score_faiss = mejor["score_faiss"]

        fecha_final = extraer_fecha(row, cols)
        url_publica = resolver_url_secop_publica(row.get("urlproceso"), fallback_notice_uid=notice_uid)
        if not url_publica and notice_uid:
            url_publica = build_secop_expediente_url(notice_uid)
        url_secop = build_secop_redireccion_inteligente_url(url_publica or build_secop_expediente_url(notice_uid or id_proc))

        print("[Pipeline][Diag]")
        print(f"  Servicio: {best_svc.nombre_servicio}")
        print(f"  SECOP: {texto_secop}")
        print(f"  Score FAISS: {round(score_faiss * 100, 2)}%")
        print(f"  Score final: {round(best_score * 100, 2)}%")
        print(f"  Familia servicio: {evaluacion.familia or analisis.familia_servicio}")
        print(f"  Familia SECOP: {analisis.familia_secop}")
        print(f"  Cobertura critica: {round(analisis.cobertura_critica * 100, 2)}%")
        print(f"  Linea de negocio: {evaluacion.linea}")
        print(f"  Coincidencias criticas: {', '.join(analisis.coincidencias_criticas) or 'ninguna'}")
        print(f"  Faltantes criticos: {', '.join(analisis.faltantes_criticas) or 'ninguno'}")
        print(f"  Penalizaciones: {', '.join(analisis.penalizaciones + evaluacion.razones) or 'ninguna'}")

        opp = MatchOportunidad(
            empresa_id=empresa.id,
            id_proceso_secop=id_proc,
            notice_uid=notice_uid,
            url_proceso_secop=url_publica,
            entidad_publica=str(row.get(cols["entidad"], "N/A")) if cols["entidad"] else "N/A",
            departamento=str(row.get(cols["departamento"], "")) if cols["departamento"] else None,
            ciudad=str(row.get(cols["ciudad"], "")) if cols["ciudad"] else None,
            descripcion_licitacion=str(row.get(cols["descripcion"], ""))[:1000],
            servicio_relacionado=best_svc.nombre_servicio,
            score_ia=best_score,
            fecha_limite=fecha_final,
            modalidad=str(row.get(cols["modalidad"], "")) if cols["modalidad"] else None,
            valor_estimado=str(row.get(cols["valor"], "")) if cols["valor"] else None,
            estado_notificacion=EstadoNotificacion.PENDIENTE,
        )

        try:
            db.add(opp)
            db.flush()
            matches.append(
                {
                    "id_proceso": id_proc,
                    "notice_uid": notice_uid,
                    "entidad": opp.entidad_publica,
                    "servicio": opp.servicio_relacionado,
                    "score": best_score,
                    "score_faiss": score_faiss,
                    "clasificacion": evaluacion.categoria_secop,
                    "fecha_limite": fecha_final,
                    "descripcion": opp.descripcion_licitacion,
                    "url_secop": url_secop,
                }
            )
        except Exception:
            db.rollback()
            duplicados += 1

    if matches:
        try:
            db.commit()
        except Exception:
            db.rollback()

    print(
        f"[Pipeline] {empresa.nombre}: nuevos={len(matches)}, duplicados={duplicados}, "
        f"bajo_score={bajo_score}, filtradas_comercial={descartadas_comerciales}"
    )

    if matches:
        destinatarios = db.query(DestinatarioNotificacion).filter_by(empresa_id=empresa.id, activo=True).all()
        email_ok = enviar_correo(empresa, destinatarios, matches)
        wa_ok = enviar_whatsapp(empresa, destinatarios, matches)
        guardar_excel(empresa, matches)

        estado = EstadoNotificacion.PENDIENTE
        if email_ok and wa_ok:
            estado = EstadoNotificacion.COMPLETO
        elif email_ok:
            estado = EstadoNotificacion.ENVIADO_EMAIL
        elif wa_ok:
            estado = EstadoNotificacion.ENVIADO_WA

        db.query(MatchOportunidad).filter(
            MatchOportunidad.empresa_id == empresa.id,
            MatchOportunidad.id_proceso_secop.in_([m["id_proceso"] for m in matches]),
        ).update({"estado_notificacion": estado}, synchronize_session=False)
        db.commit()


# -- Pipeline principal -------------------------------------------------------
def ejecutar_pipeline(
    empresa_id: int | None = None,
    fecha_desde: str | None = None,
    fecha_hasta: str | None = None,
    departamento: str | None = None,
) -> None:
    print(f"\n{'=' * 60}")
    print(f"[Pipeline] Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 60}")

    db = SessionLocal()
    try:
        empresas_q = db.query(Empresa).filter_by(activo=True)
        if empresa_id:
            empresas_q = empresas_q.filter_by(id=empresa_id)
        empresas = empresas_q.order_by(Empresa.id.asc()).all()
        if not empresas:
            print("[Pipeline] Sin empresas activas")
            return

        df_f, cols = _obtener_dataframe_secop(fecha_desde=fecha_desde, fecha_hasta=fecha_hasta)
        if df_f is None or cols is None:
            return

        for empresa in empresas:
            _ejecutar_empresa(db, empresa, df_f, cols, departamento=departamento)

    except Exception as e:
        print(f"[Pipeline] Error inesperado: {e}")
        import traceback

        traceback.print_exc()
    finally:
        db.close()
        print(f"[Pipeline] Fin: {datetime.now().strftime('%H:%M:%S')}\n")
