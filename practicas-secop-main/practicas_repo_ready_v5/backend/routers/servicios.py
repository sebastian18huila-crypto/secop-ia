"""routers/servicios.py — CRUD del catálogo de servicios por empresa [ADMIN+]."""
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from database import Empresa, RolUsuario, ServicioCatalogo, Usuario, get_db
from routers.auth import get_usuario_actual
from utils.audit import log_action
from utils.security import clean_text

router = APIRouter(prefix="/servicios", tags=["Catálogo de Servicios"])

CATEGORIAS_SECOP = [
    "Agricultura, pesca, silvicultura y fauna",
    "Alimentos, bebidas y tabaco",
    "Animales vivos y productos animales",
    "Combustibles, lubricantes y anticorrosivos",
    "Componentes y suministros de fabricación",
    "Construcción, obras civiles e infraestructura",
    "Consultoría, gestión y servicios profesionales",
    "Defensa, seguridad y vigilancia",
    "Deportes, recreación y cultura",
    "Educación, formación y capacitación",
    "Equipos, suministros y accesorios de oficina",
    "Equipos y suministros de laboratorio y medición",
    "Equipos y suministros médicos, odontológicos y hospitalarios",
    "Ferretería, herramientas y maquinaria",
    "Gestión ambiental, aseo y saneamiento básico",
    "Impresos, publicaciones y material promocional",
    "Mantenimiento, reparación e instalación",
    "Materiales de construcción y estructuras",
    "Muebles, mobiliario y dotación",
    "Productos químicos y farmacéuticos",
    "Ropa, calzado, elementos de protección y textiles",
    "Salud, servicios sociales y asistenciales",
    "Servicios administrativos y de apoyo",
    "Servicios de alimentación y catering",
    "Servicios de arquitectura, ingeniería e interventoría",
    "Servicios de transporte, logística y almacenamiento",
    "Servicios financieros, seguros y fiduciarios",
    "Servicios públicos y energía",
    "Tecnologías de la información y telecomunicaciones",
    "Vehículos, repuestos y equipos de transporte",
    "Viajes, hotelería y eventos",
]


class ServicioIn(BaseModel):
    empresa_id:       Optional[int] = None
    nombre_servicio:  str = Field(min_length=3, max_length=500)
    descripcion:      Optional[str] = Field(default=None, max_length=2000)
    categoria:        Optional[str] = Field(default=None, max_length=150)
    familia:          Optional[str] = Field(default=None, max_length=50)
    fabricante:       Optional[str] = Field(default=None, max_length=100)
    tecnologias:      list[str] = Field(default_factory=list)
    areas_funcionales:list[str] = Field(default_factory=list)
    keywords_obligatorias: list[str] = Field(default_factory=list)
    keywords_opcionales:   list[str] = Field(default_factory=list)

    @field_validator("nombre_servicio")
    @classmethod
    def validar_nombre(cls, v: str) -> str:
        return clean_text(v, max_length=500, field="nombre_servicio", required=True)

    @field_validator("descripcion")
    @classmethod
    def validar_descripcion(cls, v: Optional[str]) -> Optional[str]:
        return clean_text(v, max_length=2000, field="descripcion")

    @field_validator("categoria")
    @classmethod
    def validar_categoria(cls, v: Optional[str]) -> Optional[str]:
        return clean_text(v, max_length=150, field="categoria")

    @field_validator("familia")
    @classmethod
    def validar_familia(cls, v: Optional[str]) -> Optional[str]:
        return clean_text(v, max_length=50, field="familia")

    @field_validator("fabricante")
    @classmethod
    def validar_fabricante(cls, v: Optional[str]) -> Optional[str]:
        return clean_text(v, max_length=100, field="fabricante")

    @field_validator("tecnologias", "areas_funcionales", "keywords_obligatorias", "keywords_opcionales")
    @classmethod
    def validar_listas(cls, v):
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("Debe enviar una lista")
        salida = []
        for item in v:
            limpio = clean_text(str(item), max_length=120, field="item")
            if limpio and limpio not in salida:
                salida.append(limpio)
        return salida[:20]


class ServicioOut(BaseModel):
    id:              int
    empresa_id:      int
    nombre_servicio: str
    descripcion:     Optional[str]
    categoria:       Optional[str]
    familia:         Optional[str]
    fabricante:      Optional[str]
    tecnologias:     list[str]
    areas_funcionales:list[str]
    keywords_obligatorias:list[str]
    keywords_opcionales:list[str]
    activo:          bool
    creado_por:      Optional[str]

    class Config:
        from_attributes = True

    @field_validator("tecnologias", "areas_funcionales", "keywords_obligatorias", "keywords_opcionales", mode="before")
    @classmethod
    def parse_listas(cls, v):
        return _json_list(v)

    @field_validator("fabricante", mode="before")
    @classmethod
    def parse_fabricante(cls, v):
        return v or None


def _empresa_id_para_consulta(db: Session, actual: Usuario, empresa_id: Optional[int]) -> int:
    if actual.rol == RolUsuario.SUPERADMIN:
        eid = empresa_id or actual.empresa_id
        if not eid:
            raise HTTPException(400, "Debe seleccionar una empresa")
        if not db.query(Empresa).filter_by(id=eid, activo=True).first():
            raise HTTPException(404, "Empresa no encontrada")
        return eid
    if not actual.empresa_id:
        raise HTTPException(400, "El usuario no tiene empresa asociada")
    return actual.empresa_id


