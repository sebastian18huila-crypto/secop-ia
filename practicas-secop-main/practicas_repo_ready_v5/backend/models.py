"""models.py - Motor IA con matching hibrido y reglas de negocio."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer

from config import settings


@dataclass(slots=True)
class AnalisisMatch:
    score: float
    score_semantico: float
    cobertura_tokens: float
    cobertura_critica: float
    jaccard: float
    secuencia: float
    familia_servicio: str | None
    familia_secop: str | None
    coincidencias: list[str] = field(default_factory=list)
    faltantes: list[str] = field(default_factory=list)
    coincidencias_criticas: list[str] = field(default_factory=list)
    faltantes_criticas: list[str] = field(default_factory=list)
    penalizaciones: list[str] = field(default_factory=list)
    bucket: str = ""
    resumen: str = ""

    def to_dict(self, score_reportado: float | None = None) -> dict[str, Any]:
        return {
            "score": float(self.score if score_reportado is None else score_reportado),
            "score_estimado": float(self.score),
            "score_semantico": float(self.score_semantico),
            "cobertura_tokens": float(self.cobertura_tokens),
            "cobertura_critica": float(self.cobertura_critica),
            "jaccard": float(self.jaccard),
            "secuencia": float(self.secuencia),
            "familia_servicio": self.familia_servicio,
            "familia_secop": self.familia_secop,
            "coincidencias": self.coincidencias,
            "faltantes": self.faltantes,
            "coincidencias_criticas": self.coincidencias_criticas,
            "faltantes_criticas": self.faltantes_criticas,
            "penalizaciones": self.penalizaciones,
            "bucket": self.bucket,
            "resumen": self.resumen,
        }


class MotorIA:
    """Matching hibrido: recuperacion por FAISS + reglas de negocio."""

    _instance = None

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

    FAMILY_DEFINITIONS = {
        "SAP": {
            "aliases": [
                "sap", "s4hana", "s 4hana", "s4 hana", "sap s4hana", "sap s 4hana",
                "sap business one", "business one", "hana", "ecc",
            ],
            "critical": ["sap", "s4hana", "erp"],
        },
        "ORACLE": {
            "aliases": ["oracle", "oracle cloud", "peoplesoft", "jd edwards", "jdedwards", "netsuite"],
            "critical": ["oracle", "erp"],
        },
        "SALESFORCE": {
            "aliases": ["salesforce", "sales cloud", "service cloud", "sfdc"],
            "critical": ["salesforce", "crm"],
        },
        "DYNAMICS": {
            "aliases": [
                "microsoft dynamics", "dynamics 365", "dynamics365", "d365",
                "navision", "business central",
            ],
            "critical": ["dynamics 365", "erp"],
        },
        "DEV": {
            "aliases": [
                "software", "desarrollo", "aplicaciones", "aplicacion web",
                "aplicacion movil", "api", "apis", "microservicios", "programacion",
                "web", "mobile", "frontend", "backend",
            ],
            "critical": ["software", "desarrollo", "aplicaciones"],
        },
        "CYBER": {
            "aliases": [
                "seguridad", "ciberseguridad", "vulnerabilidades", "auditoria",
                "iso 27001", "nist", "siem", "edr", "ransomware", "pentesting",
            ],
            "critical": ["seguridad", "ciberseguridad", "vulnerabilidades", "auditoria"],
        },
        "BI": {
            "aliases": [
                "datos", "analitica", "dashboard", "dashboards", "power bi", "tableau",
                "qlik", "etl", "data warehouse", "data lake",
            ],
            "critical": ["datos", "analitica", "dashboard", "power bi"],
        },
        "CLOUD": {
            "aliases": [
                "nube", "azure", "aws", "infraestructura", "kubernetes", "docker",
                "devsecops", "ci cd", "ci/cd", "cloud",
            ],
            "critical": ["nube", "azure", "aws", "infraestructura", "kubernetes"],
        },
        "DOC": {
            "aliases": [
                "gestion documental", "expediente", "documental", "orfeo", "ecm",
                "dms", "rpa", "bpm",
            ],
            "critical": ["gestion documental", "expediente", "documental"],
        },
        "POWER_BI": {
            "aliases": ["power bi", "powerbi", "tableau", "qlik"],
            "critical": ["power bi", "dashboards"],
        },
    }

    SERVICE_BOOSTS = {
        "SAP": {
            "strong": "SAP S4HANA ERP ABAP FI CO MM SD PP BASIS Business One",
            "weak": "finanzas compras inventario facturacion parametrizacion integracion migracion actualizacion soporte AMS",
        },
        "CYBER": {
            "strong": "seguridad ciberseguridad vulnerabilidades auditoria NIST ISO 27001 SIEM EDR pentesting ransomware Zero Trust",
            "weak": "cumplimiento riesgos respuesta a incidentes hardening monitoreo proteccion",
        },
        "CLOUD": {
            "strong": "nube Azure AWS Google Cloud Kubernetes Docker DevSecOps CI CD infraestructura",
            "weak": "servidores virtualizacion disaster recovery alta disponibilidad backup despliegue",
        },
        "DEV": {
            "strong": "software desarrollo aplicaciones web movil APIs REST GraphQL microservicios frontend backend",
            "weak": "arquitectura hexagonal integracion portales ciudadanos canales digitales",
        },
        "BI": {
            "strong": "datos analitica dashboard Power BI Tableau Qlik ETL Data Warehouse Data Lake",
            "weak": "indicadores reportes inteligencia de negocios visualizacion machine learning",
        },
        "DOC": {
            "strong": "gestion documental expediente digital ECM DMS RPA BPM ORFEO firma electronica",
            "weak": "workflow automatizacion procesos pqrs archivo digital",
        },
    }

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.backend = settings.IA_BACKEND.lower().strip()
            cls._instance.model = None
            cls._instance._usar_tfidf = False
            cls._instance._usar_hashing = False

            if cls._instance.backend in {"hashing", "hash"}:
                cls._instance._usar_hashing = True
                print("[IA] Usando backend local HashingVectorizer (modo explicito)", flush=True)
                cls._instance.model = HashingVectorizer(
                    n_features=1024,
                    alternate_sign=False,
                    norm="l2",
                    ngram_range=(1, 2),
                    lowercase=True,
                )
            else:
                cls._instance._usar_tfidf = True
                print("[IA] Usando backend local TF-IDF", flush=True)
                cls._instance.model = TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    lowercase=True,
                    norm="l2",
                    min_df=1,
                )
        return cls._instance

    def generar_embeddings(self, textos: list, fit: bool = False) -> np.ndarray:
        if self._usar_tfidf:
            fitted = hasattr(self.model, "vocabulary_")
            if fit or not fitted:
                return self.model.fit_transform(textos).astype(np.float32).toarray()
            return self.model.transform(textos).astype(np.float32).toarray()
        if self._usar_hashing:
            return self.model.transform(textos).astype(np.float32).toarray()
        return self.model.encode(
            textos,
            normalize_embeddings=True,
            batch_size=32,
            show_progress_bar=len(textos) > 50,
        )

    @staticmethod
    def normalizar_texto(texto: str) -> str:
        texto = unicodedata.normalize("NFKD", texto or "")
        texto = "".join(c for c in texto if not unicodedata.combining(c))
        texto = texto.lower()
        texto = re.sub(r"[^a-z0-9\s]+", " ", texto)
        return re.sub(r"\s+", " ", texto).strip()

    @classmethod
    def normalizar_compacto(cls, texto: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", cls.normalizar_texto(texto))

    @classmethod
    def tokenizar(cls, texto: str) -> set[str]:
        return {
            token for token in cls.normalizar_texto(texto).split()
            if len(token) >= 3 and token not in cls.GENERIC_TOKENS
        }

    @classmethod
    def _detectar_familia(cls, texto: str) -> tuple[str | None, list[str]]:
        compacto = cls.normalizar_compacto(texto)
        for familia, datos in cls.FAMILY_DEFINITIONS.items():
            for alias in datos["aliases"]:
                alias_compacto = cls.normalizar_compacto(alias)
                if alias_compacto and alias_compacto in compacto:
                    return familia, [alias]
        return None, []

    @classmethod
    def _canonical_family(cls, valor: str | None) -> str | None:
        if not valor:
            return None
        valor_norm = cls.normalizar_texto(valor)
        mapa = {
            "sap": "SAP",
            "oracle": "ORACLE",
            "salesforce": "SALESFORCE",
            "dynamics": "DYNAMICS",
            "power bi": "POWER_BI",
            "powerbi": "POWER_BI",
            "bi": "BI",
            "cloud": "CLOUD",
            "dev": "DEV",
            "cyber": "CYBER",
            "doc": "DOC",
        }
        return mapa.get(valor_norm, valor.strip().upper())

    @classmethod
    def _terminos_criticos(
        cls,
        texto_servicio: str,
        familia_servicio: str | None,
        keywords_obligatorias: list[str] | None = None,
        tecnologias: list[str] | None = None,
        areas_funcionales: list[str] | None = None,
    ) -> list[str]:
        base: list[str] = []

        for coleccion in [keywords_obligatorias, tecnologias, areas_funcionales]:
            if not coleccion:
                continue
            for termino in coleccion:
                termino_norm = cls.normalizar_texto(termino)
                if termino_norm and termino_norm not in cls.GENERIC_TOKENS and termino_norm not in base:
                    base.append(termino_norm)

        if not base:
            for token in cls.normalizar_texto(texto_servicio).split():
                if len(token) >= 3 and token not in cls.GENERIC_TOKENS and token not in base:
                    base.append(token)

        if familia_servicio and familia_servicio in cls.FAMILY_DEFINITIONS:
            for term in cls.FAMILY_DEFINITIONS[familia_servicio]["critical"]:
                term_norm = cls.normalizar_texto(term)
                if term_norm and term_norm not in base:
                    base.insert(0, term_norm)

        return base[:12]

    @classmethod
    def _contiene_termino(cls, texto: str, termino: str) -> bool:
        termino_norm = cls.normalizar_texto(termino)
        if not termino_norm:
            return False
        texto_norm = cls.normalizar_texto(texto)
        if " " in termino_norm:
            return cls.normalizar_compacto(termino_norm) in cls.normalizar_compacto(texto_norm)
        return termino_norm in texto_norm.split()

    @staticmethod
    def _bucket(score: float, cobertura_critica: float) -> str:
        if score >= 0.90 and cobertura_critica >= 0.90:
            return "coincidencia casi exacta"
        if score >= 0.75 and cobertura_critica >= 0.70:
            return "coincidencia fuerte"
        if score >= 0.60:
            return "coincidencia relevante"
        return "coincidencia parcial"

    def analizar_match(
        self,
        texto_secop: str,
        texto_servicio: str,
        score_base: float,
        categoria: str | None = None,
        familia_servicio: str | None = None,
        keywords_obligatorias: list[str] | None = None,
        tecnologias: list[str] | None = None,
        areas_funcionales: list[str] | None = None,
    ) -> AnalisisMatch:
        texto_secop_norm = self.normalizar_texto(texto_secop)
        texto_servicio_norm = self.normalizar_texto(texto_servicio)
        exacto = texto_secop_norm == texto_servicio_norm

        tokens_secop_raw = set(texto_secop_norm.split())
        tokens_servicio_raw = set(texto_servicio_norm.split())
        tokens_secop = self.tokenizar(texto_secop)
        tokens_servicio = self.tokenizar(texto_servicio)
        interseccion = tokens_secop & tokens_servicio
        union = tokens_secop | tokens_servicio

        cobertura_tokens = len(interseccion) / max(len(tokens_servicio), 1)
        jaccard = len(interseccion) / max(len(union), 1)
        secuencia = SequenceMatcher(None, texto_secop_norm, texto_servicio_norm).ratio()
        score_semantico = float(max(0.0, min(1.0, score_base)))

        familia_detectada, _ = self._detectar_familia(texto_servicio)
        familia_servicio = self._canonical_family(familia_servicio) or familia_detectada
        familia_secop, _ = self._detectar_familia(texto_secop)
        terminos_criticos = self._terminos_criticos(
            texto_servicio,
            familia_servicio,
            keywords_obligatorias=keywords_obligatorias,
            tecnologias=tecnologias,
            areas_funcionales=areas_funcionales,
        )
        coincidencias_criticas = [t for t in terminos_criticos if self._contiene_termino(texto_secop, t)]
        faltantes_criticas = [t for t in terminos_criticos if t not in coincidencias_criticas]

        def _normalizar_lista(coleccion: list[str] | None) -> list[str]:
            if not coleccion:
                return []
            salida: list[str] = []
            for item in coleccion:
                valor = self.normalizar_texto(item)
                if valor and valor not in salida and valor not in self.GENERIC_TOKENS:
                    salida.append(valor)
            return salida

        kw_terms = _normalizar_lista(keywords_obligatorias)
        tech_terms = _normalizar_lista(tecnologias)
        area_terms = _normalizar_lista(areas_funcionales)
        family_terms = []
        if familia_servicio and familia_servicio in self.FAMILY_DEFINITIONS:
            family_terms = [self.normalizar_texto(t) for t in self.FAMILY_DEFINITIONS[familia_servicio]["critical"]]

        def _coverage(terms: list[str]) -> float:
            if not terms:
                return 0.0
            encontrados = sum(1 for term in terms if self._contiene_termino(texto_secop, term))
            return encontrados / len(terms)

        cobertura_keywords = _coverage(kw_terms)
        cobertura_tecnologias = _coverage(tech_terms)
        cobertura_areas = _coverage(area_terms)
        cobertura_familia = 1.0 if familia_servicio and familia_secop == familia_servicio else 0.0

        cobertura_critica = (
            cobertura_keywords * 0.40
            + cobertura_tecnologias * 0.25
            + cobertura_areas * 0.15
            + cobertura_familia * 0.20
        )

        grupos_evidencia = sum(
            1 for cov in [cobertura_keywords, cobertura_tecnologias, cobertura_areas] if cov > 0
        )
        if cobertura_familia:
            piso_por_grupos = {
                1: 0.60,
                2: 0.75,
                3: 0.88,
            }.get(grupos_evidencia, 0.0)
            cobertura_critica = max(cobertura_critica, piso_por_grupos)

        score = (
            score_semantico * 0.40
            + cobertura_critica * 0.30
            + cobertura_tokens * 0.15
            + jaccard * 0.10
            + secuencia * 0.05
        )

        coincidencias = sorted(tokens_secop_raw & tokens_servicio_raw)
        faltantes = [t for t in sorted(tokens_servicio_raw) if t not in tokens_secop_raw]
        penalizaciones: list[str] = []
        techo = 1.0

        if categoria:
            categoria_norm = self.normalizar_texto(categoria)
            if categoria_norm and categoria_norm in texto_secop_norm:
                score += 0.02
                penalizaciones.append(f"Refuerzo por categoria {categoria_norm}")

        if familia_servicio:
            familia_es_critica = familia_servicio in self.FAMILY_DEFINITIONS
            if familia_secop == familia_servicio:
                score += 0.08 * cobertura_critica
                if cobertura_critica >= 0.90 and cobertura_tokens >= 0.85:
                    techo = 1.0
                elif cobertura_critica >= 0.70:
                    techo = 0.90
                else:
                    techo = 0.80
            elif familia_secop:
                if familia_es_critica:
                    score *= 0.58
                    techo = 0.72
                    penalizaciones.append(
                        f"Familia tecnologica distinta: servicio {familia_servicio} vs SECOP {familia_secop}"
                    )
                else:
                    score *= 0.95
                    techo = 0.90
                    penalizaciones.append(f"Familia de negocio no detectada en SECOP: {familia_servicio}")
            else:
                if familia_es_critica:
                    score *= 0.18
                    techo = 0.35
                    penalizaciones.append(f"Falta la familia tecnologica critica {familia_servicio}")
                else:
                    score *= 0.98
                    techo = 0.90
                    penalizaciones.append(f"No aparece la familia {familia_servicio} en la oportunidad")

        faltantes_ratio = 1.0 - cobertura_critica
        if faltantes_criticas:
            if faltantes_ratio >= 0.70:
                score = min(score, 0.25)
            elif faltantes_ratio >= 0.50:
                score = min(score, 0.40)
            else:
                score *= 0.88
            penalizaciones.append("Faltan terminos criticos necesarios para validar el servicio")
            penalizaciones.append(
                "Faltan terminos criticos: " + ", ".join(faltantes_criticas[:6])
            )

        if (
            not familia_secop
            and cobertura_critica == 0
            and cobertura_tokens <= 0.15
            and jaccard <= 0.10
        ):
            score = min(score * 0.45, 0.40)
            techo = min(techo, 0.40)
            penalizaciones.append(
                "Bajo solapamiento real: se penaliza coincidencia apoyada solo en terminos genericos"
            )

        if familia_servicio and familia_servicio in self.FAMILY_DEFINITIONS:
            if cobertura_critica <= 0.25:
                score = min(score * 0.35, 0.40)
                techo = min(techo, 0.40)
                penalizaciones.append(f"Cobertura critica insuficiente para {familia_servicio}")
            elif cobertura_critica <= 0.50 and familia_secop is None:
                score *= 0.55
                techo = min(techo, 0.55)
                penalizaciones.append(f"Cobertura critica baja para familia tecnica {familia_servicio}")

        if exacto:
            score = 1.0
        else:
            score = min(score * 1.25, techo)

        score = float(max(0.0, min(1.0, score)))
        bucket = self._bucket(score, cobertura_critica)
        razon = (
            f"{bucket}. "
            f"Coincidencias: {', '.join(coincidencias[:6]) or 'ninguna'}. "
            f"Faltantes criticos: {', '.join(faltantes_criticas[:6]) or 'ninguno'}."
        )
        if familia_servicio and familia_secop and familia_servicio != familia_secop:
            razon += f" Familia detectada en SECOP: {familia_secop}; servicio: {familia_servicio}."
        elif familia_servicio and not familia_secop:
            razon += f" No aparece la familia {familia_servicio} en la oportunidad."

        return AnalisisMatch(
            score=score,
            score_semantico=score_semantico,
            cobertura_tokens=cobertura_tokens,
            cobertura_critica=cobertura_critica,
            jaccard=jaccard,
            secuencia=secuencia,
            familia_servicio=familia_servicio,
            familia_secop=familia_secop,
            coincidencias=coincidencias[:12],
            faltantes=faltantes[:12],
            coincidencias_criticas=coincidencias_criticas[:12],
            faltantes_criticas=faltantes_criticas[:12],
            penalizaciones=penalizaciones,
            bucket=bucket,
            resumen=razon,
        )

    def puntuar_match(
        self,
        texto_secop: str,
        texto_servicio: str,
        score_base: float,
        categoria: str | None = None,
        familia_servicio: str | None = None,
        keywords_obligatorias: list[str] | None = None,
        tecnologias: list[str] | None = None,
        areas_funcionales: list[str] | None = None,
    ) -> float:
        return self.analizar_match(
            texto_secop,
            texto_servicio,
            score_base,
            categoria,
            familia_servicio,
            keywords_obligatorias,
            tecnologias,
            areas_funcionales,
        ).score

    def explicar_match(
        self,
        texto_secop: str,
        texto_servicio: str,
        score_base: float,
        categoria: str | None = None,
        familia_servicio: str | None = None,
        keywords_obligatorias: list[str] | None = None,
        tecnologias: list[str] | None = None,
        areas_funcionales: list[str] | None = None,
        score_reportado: float | None = None,
    ) -> dict[str, Any]:
        analisis = self.analizar_match(
            texto_secop,
            texto_servicio,
            score_base,
            categoria,
            familia_servicio,
            keywords_obligatorias,
            tecnologias,
            areas_funcionales,
        )
        return analisis.to_dict(score_reportado=score_reportado if score_reportado is not None else analisis.score)

    def enriquecer_servicio(
        self,
        nombre: str,
        categoria: str = None,
        familia: str | None = None,
        fabricante: str | None = None,
        tecnologias: list[str] | None = None,
        areas_funcionales: list[str] | None = None,
        keywords_obligatorias: list[str] | None = None,
        keywords_opcionales: list[str] | None = None,
    ) -> str:
        """Expande el texto del servicio sin meter demasiado ruido generico."""

        extra: list[str] = []
        key_boost = self._canonical_family(familia or categoria)
        boost = self.SERVICE_BOOSTS.get(key_boost or "")
        if boost:
            extra.append(boost["strong"])
            # Se agrega un contexto debil corto para mantener recall sin inflar ruido.
            extra.append(boost["weak"])
        if fabricante:
            extra.append(fabricante)
        for coleccion in [tecnologias, areas_funcionales, keywords_obligatorias, keywords_opcionales]:
            if coleccion:
                extra.extend([x for x in coleccion if x])

        nombre_norm = self.normalizar_texto(nombre)
        if "sap" in nombre_norm:
            extra.append("SAP S4HANA ERP FI CO ABAP BASIS")
        if "s 4hana" in nombre_norm or "s4hana" in nombre_norm:
            extra.append("S4HANA ERP integracion migracion upgrade")
        if "business one" in nombre_norm:
            extra.append("SAP Business One ERP contabilidad inventario")
        if "ams" in nombre_norm or "mantenimiento" in nombre_norm or "soporte" in nombre_norm:
            extra.append("soporte correctivo evolutivo parametrizacion")
        if "ciberseguridad" in nombre_norm or "pentesting" in nombre_norm:
            extra.append("NIST ISO 27001 SIEM EDR vulnerabilidades")
        if "cloud" in nombre_norm or "kubernetes" in nombre_norm or "docker" in nombre_norm:
            extra.append("nube servidores contenedores alta disponibilidad")
        if "power bi" in nombre_norm or "tableau" in nombre_norm or "qlik" in nombre_norm:
            extra.append("tableros indicadores reportes")
        if "gestion documental" in nombre_norm or "expediente digital" in nombre_norm:
            extra.append("orfeo dms ecm firma electronica")

        return f"{nombre}. {' '.join(extra)}".strip()

    def enriquecer_licitacion(self, row: dict, cols: dict) -> str:
        """Construye un texto enriquecido de la licitacion."""

        partes = []

        titulo = str(row.get(cols.get("nombre", ""), "")).strip()
        if titulo:
            partes.append(f"Licitacion: {titulo}")

        desc = str(row.get(cols.get("descripcion", ""), "")).strip()
        if desc:
            partes.append(f"Objeto: {desc[:400]}")

        cat = str(row.get(cols.get("categoria", ""), "")).strip()
        if cat and cat not in ("None", "nan", ""):
            partes.append(f"Categoria: {cat}")

        modal = str(row.get(cols.get("modalidad", ""), "")).strip()
        if modal and modal not in ("None", "nan", ""):
            partes.append(f"Modalidad: {modal}")

        entidad = str(row.get(cols.get("entidad", ""), "")).strip()
        if entidad:
            partes.append(f"Entidad: {entidad}")

        return ". ".join(partes)
