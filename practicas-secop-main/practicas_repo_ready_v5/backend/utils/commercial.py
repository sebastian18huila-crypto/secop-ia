"""Utilidades para perfil comercial, filtro SECOP y scoring comercial."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
import unicodedata
from typing import Any


GENERIC_TOKENS = {
    "de", "la", "el", "y", "o", "para", "por", "con", "sin", "del", "al",
    "los", "las", "un", "una", "en", "a", "es", "que", "se", "su", "sus",
    "servicio", "servicios", "proceso", "procesos", "contratacion", "licitacion",
    "objeto", "contrato", "suministro", "adquisicion", "empresa", "entidad",
    "publica", "publico", "implementacion", "consultoria", "asesoria", "soporte",
    "mantenimiento", "profesional", "profesionales", "tecnico", "tecnicos",
    "atencion", "registro", "registros", "liquidacion", "impuesto", "impuestos",
    "contable", "contables", "financiero", "financiera", "presupuestal",
    "presupuesto", "cdp", "rp", "control", "entes", "analisis", "reporte",
    "reportes", "documental", "digital", "gestion", "plataforma", "sistema",
    "aplicaciones", "aplicacion", "arquitectura", "tecnologia", "tecnologico",
    "solucion", "soluciones", "integral", "herramienta", "desarrollo", "servicio",
    "proceso",
}


DEFAULT_PERFIL_COMERCIAL = {
    "nombre_empresa": "Netthplus",
    "lineas_negocio": [
        {
            "nombre": "Implementacion SAP S4HANA",
            "familia": "ERP",
            "palabras_fuertes": ["SAP", "S4HANA", "ERP"],
            "palabras_debiles": ["FI", "CO", "MM", "SD", "PP", "ABAP", "BASIS", "parametrizacion", "integracion", "migracion"],
        },
        {
            "nombre": "SAP Business One",
            "familia": "ERP",
            "palabras_fuertes": ["SAP Business One", "SAP", "ERP"],
            "palabras_debiles": ["contabilidad", "inventario", "facturacion", "pymes"],
        },
        {
            "nombre": "Soporte y AMS SAP",
            "familia": "ERP",
            "palabras_fuertes": ["SAP", "AMS", "soporte", "mantenimiento"],
            "palabras_debiles": ["correctivo", "evolutivo", "parametrizacion", "incidentes"],
        },
        {
            "nombre": "Migracion SAP ECC a S4HANA",
            "familia": "ERP",
            "palabras_fuertes": ["SAP", "ECC", "S4HANA", "HANA"],
            "palabras_debiles": ["migracion", "upgrade", "actualizacion", "cloud"],
        },
        {
            "nombre": "Ciberseguridad",
            "familia": "SECURITY",
            "palabras_fuertes": ["ciberseguridad", "seguridad informatica", "vulnerabilidades", "pentesting", "iso 27001", "auditoria", "vulnerabilidad"],
            "palabras_debiles": ["cumplimiento", "riesgos", "monitoreo"],
        },
        {
            "nombre": "Cloud",
            "familia": "CLOUD",
            "palabras_fuertes": ["nube", "azure", "aws", "infraestructura", "kubernetes"],
            "palabras_debiles": ["servidores", "virtualizacion", "disaster recovery"],
        },
        {
            "nombre": "Servicios tecnologicos generales",
            "familia": "TECH",
            "palabras_fuertes": ["sistema de informacion", "servicio tecnologico", "solucion tecnologica", "transformacion digital"],
            "palabras_debiles": ["plataforma", "herramienta", "soporte tecnico", "mantenimiento", "integracion"],
        },
        {
            "nombre": "Desarrollo software",
            "familia": "DEV",
            "palabras_fuertes": ["software", "aplicacion", "web", "api", "frontend", "backend"],
            "palabras_debiles": ["movil", "microservicios", "arquitectura", "integracion"],
        },
        {
            "nombre": "Business Intelligence",
            "familia": "BI",
            "palabras_fuertes": ["power bi", "bi", "dashboard", "analitica", "tableros"],
            "palabras_debiles": ["datos", "reportes", "tableau", "qlik"],
        },
        {
            "nombre": "Gestion documental",
            "familia": "DOC",
            "palabras_fuertes": ["gestion documental", "expediente", "documental", "orfeo"],
            "palabras_debiles": ["ecm", "dms", "bpm", "rpa"],
        },
    ],
    "tipos_contrato_validos": [
        "consultoria",
        "implementacion",
        "soporte",
        "mantenimiento",
        "desarrollo",
        "auditoria",
        "migracion",
        "integracion",
        "analitica",
        "gestion documental",
    ],
    "tipos_excluir": [
        "prestacion servicios personales",
        "talento humano",
        "arrendamiento",
        "suministro general",
        "apoyo administrativo",
    ],
    "tipo_proceso_validos": [
        "licitacion publica",
        "seleccion abreviada",
        "contratacion directa",
    ],
    "tipo_proceso_excluir": [
        "minima cuantia",
    ],
    "unspsc_validos": [
        "43230000",
        "81110000",
        "81111800",
        "81112000",
        "81160000",
    ],
    "unspsc_excluir": [
        "80111600",
        "81101500",
    ],
    "valor_minimo_oportunidad": 0,
}


def _normalizar_texto(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9\s]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _normalizar_compacto(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", _normalizar_texto(texto))


def _lista(valor: Any) -> list[str]:
    if not valor:
        return []
    if isinstance(valor, list):
        return [str(x).strip() for x in valor if str(x).strip()]
    if isinstance(valor, dict):
        return [str(valor)]
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return []
        try:
            data = json.loads(texto)
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
            if isinstance(data, dict):
                return [str(data)]
        except Exception:
            pass
        return [x.strip() for x in texto.split(",") if x.strip()]
    return [str(valor).strip()]


def _lista_diccionarios(valor: Any) -> list[dict[str, Any]]:
    if not valor:
        return []
    if isinstance(valor, list):
        return [x for x in valor if isinstance(x, dict)]
    if isinstance(valor, str):
        try:
            data = json.loads(valor)
            if isinstance(data, list):
                return [x for x in data if isinstance(x, dict)]
        except Exception:
            return []
    return []


def _buscar_terminos(texto: str, terminos: list[str]) -> tuple[list[str], list[str]]:
    encontrados: list[str] = []
    faltantes: list[str] = []
    texto_norm = _normalizar_texto(texto)
    texto_compacto = _normalizar_compacto(texto)
    for termino in terminos:
        termino_norm = _normalizar_texto(termino)
        if not termino_norm:
            continue
        if " " in termino_norm:
            presente = _normalizar_compacto(termino_norm) in texto_compacto
        else:
            presente = termino_norm in texto_norm.split()
        if presente:
            encontrados.append(termino_norm)
        else:
            faltantes.append(termino_norm)
    return encontrados, faltantes


@dataclass(slots=True)
class LineaNegocio:
    nombre: str
    familia: str | None = None
    palabras_fuertes: list[str] = field(default_factory=list)
    palabras_debiles: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PerfilComercial:
    empresa_id: int
    nombre_empresa: str
    lineas_negocio: list[LineaNegocio] = field(default_factory=list)
    tipos_contrato_validos: list[str] = field(default_factory=list)
    tipos_excluir: list[str] = field(default_factory=list)
    tipo_proceso_validos: list[str] = field(default_factory=list)
    tipo_proceso_excluir: list[str] = field(default_factory=list)
    unspsc_validos: list[str] = field(default_factory=list)
    unspsc_excluir: list[str] = field(default_factory=list)
    valor_minimo_oportunidad: float | None = None

    @classmethod
    def from_raw(cls, empresa_id: int, nombre_empresa: str, raw: Any) -> "PerfilComercial":
        data = raw if isinstance(raw, dict) else {}
        lineas = []
        for linea in _lista_diccionarios(data.get("lineas_negocio")):
            lineas.append(
                LineaNegocio(
                    nombre=str(linea.get("nombre") or "").strip(),
                    familia=str(linea.get("familia") or "").strip() or None,
                    palabras_fuertes=_lista(linea.get("palabras_fuertes")),
                    palabras_debiles=_lista(linea.get("palabras_debiles")),
                )
            )
        return cls(
            empresa_id=empresa_id,
            nombre_empresa=nombre_empresa,
            lineas_negocio=lineas,
            tipos_contrato_validos=[_normalizar_texto(x) for x in _lista(data.get("tipos_contrato_validos"))],
            tipos_excluir=[_normalizar_texto(x) for x in _lista(data.get("tipos_excluir"))],
            tipo_proceso_validos=[_normalizar_texto(x) for x in _lista(data.get("tipo_proceso_validos"))],
            tipo_proceso_excluir=[_normalizar_texto(x) for x in _lista(data.get("tipo_proceso_excluir"))],
            unspsc_validos=[re.sub(r"\D", "", x) for x in _lista(data.get("unspsc_validos")) if re.sub(r"\D", "", x)],
            unspsc_excluir=[re.sub(r"\D", "", x) for x in _lista(data.get("unspsc_excluir")) if re.sub(r"\D", "", x)],
            valor_minimo_oportunidad=float(data.get("valor_minimo_oportunidad") or 0) or None,
        )

    @classmethod
    def default(cls, empresa_id: int, nombre_empresa: str) -> "PerfilComercial":
        return cls.from_raw(empresa_id=empresa_id, nombre_empresa=nombre_empresa, raw=DEFAULT_PERFIL_COMERCIAL)


@dataclass(slots=True)
class ClasificacionSecop:
    categoria: str
    tecnologico: bool
    descartar: bool
    linea: str | None
    razones: list[str] = field(default_factory=list)
    unspsc: list[str] = field(default_factory=list)


@dataclass(slots=True)
class EvaluacionComercial:
    descartar: bool
    score_linea: float
    score_fuertes: float
    score_clasificacion: float
    score_ia: float
    score_contrato: float
    score_final: float
    linea: str | None
    familia: str | None
    categoria_secop: str
    tecnologico: bool
    coincidencias_fuertes: list[str] = field(default_factory=list)
    faltantes_fuertes: list[str] = field(default_factory=list)
    coincidencias_debiles: list[str] = field(default_factory=list)
    razones: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "descartar": self.descartar,
            "score_linea": self.score_linea,
            "score_fuertes": self.score_fuertes,
            "score_clasificacion": self.score_clasificacion,
            "score_ia": self.score_ia,
            "score_contrato": self.score_contrato,
            "score_final": self.score_final,
            "linea": self.linea,
            "familia": self.familia,
            "categoria_secop": self.categoria_secop,
            "tecnologico": self.tecnologico,
            "coincidencias_fuertes": self.coincidencias_fuertes,
            "faltantes_fuertes": self.faltantes_fuertes,
            "coincidencias_debiles": self.coincidencias_debiles,
            "razones": self.razones,
        }


def _valores_row(row: dict, cols: dict, claves: list[str]) -> str:
    for clave in claves:
        col = cols.get(clave)
        if col and col in row:
            valor = row.get(col)
            if valor and str(valor).strip().lower() not in ("nan", "none", ""):
                return str(valor)
    return ""


def _texto_secop_row(row: dict, cols: dict) -> str:
    partes = [
        _valores_row(row, cols, ["nombre"]),
        _valores_row(row, cols, ["descripcion"]),
        _valores_row(row, cols, ["categoria"]),
        _valores_row(row, cols, ["modalidad"]),
        _valores_row(row, cols, ["entidad"]),
        _valores_row(row, cols, ["departamento"]),
        _valores_row(row, cols, ["ciudad"]),
    ]
    return " ".join(p for p in partes if p).strip()


def clasificar_secop(texto: str, categoria: str | None = None, modalidad: str | None = None) -> ClasificacionSecop:
    texto_norm = _normalizar_texto(texto)
    categoria_norm = _normalizar_texto(categoria or "")
    modalidad_norm = _normalizar_texto(modalidad or "")
    combinado = f"{texto_norm} {categoria_norm} {modalidad_norm}".strip()

    reglas = [
        ("arrendamiento", ["arrendamiento", "alquiler", "canon de arrendamiento", "leasing"], False, True),
        ("talento humano", [
            "adulto mayor", "psicolog", "enfermer", "terapeuta", "docente",
            "apoyo administrativo", "actividad social", "servicios personales", "recurso humano",
        ], False, True),
        ("administrativa", [
            "apoyo administrativo", "operativo", "logistica", "mensajeria",
            "aseo", "vigilancia", "archivo fisico",
        ], False, True),
        ("tecnologia", [
            "software", "aplicacion", "api", "microservicios", "sap", "s4hana", "erp", "cloud",
            "ciberseguridad", "seguridad informatica", "iso 27001", "nist", "siem", "edr",
            "pentesting", "vulnerabilidades", "bi", "power bi", "dashboard", "documental", "orfeo",
            "infraestructura", "kubernetes", "docker", "servidor", "base de datos",
        ], True, False),
    ]

    for categoria_detectada, terminos, tecnologico, descartar_por_defecto in reglas:
        if any(termino in combinado for termino in terminos):
            return ClasificacionSecop(
                categoria=categoria_detectada,
                tecnologico=tecnologico,
                descartar=descartar_por_defecto,
                linea="tecnologia" if tecnologico else None,
                razones=[f"Coincide con categoria {categoria_detectada}"],
            )

    return ClasificacionSecop(
        categoria="indefinida",
        tecnologico=False,
        descartar=False,
        linea=None,
        razones=["Clasificacion no concluyente"],
    )


def construir_perfil_dict(perfil: PerfilComercial) -> dict[str, Any]:
    return {
        "empresa_id": perfil.empresa_id,
        "nombre_empresa": perfil.nombre_empresa,
        "lineas_negocio": [
            {
                "nombre": linea.nombre,
                "familia": linea.familia,
                "palabras_fuertes": linea.palabras_fuertes,
                "palabras_debiles": linea.palabras_debiles,
            }
            for linea in perfil.lineas_negocio
        ],
        "tipos_contrato_validos": perfil.tipos_contrato_validos,
        "tipos_excluir": perfil.tipos_excluir,
        "tipo_proceso_validos": perfil.tipo_proceso_validos,
        "tipo_proceso_excluir": perfil.tipo_proceso_excluir,
        "unspsc_validos": perfil.unspsc_validos,
        "unspsc_excluir": perfil.unspsc_excluir,
        "valor_minimo_oportunidad": perfil.valor_minimo_oportunidad,
    }


def evaluar_filtro_comercial(
    perfil: PerfilComercial,
    row: dict,
    cols: dict,
) -> tuple[ClasificacionSecop, list[str], dict[str, Any]]:
    texto = _texto_secop_row(row, cols)
    modalidad = _valores_row(row, cols, ["modalidad", "tipo_proceso", "tipo_contrato"])
    categoria = _valores_row(row, cols, ["categoria"])
    clasificacion = clasificar_secop(texto, categoria=categoria, modalidad=modalidad)
    razones: list[str] = list(clasificacion.razones)
    detalle: dict[str, Any] = {"clasificacion": clasificacion.categoria}

    valor_raw = _valores_row(row, cols, ["valor"])
    if perfil.valor_minimo_oportunidad:
        try:
            valor_numerico = float(re.sub(r"[^0-9.]", "", valor_raw or "0") or 0)
        except Exception:
            valor_numerico = 0.0
        detalle["valor"] = valor_numerico
        if valor_numerico and valor_numerico < perfil.valor_minimo_oportunidad:
            return clasificacion, [f"Valor por debajo del minimo configurado ({valor_numerico:.0f})"], detalle

    codigo_unspsc = re.sub(r"\D", "", categoria or "")
    detalle["unspsc"] = codigo_unspsc or None

    if perfil.unspsc_excluir and codigo_unspsc and any(codigo_unspsc.startswith(u[:4]) or codigo_unspsc == u for u in perfil.unspsc_excluir):
        return clasificacion, ["UNSPSC excluido por perfil comercial"], detalle
    if perfil.unspsc_validos and codigo_unspsc and not any(codigo_unspsc.startswith(u[:4]) or codigo_unspsc == u for u in perfil.unspsc_validos):
        razones.append("UNSPSC no habilitado para la empresa")

    texto_norm = _normalizar_texto(texto)
    if perfil.tipos_excluir and any(t in texto_norm for t in perfil.tipos_excluir):
        return clasificacion, ["Tipo de contrato excluido por perfil comercial"], detalle

    if perfil.tipos_contrato_validos:
        cumple_tipo = any(t in texto_norm for t in perfil.tipos_contrato_validos)
        detalle["tipo_contrato_ok"] = cumple_tipo
        if not cumple_tipo:
            razones.append("Tipo de contrato no reconocido en la oportunidad")

    if perfil.tipo_proceso_excluir and any(t in texto_norm for t in perfil.tipo_proceso_excluir):
        return clasificacion, ["Tipo de proceso excluido por perfil comercial"], detalle
    if perfil.tipo_proceso_validos:
        cumple_proceso = any(t in texto_norm for t in perfil.tipo_proceso_validos)
        detalle["tipo_proceso_ok"] = cumple_proceso
        if not cumple_proceso:
            razones.append("Tipo de proceso no estrategico para el perfil comercial")

    if clasificacion.descartar:
        return clasificacion, [f"Clasificacion comercial no aplicable: {clasificacion.categoria}"], detalle

    if not perfil.lineas_negocio:
        return clasificacion, [], detalle

    linea_mejor = None
    mejor_score = 0.0
    mejor_fuertes: list[str] = []
    mejor_debiles: list[str] = []
    mejor_faltantes: list[str] = []

    for linea in perfil.lineas_negocio:
        encontrados_fuertes, faltantes_fuertes = _buscar_terminos(texto, linea.palabras_fuertes)
        encontrados_debiles, _ = _buscar_terminos(texto, linea.palabras_debiles)
        score_fuertes = len(encontrados_fuertes) / max(len([x for x in linea.palabras_fuertes if x]), 1)
        score_debiles = len(encontrados_debiles) / max(len([x for x in linea.palabras_debiles if x]), 1) if linea.palabras_debiles else 0.0
        score_linea = (score_fuertes * 0.75) + (score_debiles * 0.25)
        if score_linea > mejor_score:
            mejor_score = score_linea
            linea_mejor = linea
            mejor_fuertes = encontrados_fuertes
            mejor_debiles = encontrados_debiles
            mejor_faltantes = faltantes_fuertes

    if not linea_mejor or mejor_score <= 0.0:
        if clasificacion.tecnologico and perfil.lineas_negocio:
            linea_mejor = next(
                (l for l in perfil.lineas_negocio if l.nombre == "Servicios tecnologicos generales"),
                perfil.lineas_negocio[0],
            )
            mejor_score = 0.15
            mejor_fuertes = []
            mejor_debiles = []
            mejor_faltantes = []
            razones.append("Linea de negocio inferida por clasificacion tecnologica")
        else:
            return clasificacion, ["No se detecta una linea de negocio compatible"], detalle

    if linea_mejor is None:
        return clasificacion, ["No se detecta una linea de negocio compatible"], detalle

    detalle["linea"] = linea_mejor.nombre
    detalle["familia"] = linea_mejor.familia
    detalle["coincidencias_fuertes"] = mejor_fuertes
    detalle["coincidencias_debiles"] = mejor_debiles
    detalle["faltantes_fuertes"] = mejor_faltantes
    return clasificacion, razones, detalle


def calcular_score_comercial(
    perfil: PerfilComercial,
    clasificacion: ClasificacionSecop,
    evaluacion_previa: dict[str, Any],
    score_ia: float,
) -> EvaluacionComercial:
    linea = evaluacion_previa.get("linea")
    familia = evaluacion_previa.get("familia")
    coincidencias_fuertes = evaluacion_previa.get("coincidencias_fuertes", [])
    faltantes_fuertes = evaluacion_previa.get("faltantes_fuertes", [])
    coincidencias_debiles = evaluacion_previa.get("coincidencias_debiles", [])
    razones = list(evaluacion_previa.get("razones", []))

    if not linea:
        return EvaluacionComercial(
            descartar=True,
            score_linea=0.0,
            score_fuertes=0.0,
            score_clasificacion=0.0,
            score_ia=0.0,
            score_contrato=0.0,
            score_final=0.0,
            linea=None,
            familia=None,
            categoria_secop=clasificacion.categoria,
            tecnologico=clasificacion.tecnologico,
            razones=razones + ["Sin linea de negocio compatible"],
        )

    perfil_linea = next((l for l in perfil.lineas_negocio if l.nombre == linea), None)
    fuertes_total = max(len(perfil_linea.palabras_fuertes) if perfil_linea else 0, 1)
    debiles_total = max(len(perfil_linea.palabras_debiles) if perfil_linea and perfil_linea.palabras_debiles else 0, 1)
    score_fuertes = len(coincidencias_fuertes) / fuertes_total
    score_debiles = len(coincidencias_debiles) / debiles_total if perfil_linea and perfil_linea.palabras_debiles else 0.0
    score_linea = (score_fuertes * 0.75) + (score_debiles * 0.25)

    faltantes_ratio = 1.0 - score_fuertes if fuertes_total else 1.0
    if faltantes_ratio >= 0.70:
        razones.append("Faltan mas del 70% de palabras fuertes")
    elif faltantes_ratio >= 0.50:
        razones.append("Faltan mas del 50% de palabras fuertes")

    if clasificacion.categoria == "tecnologia":
        score_clasificacion = 1.0
    elif clasificacion.categoria == "indefinida":
        score_clasificacion = 0.5
    else:
        score_clasificacion = 0.0

    score_contrato = 1.0
    if perfil.tipos_contrato_validos:
        score_contrato = 1.0 if evaluacion_previa.get("tipo_contrato_ok") else 0.4
    if perfil.tipo_proceso_validos:
        if evaluacion_previa.get("tipo_proceso_ok"):
            score_contrato = min(1.0, score_contrato + 0.2)
        else:
            score_contrato = min(score_contrato, 0.6)

    score_base = (
        score_linea * 0.30
        + score_fuertes * 0.25
        + score_clasificacion * 0.20
        + max(0.0, min(1.0, score_ia)) * 0.15
        + score_contrato * 0.10
    )

    if faltantes_ratio >= 0.70:
        score_base = min(score_base, 0.25)
    elif faltantes_ratio >= 0.50:
        score_base = min(score_base, 0.40)

    if not clasificacion.tecnologico and linea and perfil_linea and perfil_linea.familia in {"ERP", "SECURITY", "CLOUD", "DEV", "BI", "DOC"}:
        score_base = min(score_base, 0.80)

    score_final = float(max(0.0, min(1.0, score_base)))
    descartar = score_final <= 0.0
    if score_final < 0.40 and (faltantes_ratio >= 0.70 or clasificacion.descartar):
        descartar = True

    return EvaluacionComercial(
        descartar=descartar,
        score_linea=score_linea,
        score_fuertes=score_fuertes,
        score_clasificacion=score_clasificacion,
        score_ia=max(0.0, min(1.0, score_ia)),
        score_contrato=score_contrato,
        score_final=score_final,
        linea=linea,
        familia=familia,
        categoria_secop=clasificacion.categoria,
        tecnologico=clasificacion.tecnologico,
        coincidencias_fuertes=coincidencias_fuertes,
        faltantes_fuertes=faltantes_fuertes,
        coincidencias_debiles=coincidencias_debiles,
        razones=razones,
    )