def _json_list(valor: Optional[str]) -> list[str]:
    if not valor:
        return []
    try:
        data = json.loads(valor)
        if isinstance(data, list):
            return [str(x) for x in data if str(x).strip()]
    except Exception:
        pass
    return [x.strip() for x in str(valor).split(",") if x.strip()]


def _json_value(valor: Optional[str]) -> Optional[str]:
    if valor is None:
        return None
    valor = str(valor).strip()
    return valor or None


def _set_json_list(valor: list[str]) -> str:
    return json.dumps([v for v in valor if v], ensure_ascii=False)


@router.get("/", response_model=List[ServicioOut], summary="Listar servicios")
def listar(
    solo_activos: bool = True,
    categoria: Optional[str] = None,
    empresa_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    eid = _empresa_id_para_consulta(db, actual, empresa_id)
    q = db.query(ServicioCatalogo).filter_by(empresa_id=eid)
    if solo_activos:
        q = q.filter_by(activo=True)
    if categoria:
        q = q.filter_by(categoria=categoria)
    return q.order_by(ServicioCatalogo.id).all()


@router.get("/categorias-disponibles", summary="Categorías SECOP disponibles")
def categorias_disponibles(
    actual: Usuario = Depends(get_usuario_actual),
):
    return CATEGORIAS_SECOP


@router.get("/categorias", summary="Categorías registradas por empresa")
def categorias(
    empresa_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    eid = _empresa_id_para_consulta(db, actual, empresa_id)
    cats = (
        db.query(ServicioCatalogo.categoria)
        .filter(ServicioCatalogo.empresa_id == eid)
        .filter(ServicioCatalogo.activo == True)
        .filter(ServicioCatalogo.categoria.isnot(None))
        .distinct()
        .all()
    )
    return sorted([c[0] for c in cats if c[0]])


@router.post("/", response_model=ServicioOut, status_code=201, summary="Crear servicio [ADMIN]")
def crear(
    data: ServicioIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    if actual.rol not in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN):
        raise HTTPException(403, "Se requiere rol ADMIN o superior")
    eid = _empresa_id_para_consulta(db, actual, data.empresa_id)
    if db.query(ServicioCatalogo).filter_by(
        empresa_id=eid,
        nombre_servicio=data.nombre_servicio,
        activo=True,
    ).first():
        raise HTTPException(400, "Ya existe un servicio con ese nombre para la empresa")
    nuevo = ServicioCatalogo(
        empresa_id=eid,
        nombre_servicio=data.nombre_servicio,
        descripcion=data.descripcion,
        categoria=data.categoria,
        familia=data.familia,
        fabricante=data.fabricante,
        tecnologias=_set_json_list(data.tecnologias),
        areas_funcionales=_set_json_list(data.areas_funcionales),
        keywords_obligatorias=_set_json_list(data.keywords_obligatorias),
        keywords_opcionales=_set_json_list(data.keywords_opcionales),
        creado_por=actual.email,
    )
    db.add(nuevo)
    log_action(db, "CREATE_SERVICE", email=actual.email, usuario_id=actual.id, empresa_id=eid, detalle=f"Servicio: {data.nombre_servicio}")
    db.commit()
    db.refresh(nuevo)
    return nuevo


@router.put("/{sid}", response_model=ServicioOut, summary="Editar servicio [ADMIN]")
def editar(
    sid: int,
    data: ServicioIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    if actual.rol not in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN):
        raise HTTPException(403, "Se requiere rol ADMIN o superior")
    svc = db.query(ServicioCatalogo).filter_by(id=sid).first()
    if not svc:
        raise HTTPException(404, "Servicio no encontrado")
    eid = _empresa_id_para_consulta(db, actual, data.empresa_id or svc.empresa_id)
    if svc.empresa_id != eid:
        raise HTTPException(403, "No puedes editar servicios de otra empresa")

    svc.nombre_servicio = data.nombre_servicio
    svc.descripcion     = data.descripcion
    svc.categoria       = data.categoria
    svc.familia         = data.familia
    svc.fabricante      = data.fabricante
    svc.tecnologias     = _set_json_list(data.tecnologias)
    svc.areas_funcionales = _set_json_list(data.areas_funcionales)
    svc.keywords_obligatorias = _set_json_list(data.keywords_obligatorias)
    svc.keywords_opcionales   = _set_json_list(data.keywords_opcionales)
    log_action(db, "UPDATE_SERVICE", email=actual.email, usuario_id=actual.id, empresa_id=eid, detalle=f"ID {sid}")
    db.commit()
    db.refresh(svc)
    return svc


@router.delete("/{sid}", summary="Eliminar servicio [ADMIN]")
def eliminar(
    sid: int,
    empresa_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    if actual.rol not in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN):
        raise HTTPException(403, "Se requiere rol ADMIN o superior")
    svc = db.query(ServicioCatalogo).filter_by(id=sid).first()
    if not svc:
        raise HTTPException(404, "Servicio no encontrado")
    eid = _empresa_id_para_consulta(db, actual, empresa_id or svc.empresa_id)
    if svc.empresa_id != eid:
        raise HTTPException(403, "No puedes eliminar servicios de otra empresa")

    svc.activo = False
    log_action(db, "DELETE_SERVICE", email=actual.email, usuario_id=actual.id, empresa_id=eid, detalle=f"Servicio: {svc.nombre_servicio}")
    db.commit()
    return {"mensaje": f"Servicio '{svc.nombre_servicio}' eliminado"}
