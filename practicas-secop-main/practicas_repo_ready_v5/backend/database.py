"""
database.py — Modelos ORM multiempresa con roles, branding, destinatarios y gobernanza.
Roles: SUPERADMIN | ADMIN | ANALISTA | VIEWER
"""
import enum
import json
from datetime import datetime
from typing import Generator

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, Float, ForeignKey,
    Integer, String, Text, UniqueConstraint, create_engine, event,
)
from sqlalchemy import inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

from config import settings
from utils.commercial import DEFAULT_PERFIL_COMERCIAL


# ── Engine ────────────────────────────────────────────────────────────────────
def _build_engine():
    url = settings.DATABASE_URL
    if url.startswith("sqlite"):
        eng = create_engine(
            url,
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(eng, "connect")
        def set_sqlite_pragma(dbapi_conn, _):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
        return eng
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


# ── Enums ─────────────────────────────────────────────────────────────────────
class RolUsuario(str, enum.Enum):
    SUPERADMIN = "SUPERADMIN"
    ADMIN      = "ADMIN"
    ANALISTA   = "ANALISTA"
    VIEWER     = "VIEWER"


class EstadoNotificacion(str, enum.Enum):
    PENDIENTE      = "PENDIENTE"
    ENVIADO_EMAIL  = "ENVIADO_EMAIL"
    ENVIADO_WA     = "ENVIADO_WA"
    COMPLETO       = "COMPLETO"


class EstadoJob(str, enum.Enum):
    PENDIENTE   = "PENDIENTE"
    PROCESANDO  = "PROCESANDO"
    COMPLETADO  = "COMPLETADO"
    ERROR       = "ERROR"


# ── Modelos ───────────────────────────────────────────────────────────────────
class Empresa(Base):
    __tablename__ = "empresas"

    id                       = Column(Integer, primary_key=True, autoincrement=True)
    nombre                   = Column(String(255), nullable=False, unique=True, index=True)
    nit                      = Column(String(80), nullable=True)
    dominio                  = Column(String(255), nullable=True)
    sectores_secop           = Column(Text, nullable=True)
    logo_url                 = Column(Text, nullable=True)
    color_primary            = Column(String(20), default="#1a56db")
    color_secondary          = Column(String(20), default="#0e3a8c")
    correo_emisor            = Column(String(255), nullable=True)
    correo_contrasena        = Column(String(255), nullable=True)
    url_api_whatsapp         = Column(String(500), nullable=True)
    token_whatsapp           = Column(String(500), nullable=True)
    activo                   = Column(Boolean, default=True, index=True)
    creado_en                = Column(DateTime, default=datetime.now)

    usuarios                 = relationship("Usuario", back_populates="empresa")
    servicios                = relationship("ServicioCatalogo", back_populates="empresa")
    destinatarios            = relationship("DestinatarioNotificacion", back_populates="empresa")
    perfil_comercial         = relationship(
        "PerfilComercialEmpresa",
        back_populates="empresa",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PerfilComercialEmpresa(Base):
    __tablename__ = "perfil_comercial_empresas"
    __table_args__ = (
        UniqueConstraint("empresa_id", name="uq_perfil_comercial_empresa"),
    )

    id                         = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id                 = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    nombre_empresa             = Column(String(255), nullable=False)
    lineas_negocio_json        = Column(Text, nullable=False, default="[]")
    tipos_contrato_validos_json = Column(Text, nullable=True)
    tipos_excluir_json         = Column(Text, nullable=True)
    tipo_proceso_validos_json  = Column(Text, nullable=True)
    tipo_proceso_excluir_json  = Column(Text, nullable=True)
    unspsc_validos_json        = Column(Text, nullable=True)
    unspsc_excluir_json        = Column(Text, nullable=True)
    valor_minimo_oportunidad   = Column(Float, nullable=True)
    activo                     = Column(Boolean, default=True)
    creado_en                  = Column(DateTime, default=datetime.now)
    actualizado_en             = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    empresa                    = relationship("Empresa", back_populates="perfil_comercial")

    @property
    def lineas_negocio(self):
        try:
            return json.loads(self.lineas_negocio_json or "[]")
        except Exception:
            return []

    @property
    def tipos_contrato_validos(self):
        try:
            return json.loads(self.tipos_contrato_validos_json or "[]")
        except Exception:
            return []

    @property
    def tipos_excluir(self):
        try:
            return json.loads(self.tipos_excluir_json or "[]")
        except Exception:
            return []

    @property
    def tipo_proceso_validos(self):
        try:
            return json.loads(self.tipo_proceso_validos_json or "[]")
        except Exception:
            return []

    @property
    def tipo_proceso_excluir(self):
        try:
            return json.loads(self.tipo_proceso_excluir_json or "[]")
        except Exception:
            return []

    @property
    def unspsc_validos(self):
        try:
            return json.loads(self.unspsc_validos_json or "[]")
        except Exception:
            return []

    @property
    def unspsc_excluir(self):
        try:
            return json.loads(self.unspsc_excluir_json or "[]")
        except Exception:
            return []

    def aplicar_dict(self, data: dict) -> None:
        self.nombre_empresa = data.get("nombre_empresa") or self.nombre_empresa
        self.lineas_negocio_json = json.dumps(data.get("lineas_negocio") or [], ensure_ascii=False)
        self.tipos_contrato_validos_json = json.dumps(data.get("tipos_contrato_validos") or [], ensure_ascii=False)
        self.tipos_excluir_json = json.dumps(data.get("tipos_excluir") or [], ensure_ascii=False)
        self.tipo_proceso_validos_json = json.dumps(data.get("tipo_proceso_validos") or [], ensure_ascii=False)
        self.tipo_proceso_excluir_json = json.dumps(data.get("tipo_proceso_excluir") or [], ensure_ascii=False)
        self.unspsc_validos_json = json.dumps(data.get("unspsc_validos") or [], ensure_ascii=False)
        self.unspsc_excluir_json = json.dumps(data.get("unspsc_excluir") or [], ensure_ascii=False)
        valor = data.get("valor_minimo_oportunidad")
        self.valor_minimo_oportunidad = float(valor) if valor not in (None, "") else None


class Usuario(Base):
    __tablename__ = "usuarios"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id       = Column(Integer, ForeignKey("empresas.id", ondelete="SET NULL"), nullable=True, index=True)
    email            = Column(String(255), unique=True, nullable=False, index=True)
    nombre           = Column(String(255), nullable=False)
    hashed_password  = Column(String(255), nullable=False)
    rol              = Column(Enum(RolUsuario), default=RolUsuario.VIEWER, nullable=False)
    activo           = Column(Boolean, default=True)
    ultimo_acceso    = Column(DateTime, nullable=True)
    creado_en        = Column(DateTime, default=datetime.now)

    empresa          = relationship("Empresa", back_populates="usuarios")

    @property
    def es_admin(self) -> bool:
        return self.rol in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN)

    @property
    def empresa_nombre(self) -> str | None:
        return self.empresa.nombre if self.empresa else None


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id        = Column(Integer, primary_key=True, autoincrement=True)
    email     = Column(String(255), nullable=False, index=True)
    token     = Column(String(255), nullable=False, unique=True, index=True)
    usado     = Column(Boolean, default=False)
    expira_en = Column(DateTime, nullable=False)
    creado_en = Column(DateTime, default=datetime.now)


class ServicioCatalogo(Base):
    __tablename__ = "catalogo_servicios"
    __table_args__ = (
        UniqueConstraint("empresa_id", "nombre_servicio", name="uq_servicio_empresa_nombre"),
    )

    id              = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id      = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    nombre_servicio = Column(String(500), nullable=False)
    descripcion     = Column(Text, nullable=True)
    categoria       = Column(String(100), nullable=True)
    familia         = Column(String(50), nullable=True)
    fabricante      = Column(String(100), nullable=True)
    tecnologias     = Column(Text, nullable=True)
    areas_funcionales = Column(Text, nullable=True)
    keywords_obligatorias = Column(Text, nullable=True)
    keywords_opcionales   = Column(Text, nullable=True)
    activo          = Column(Boolean, default=True)
    creado_en       = Column(DateTime, default=datetime.now)
    creado_por      = Column(String(255), nullable=True)

    empresa         = relationship("Empresa", back_populates="servicios")


class MatchOportunidad(Base):
    __tablename__ = "matches_oportunidades"
    __table_args__ = (
        UniqueConstraint("empresa_id", "id_proceso_secop", name="uq_match_empresa_proceso"),
    )

    id                     = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id             = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    id_proceso_secop       = Column(String(255), nullable=False, index=True)
    notice_uid             = Column(String(255), nullable=True, index=True)
    url_proceso_secop      = Column(Text, nullable=True)
    entidad_publica        = Column(String(500), nullable=False)
    departamento           = Column(String(255), nullable=True)
    ciudad                 = Column(String(255), nullable=True)
    descripcion_licitacion = Column(Text, nullable=False)
    servicio_relacionado   = Column(String(500), nullable=False)
    score_ia               = Column(Float, nullable=False)
    fecha_limite           = Column(String(50), nullable=False)
    modalidad              = Column(String(255), nullable=True)
    valor_estimado         = Column(String(100), nullable=True)
    fecha_descubrimiento   = Column(DateTime, default=datetime.now)
    estado_notificacion    = Column(
        Enum(EstadoNotificacion),
        default=EstadoNotificacion.PENDIENTE,
    )


class ConfigScheduler(Base):
    __tablename__ = "config_scheduler"
    __table_args__ = (
        UniqueConstraint("empresa_id", name="uq_scheduler_empresa"),
    )

    id             = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id     = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    hora_manana    = Column(String(10), default="09:00")
    hora_tarde     = Column(String(10), default="15:00")
    activo         = Column(Boolean, default=True)
    umbral_ia      = Column(Float, default=0.50)
    filtro_depto   = Column(String(255), nullable=True)
    actualizado_en = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class DestinatarioNotificacion(Base):
    __tablename__ = "destinatarios_notificacion"

    id                = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id        = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    nombre            = Column(String(255), nullable=False)
    email             = Column(String(255), nullable=True)
    telefono_whatsapp = Column(String(50), nullable=True)
    recibe_email      = Column(Boolean, default=True)
    recibe_whatsapp   = Column(Boolean, default=False)
    activo            = Column(Boolean, default=True)
    creado_en         = Column(DateTime, default=datetime.now)
    creado_por        = Column(String(255), nullable=True)

    empresa           = relationship("Empresa", back_populates="destinatarios")


class LiberacionProcesosLog(Base):
    __tablename__ = "liberacion_procesos_log"

    id                   = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id            = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    usuario_id            = Column(Integer, nullable=True)
    email                 = Column(String(255), nullable=True)
    filtros               = Column(Text, nullable=True)
    registros_eliminados  = Column(Integer, default=0)
    creado_en             = Column(DateTime, default=datetime.now)


class PipelineJob(Base):
    __tablename__ = "pipeline_jobs"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    tipo            = Column(String(50), nullable=False, index=True)
    empresa_id      = Column(Integer, ForeignKey("empresas.id", ondelete="CASCADE"), nullable=False, index=True)
    usuario_id      = Column(Integer, nullable=True)
    email           = Column(String(255), nullable=True)
    request_id      = Column(String(64), nullable=True, index=True)
    estado          = Column(Enum(EstadoJob), default=EstadoJob.PENDIENTE, nullable=False, index=True)
    payload_json    = Column(Text, nullable=True)
    resultado_json  = Column(Text, nullable=True)
    error           = Column(Text, nullable=True)
    creado_en       = Column(DateTime, default=datetime.now, index=True)
    iniciado_en     = Column(DateTime, nullable=True)
    finalizado_en   = Column(DateTime, nullable=True)

    @property
    def payload(self) -> dict:
        try:
            return json.loads(self.payload_json or "{}")
        except Exception:
            return {}

    @property
    def resultado(self) -> dict:
        try:
            return json.loads(self.resultado_json or "{}")
        except Exception:
            return {}


class RequestLog(Base):
    __tablename__ = "request_logs"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    request_id    = Column(String(64), nullable=False, index=True)
    metodo        = Column(String(10), nullable=False)
    path          = Column(String(255), nullable=False, index=True)
    status_code   = Column(Integer, nullable=False)
    duracion_ms   = Column(Float, nullable=False)
    ip            = Column(String(50), nullable=True)
    user_agent    = Column(Text, nullable=True)
    usuario_id    = Column(Integer, nullable=True, index=True)
    email         = Column(String(255), nullable=True, index=True)
    empresa_id    = Column(Integer, nullable=True, index=True)
    error         = Column(Text, nullable=True)
    creado_en     = Column(DateTime, default=datetime.now, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    empresa_id = Column(Integer, nullable=True, index=True)
    usuario_id = Column(Integer, nullable=True)
    email      = Column(String(255), nullable=True)
    accion     = Column(String(100), nullable=False)
    detalle    = Column(Text, nullable=True)
    ip         = Column(String(50), nullable=True)
    creado_en  = Column(DateTime, default=datetime.now)


# ── Dependency ────────────────────────────────────────────────────────────────
def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Seed inicial ──────────────────────────────────────────────────────────────
def inicializar_base_de_datos() -> None:
    Base.metadata.create_all(bind=engine)
    _asegurar_columnas_empresas()
    _asegurar_columnas_servicios()
    _asegurar_columnas_matches()
    db = SessionLocal()
    try:
        empresa = _seed_empresa(db)
        _seed_admin(db, empresa)
        _seed_catalogo(db, empresa)
        _seed_perfil_comercial(db, empresa)
        _backfill_servicios_estructurados(db)
        _seed_scheduler(db, empresa)
        _seed_destinatarios(db, empresa)
        db.commit()
    finally:
        db.close()


def _asegurar_columnas_servicios() -> None:
    inspector = inspect(engine)
    columnas = {col["name"] for col in inspector.get_columns("catalogo_servicios")}
    definiciones = {
        "familia": "VARCHAR(50)",
        "fabricante": "VARCHAR(100)",
        "tecnologias": "TEXT",
        "areas_funcionales": "TEXT",
        "keywords_obligatorias": "TEXT",
        "keywords_opcionales": "TEXT",
    }
    faltantes = [nombre for nombre in definiciones if nombre not in columnas]
    if not faltantes:
        return
    with engine.begin() as conn:
        for nombre in faltantes:
            conn.execute(text(f"ALTER TABLE catalogo_servicios ADD COLUMN {nombre} {definiciones[nombre]}"))


def _asegurar_columnas_matches() -> None:
    inspector = inspect(engine)
    columnas = {col["name"] for col in inspector.get_columns("matches_oportunidades")}
    faltantes = []
    if "notice_uid" not in columnas:
        faltantes.append(("notice_uid", "VARCHAR(255)"))
    if "url_proceso_secop" not in columnas:
        faltantes.append(("url_proceso_secop", "TEXT"))
    if not faltantes:
        return
    with engine.begin() as conn:
        for nombre, tipo in faltantes:
            conn.execute(text(f"ALTER TABLE matches_oportunidades ADD COLUMN {nombre} {tipo}"))


def _asegurar_columnas_empresas() -> None:
    inspector = inspect(engine)
    columnas = {col["name"] for col in inspector.get_columns("empresas")}
    if "sectores_secop" in columnas:
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE empresas ADD COLUMN sectores_secop TEXT"))


def _backfill_servicios_estructurados(db: Session) -> None:
    servicios = db.query(ServicioCatalogo).all()
    if not servicios:
        return

    defaults = {
        "SAP": {
            "familia": "SAP",
            "fabricante": "SAP",
            "tecnologias": ["SAP", "S/4HANA", "ERP"],
            "areas_funcionales": ["Finanzas", "Presupuesto", "Compras"],
            "keywords_obligatorias": ["SAP", "S/4HANA", "ERP"],
            "keywords_opcionales": ["FI", "CO", "MM", "SD", "PP", "ABAP", "BASIS", "parametrizacion", "integracion"],
        },
        "Cyber": {
            "familia": "Cyber",
            "fabricante": "N/A",
            "tecnologias": ["NIST", "ISO 27001", "SIEM", "EDR"],
            "areas_funcionales": ["Seguridad", "Riesgos", "Cumplimiento"],
            "keywords_obligatorias": ["ciberseguridad", "seguridad", "ISO 27001"],
            "keywords_opcionales": ["pentesting", "vulnerabilidades", "ransomware", "Zero Trust", "NIST"],
        },
        "Cloud": {
            "familia": "Cloud",
            "fabricante": "AWS/Azure/Google",
            "tecnologias": ["AWS", "Azure", "Google Cloud", "Kubernetes", "Docker"],
            "areas_funcionales": ["Infraestructura", "DevOps", "Continuidad"],
            "keywords_obligatorias": ["cloud", "AWS", "Azure"],
            "keywords_opcionales": ["migracion", "virtualizacion", "alta disponibilidad", "disaster recovery"],
        },
        "Dev": {
            "familia": "Dev",
            "fabricante": "N/A",
            "tecnologias": ["Web", "APIs", "Microservicios", "React", "Angular", "Flutter"],
            "areas_funcionales": ["Desarrollo", "Integracion", "Portales"],
            "keywords_obligatorias": ["software", "desarrollo", "aplicaciones"],
            "keywords_opcionales": ["REST", "GraphQL", "microservicios", "arquitectura hexagonal"],
        },
        "BI": {
            "familia": "BI",
            "fabricante": "Microsoft/IBM/Qlik",
            "tecnologias": ["Power BI", "Tableau", "Qlik", "ETL", "Data Warehouse"],
            "areas_funcionales": ["Analitica", "Reportes", "Indicadores"],
            "keywords_obligatorias": ["BI", "analitica", "dashboard"],
            "keywords_opcionales": ["Power BI", "Tableau", "Qlik", "Databricks", "Synapse"],
        },
        "Doc": {
            "familia": "Doc",
            "fabricante": "N/A",
            "tecnologias": ["ECM", "DMS", "RPA", "BPM", "ORFEO"],
            "areas_funcionales": ["Gestion documental", "Expediente", "Automatizacion"],
            "keywords_obligatorias": ["gestion documental", "expediente", "documental"],
            "keywords_opcionales": ["firma electronica", "PQRS", "workflow", "automatizacion"],
        },
    }

    for svc in servicios:
        perfil = defaults.get(svc.categoria or "", None)
        if not perfil:
            continue
        if not svc.fabricante:
            svc.fabricante = perfil["fabricante"]
        if not svc.familia:
            svc.familia = perfil["familia"]
        if not svc.tecnologias:
            svc.tecnologias = json.dumps(perfil["tecnologias"], ensure_ascii=False)
        if not svc.areas_funcionales:
            svc.areas_funcionales = json.dumps(perfil["areas_funcionales"], ensure_ascii=False)
        if not svc.keywords_obligatorias:
            svc.keywords_obligatorias = json.dumps(perfil["keywords_obligatorias"], ensure_ascii=False)
        if not svc.keywords_opcionales:
            svc.keywords_opcionales = json.dumps(perfil["keywords_opcionales"], ensure_ascii=False)


def _seed_perfil_comercial(db: Session, empresa: Empresa) -> None:
    data = DEFAULT_PERFIL_COMERCIAL | {"nombre_empresa": empresa.nombre}
    perfil = db.query(PerfilComercialEmpresa).filter_by(empresa_id=empresa.id).first()
    if perfil:
        perfil.aplicar_dict(data)
        return
    db.add(PerfilComercialEmpresa(
        empresa_id=empresa.id,
        nombre_empresa=empresa.nombre,
        lineas_negocio_json=json.dumps(data["lineas_negocio"], ensure_ascii=False),
        tipos_contrato_validos_json=json.dumps(data["tipos_contrato_validos"], ensure_ascii=False),
        tipos_excluir_json=json.dumps(data["tipos_excluir"], ensure_ascii=False),
        tipo_proceso_validos_json=json.dumps(data["tipo_proceso_validos"], ensure_ascii=False),
        tipo_proceso_excluir_json=json.dumps(data["tipo_proceso_excluir"], ensure_ascii=False),
        unspsc_validos_json=json.dumps(data["unspsc_validos"], ensure_ascii=False),
        unspsc_excluir_json=json.dumps(data["unspsc_excluir"], ensure_ascii=False),
        valor_minimo_oportunidad=float(data["valor_minimo_oportunidad"]),
    ))


def _seed_empresa(db: Session) -> Empresa:
    empresa = db.query(Empresa).filter_by(nombre=settings.EMPRESA_NOMBRE).first()
    if not empresa:
        empresa = db.query(Empresa).filter_by(nombre="Practicas").first()
        if empresa:
            empresa.nombre = settings.EMPRESA_NOMBRE
    if empresa:
        empresa.logo_url = settings.EMPRESA_LOGO_URL
        empresa.color_primary = settings.EMPRESA_COLOR_PRIMARY
        empresa.color_secondary = settings.EMPRESA_COLOR_SECONDARY
        if not empresa.sectores_secop:
            empresa.sectores_secop = "Tecnologías de la información y telecomunicaciones"
        if settings.CORREO_EMISOR:
            empresa.correo_emisor = settings.CORREO_EMISOR
        if settings.CORREO_CONTRASENA:
            empresa.correo_contrasena = settings.CORREO_CONTRASENA
        if settings.URL_API_WHATSAPP:
            empresa.url_api_whatsapp = settings.URL_API_WHATSAPP
        if settings.TOKEN_WHATSAPP:
            empresa.token_whatsapp = settings.TOKEN_WHATSAPP
        return empresa
    empresa = Empresa(
        nombre=settings.EMPRESA_NOMBRE,
        logo_url=settings.EMPRESA_LOGO_URL,
        color_primary=settings.EMPRESA_COLOR_PRIMARY,
        color_secondary=settings.EMPRESA_COLOR_SECONDARY,
        sectores_secop="Tecnologías de la información y telecomunicaciones",
        correo_emisor=settings.CORREO_EMISOR or None,
        correo_contrasena=settings.CORREO_CONTRASENA or None,
        url_api_whatsapp=settings.URL_API_WHATSAPP or None,
        token_whatsapp=settings.TOKEN_WHATSAPP or None,
    )
    db.add(empresa)
    db.flush()
    print(f"[DB] Empresa base creada: {empresa.nombre}")
    return empresa


def _seed_admin(db: Session, empresa: Empresa) -> None:
    from passlib.context import CryptContext
    pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
    if not db.query(Usuario).filter_by(email=settings.ADMIN_EMAIL).first():
        db.add(Usuario(
            empresa_id=empresa.id,
            email=settings.ADMIN_EMAIL,
            nombre="Administrador",
            hashed_password=pwd.hash(settings.ADMIN_PASSWORD),
            rol=RolUsuario.SUPERADMIN,
        ))
        print(f"[DB] SuperAdmin creado: {settings.ADMIN_EMAIL}")


def _seed_catalogo(db: Session, empresa: Empresa) -> None:
    if db.query(ServicioCatalogo).filter_by(empresa_id=empresa.id).count() > 0:
        total = db.query(ServicioCatalogo).filter_by(empresa_id=empresa.id).count()
        print(f"[DB] Catálogo existente para {empresa.nombre}: {total} servicios")
        return

    servicios = [
        {
            "nombre_servicio": "Implementacion SAP S/4HANA finanzas presupuesto compras",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "SAP",
            "fabricante": "SAP",
            "descripcion": "Implementación y consultoría de ERP SAP S/4HANA para procesos financieros y presupuestales.",
            "tecnologias": ["SAP", "S/4HANA", "ERP", "FI", "CO", "MM"],
            "areas_funcionales": ["Finanzas", "Presupuesto", "Compras"],
            "keywords_obligatorias": ["SAP", "S/4HANA", "ERP"],
            "keywords_opcionales": ["FI", "CO", "MM", "parametrizacion", "integracion", "migracion"],
        },
        {
            "nombre_servicio": "SAP Business One para pymes",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "SAP",
            "fabricante": "SAP",
            "descripcion": "Implementación de SAP Business One para pequeñas y medianas empresas.",
            "tecnologias": ["SAP Business One", "ERP", "contabilidad", "inventario"],
            "areas_funcionales": ["Finanzas", "Inventario", "Facturación"],
            "keywords_obligatorias": ["SAP Business One", "SAP", "ERP"],
            "keywords_opcionales": ["contabilidad", "inventario", "facturacion", "pymes"],
        },
        {
            "nombre_servicio": "Oracle ERP Cloud",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "ORACLE",
            "fabricante": "Oracle",
            "descripcion": "Implementación y soporte de Oracle ERP Cloud para finanzas y compras.",
            "tecnologias": ["Oracle", "Oracle ERP Cloud", "ERP", "EBS"],
            "areas_funcionales": ["Finanzas", "Compras", "Presupuesto"],
            "keywords_obligatorias": ["oracle", "erp"],
            "keywords_opcionales": ["oracle cloud", "peoplesoft", "e business suite", "finanzas"],
        },
        {
            "nombre_servicio": "Salesforce CRM y automatizacion comercial",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "SALESFORCE",
            "fabricante": "Salesforce",
            "descripcion": "Implementación de Salesforce CRM, automatización comercial y servicio al cliente.",
            "tecnologias": ["Salesforce", "CRM", "Sales Cloud", "Service Cloud"],
            "areas_funcionales": ["Comercial", "Clientes", "Atención"],
            "keywords_obligatorias": ["salesforce", "crm"],
            "keywords_opcionales": ["sales cloud", "service cloud", "automatizacion", "ventas"],
        },
        {
            "nombre_servicio": "Microsoft Dynamics 365 ERP",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "DYNAMICS",
            "fabricante": "Microsoft",
            "descripcion": "Implementación de Dynamics 365 para operaciones financieras y comerciales.",
            "tecnologias": ["Dynamics 365", "D365", "ERP", "Navision"],
            "areas_funcionales": ["Finanzas", "Operaciones", "Ventas"],
            "keywords_obligatorias": ["dynamics 365", "erp"],
            "keywords_opcionales": ["d365", "navision", "business central", "microsoft"],
        },
        {
            "nombre_servicio": "Soporte y AMS SAP",
            "categoria": "Servicios administrativos y de apoyo",
            "familia": "SAP",
            "fabricante": "SAP",
            "descripcion": "Soporte AMS, mantenimiento correctivo y evolutivo para aplicaciones SAP.",
            "tecnologias": ["SAP", "AMS", "FI", "CO", "MM", "SD"],
            "areas_funcionales": ["Soporte", "Operación", "Evolutivo"],
            "keywords_obligatorias": ["SAP", "AMS"],
            "keywords_opcionales": ["mantenimiento", "correctivo", "evolutivo", "parametrizacion", "incidentes"],
        },
        {
            "nombre_servicio": "Migracion SAP ECC a S/4HANA",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "SAP",
            "fabricante": "SAP",
            "descripcion": "Migración y actualización técnica de SAP ECC hacia S/4HANA en nube o infraestructura propia.",
            "tecnologias": ["SAP", "ECC", "S/4HANA", "HANA", "ERP"],
            "areas_funcionales": ["Migración", "Tecnología", "Infraestructura"],
            "keywords_obligatorias": ["SAP", "ECC", "S/4HANA"],
            "keywords_opcionales": ["migracion", "upgrade", "cloud", "hana", "actualizacion"],
        },
        {
            "nombre_servicio": "Consultoria ciberseguridad y cumplimiento",
            "categoria": "Defensa, seguridad y vigilancia",
            "familia": "Cyber",
            "fabricante": "N/A",
            "descripcion": "Diagnóstico de madurez, auditoría y cumplimiento normativo de seguridad de la información.",
            "tecnologias": ["NIST", "ISO 27001", "PCI-DSS", "Ley 1581"],
            "areas_funcionales": ["Seguridad", "Riesgos", "Cumplimiento"],
            "keywords_obligatorias": ["ciberseguridad", "seguridad", "ISO 27001"],
            "keywords_opcionales": ["NIST", "auditoria", "madurez", "riesgos", "cumplimiento"],
        },
        {
            "nombre_servicio": "Pentesting y vulnerabilidades",
            "categoria": "Defensa, seguridad y vigilancia",
            "familia": "Cyber",
            "fabricante": "N/A",
            "descripcion": "Pruebas de penetración, análisis de vulnerabilidades y remediación de hallazgos.",
            "tecnologias": ["pentesting", "vulnerabilidades", "OWASP", "SIEM"],
            "areas_funcionales": ["Seguridad", "Aplicaciones", "Infraestructura"],
            "keywords_obligatorias": ["pentesting", "vulnerabilidades"],
            "keywords_opcionales": ["owasp", "analisis", "remediacion", "hardening"],
        },
        {
            "nombre_servicio": "SOC SIEM EDR Zero Trust",
            "categoria": "Defensa, seguridad y vigilancia",
            "familia": "Cyber",
            "fabricante": "N/A",
            "descripcion": "Implementación de SOC, SIEM, EDR y arquitectura Zero Trust para protección continua.",
            "tecnologias": ["SOC", "SIEM", "EDR", "Zero Trust"],
            "areas_funcionales": ["Monitoreo", "Respuesta a incidentes", "Seguridad"],
            "keywords_obligatorias": ["SOC", "SIEM", "EDR"],
            "keywords_opcionales": ["ransomware", "zero trust", "incidentes", "deteccion"],
        },
        {
            "nombre_servicio": "Cloud AWS Azure Google",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "Cloud",
            "fabricante": "AWS/Azure/Google",
            "descripcion": "Migración y operación de infraestructura tecnológica en la nube.",
            "tecnologias": ["AWS", "Azure", "Google Cloud", "Kubernetes", "Docker"],
            "areas_funcionales": ["Infraestructura", "DevOps", "Continuidad"],
            "keywords_obligatorias": ["cloud", "AWS", "Azure"],
            "keywords_opcionales": ["migracion", "virtualizacion", "alta disponibilidad", "disaster recovery"],
        },
        {
            "nombre_servicio": "Kubernetes Docker DevSecOps",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "Cloud",
            "fabricante": "N/A",
            "descripcion": "Arquitectura de contenedores, pipelines CI/CD y automatización DevSecOps.",
            "tecnologias": ["Kubernetes", "Docker", "CI/CD", "DevSecOps"],
            "areas_funcionales": ["Infraestructura", "Despliegue", "Automatización"],
            "keywords_obligatorias": ["kubernetes", "docker"],
            "keywords_opcionales": ["pipelines", "ci cd", "devsecops", "contenedores"],
        },
        {
            "nombre_servicio": "Desarrollo software web y movil",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "Dev",
            "fabricante": "N/A",
            "descripcion": "Desarrollo de aplicaciones web y móviles a medida.",
            "tecnologias": ["React", "Angular", "Flutter", "Web", "Mobile"],
            "areas_funcionales": ["Desarrollo", "Portales", "Canales digitales"],
            "keywords_obligatorias": ["software", "desarrollo", "aplicaciones"],
            "keywords_opcionales": ["web", "movil", "react", "angular", "flutter"],
        },
        {
            "nombre_servicio": "APIs microservicios arquitectura hexagonal",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "Dev",
            "fabricante": "N/A",
            "descripcion": "Diseño e implementación de APIs REST/GraphQL y microservicios.",
            "tecnologias": ["REST", "GraphQL", "Microservicios", "Hexagonal"],
            "areas_funcionales": ["Integración", "Backend", "Arquitectura"],
            "keywords_obligatorias": ["apis", "microservicios"],
            "keywords_opcionales": ["rest", "graphql", "arquitectura hexagonal", "integracion"],
        },
        {
            "nombre_servicio": "ERP ciudadano gobierno digital",
            "categoria": "Consultoría, gestión y servicios profesionales",
            "familia": "Dev",
            "fabricante": "N/A",
            "descripcion": "Plataforma a medida para portales ciudadanos y gobierno digital.",
            "tecnologias": ["Portales", "ERP", "Integración"],
            "areas_funcionales": ["Sector público", "Atención ciudadana", "Trámites"],
            "keywords_obligatorias": ["gobierno digital", "portales ciudadanos"],
            "keywords_opcionales": ["erp", "tramites", "integracion", "e-government"],
        },
        {
            "nombre_servicio": "Business Intelligence Power BI",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "BI",
            "fabricante": "Microsoft",
            "descripcion": "Plataformas de análisis, tableros ejecutivos y visualización de datos.",
            "tecnologias": ["Power BI", "Tableau", "Qlik", "Dashboards"],
            "areas_funcionales": ["Analítica", "Reportes", "Indicadores"],
            "keywords_obligatorias": ["power bi", "bi", "dashboard"],
            "keywords_opcionales": ["tableau", "qlik", "analitica", "reportes"],
        },
        {
            "nombre_servicio": "Ingenieria de datos ETL y data warehouse",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "BI",
            "fabricante": "Microsoft",
            "descripcion": "Arquitectura de datos, ETL, Data Warehouse y Data Lake.",
            "tecnologias": ["ETL", "Data Warehouse", "Data Lake", "Synapse", "Databricks"],
            "areas_funcionales": ["Datos", "Integración", "Analítica"],
            "keywords_obligatorias": ["etl", "data warehouse"],
            "keywords_opcionales": ["data lake", "synapse", "databricks", "ingenieria de datos"],
        },
        {
            "nombre_servicio": "Machine Learning y analitica avanzada",
            "categoria": "Tecnologías de la información y telecomunicaciones",
            "familia": "BI",
            "fabricante": "N/A",
            "descripcion": "Modelos de predicción, analítica avanzada y detección de fraude.",
            "tecnologias": ["Machine Learning", "Predicción", "Analítica avanzada"],
            "areas_funcionales": ["Datos", "Ciencia de datos", "Decisión"],
            "keywords_obligatorias": ["machine learning", "analitica"],
            "keywords_opcionales": ["prediccion", "fraude", "modelos", "avanzada"],
        },
        {
            "nombre_servicio": "Gestion documental expediente digital",
            "categoria": "Servicios administrativos y de apoyo",
            "familia": "Doc",
            "fabricante": "N/A",
            "descripcion": "Gestión documental electrónica, expediente digital y ECM/DMS.",
            "tecnologias": ["ECM", "DMS", "Expediente digital", "ORFEO"],
            "areas_funcionales": ["Documental", "Archivo", "Automatización"],
            "keywords_obligatorias": ["gestion documental", "expediente"],
            "keywords_opcionales": ["ecm", "dms", "orfeo", "documental"],
        },
        {
            "nombre_servicio": "RPA BPM workflows",
            "categoria": "Servicios administrativos y de apoyo",
            "familia": "Doc",
            "fabricante": "UiPath/Automation Anywhere",
            "descripcion": "Automatización de procesos con RPA, BPM y workflows.",
            "tecnologias": ["RPA", "BPM", "UiPath", "Automation Anywhere"],
            "areas_funcionales": ["Procesos", "Automatización", "Operación"],
            "keywords_obligatorias": ["rpa", "bpm"],
            "keywords_opcionales": ["workflows", "automatizacion", "uipath", "automation anywhere"],
        },
        {
            "nombre_servicio": "ORFEO firma electronica pqrs",
            "categoria": "Servicios administrativos y de apoyo",
            "familia": "Doc",
            "fabricante": "N/A",
            "descripcion": "Integración de ORFEO, firma electrónica y flujos de trabajo digitales.",
            "tecnologias": ["ORFEO", "Firma electrónica", "PQRS"],
            "areas_funcionales": ["Gestión documental", "Trámites", "Atención"],
            "keywords_obligatorias": ["orfeo", "firma electronica"],
            "keywords_opcionales": ["pqrs", "flujos", "trabajo", "digitales"],
        },
    ]

    for servicio in servicios:
        db.add(ServicioCatalogo(
            empresa_id=empresa.id,
            nombre_servicio=servicio["nombre_servicio"],
            descripcion=servicio.get("descripcion"),
            categoria=servicio.get("categoria"),
            familia=servicio.get("familia"),
            fabricante=servicio.get("fabricante"),
            tecnologias=json.dumps(servicio.get("tecnologias", []), ensure_ascii=False),
            areas_funcionales=json.dumps(servicio.get("areas_funcionales", []), ensure_ascii=False),
            keywords_obligatorias=json.dumps(servicio.get("keywords_obligatorias", []), ensure_ascii=False),
            keywords_opcionales=json.dumps(servicio.get("keywords_opcionales", []), ensure_ascii=False),
        ))
    print(f"[DB] {len(servicios)} servicios cargados para {empresa.nombre}")


def _seed_scheduler(db: Session, empresa: Empresa) -> None:
    if db.query(ConfigScheduler).filter_by(empresa_id=empresa.id).count() == 0:
        db.add(ConfigScheduler(empresa_id=empresa.id))


def _seed_destinatarios(db: Session, empresa: Empresa) -> None:
    if not settings.CORREO_RECEPTOR:
        return

    principal = (
        db.query(DestinatarioNotificacion)
        .filter(DestinatarioNotificacion.empresa_id == empresa.id)
        .filter(
            (DestinatarioNotificacion.nombre == "Destinatario principal")
            | (DestinatarioNotificacion.email == settings.CORREO_RECEPTOR)
        )
        .first()
    )

    if principal:
        principal.nombre = "Destinatario principal"
        principal.email = settings.CORREO_RECEPTOR
        principal.telefono_whatsapp = settings.TELEFONO_DESTINO_WA or principal.telefono_whatsapp
        principal.recibe_email = True
        principal.recibe_whatsapp = bool(settings.TELEFONO_DESTINO_WA or principal.telefono_whatsapp)
        principal.activo = True
        return

    db.add(DestinatarioNotificacion(
        empresa_id=empresa.id,
        nombre="Destinatario principal",
        email=settings.CORREO_RECEPTOR,
        telefono_whatsapp=settings.TELEFONO_DESTINO_WA or None,
        recibe_email=True,
        recibe_whatsapp=bool(settings.TELEFONO_DESTINO_WA),
        creado_por=settings.ADMIN_EMAIL,
    ))
