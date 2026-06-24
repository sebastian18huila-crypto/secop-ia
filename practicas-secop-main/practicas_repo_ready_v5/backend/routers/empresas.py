"""routers/empresas.py — Gestión de empresas, branding y credenciales de notificación."""
from datetime import datetime
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from database import ConfigScheduler, Empresa, PerfilComercialEmpresa, RolUsuario, Usuario, get_db
from routers.auth import get_usuario_actual
from utils.audit import log_action
from utils.commercial import DEFAULT_PERFIL_COMERCIAL
from utils.security import clean_text, validate_public_http_url, validate_whatsapp_api_url

router = APIRouter(prefix="/empresas", tags=["Empresas"])


def _validar_color_hex(valor: Optional[str]) -> Optional[str]:
    if valor is None:
        return valor
    valor = valor.strip()
    if not valor.startswith("#") or len(valor) not in (4, 7):
        raise ValueError("El color debe estar en formato hexadecimal, ejemplo: #1a56db")
    permitidos = "0123456789abcdefABCDEF"
    if any(c not in permitidos for c in valor[1:]):
        raise ValueError("El color debe estar en formato hexadecimal, ejemplo: #1a56db")
    return valor


class EmpresaIn(BaseModel):
    nombre:             str = Field(min_length=2, max_length=255)
    nit:                Optional[str] = Field(default=None, max_length=50)
    dominio:            Optional[str] = Field(default=None, max_length=255)
    sectores_secop:     Optional[str] = Field(default=None, max_length=1000)
    logo_url:           Optional[str] = Field(default=None, max_length=500)
    color_primary:      str = Field(default="#1a56db", max_length=7)
    color_secondary:    str = Field(default="#0e3a8c", max_length=7)
    correo_emisor:      Optional[EmailStr] = None
    correo_contrasena:  Optional[str] = Field(default=None, max_length=500)
    url_api_whatsapp:   Optional[str] = Field(default=None, max_length=500)
    token_whatsapp:     Optional[str] = Field(default=None, max_length=500)
    activo:             bool = True

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, v: str) -> str:
        return clean_text(v, max_length=255, field="nombre", required=True)

    @field_validator("nit", "dominio", "sectores_secop", "correo_contrasena", "token_whatsapp")
    @classmethod
    def limpiar_opcional(cls, v: Optional[str], info) -> Optional[str]:
        limite = 1000 if info.field_name == "sectores_secop" else 500
        return clean_text(v, max_length=limite, field=info.field_name)

    @field_validator("logo_url")
    @classmethod
    def validar_logo(cls, v: Optional[str]) -> Optional[str]:
        return validate_public_http_url(v, field="logo_url")

    @field_validator("url_api_whatsapp")
    @classmethod
    def validar_url_whatsapp(cls, v: Optional[str]) -> Optional[str]:
        return validate_whatsapp_api_url(v)

    @field_validator("color_primary", "color_secondary")
    @classmethod
    def validar_color(cls, v: str) -> str:
        return _validar_color_hex(v)


class EmpresaOut(BaseModel):
    id:                 int
    nombre:             str
    nit:                Optional[str]
    dominio:            Optional[str]
    sectores_secop:     Optional[str]
    logo_url:           Optional[str]
    color_primary:      str
    color_secondary:    str
    correo_emisor:      Optional[str]
    url_api_whatsapp:   Optional[str]
    activo:             bool
    creado_en:          datetime

    class Config:
        from_attributes = True


class BrandingUpdateIn(BaseModel):
    nombre:          Optional[str] = Field(default=None, max_length=255)
    logo_url:        Optional[str] = Field(default=None, max_length=500)
    color_primary:   Optional[str] = Field(default=None, max_length=7)
    color_secondary: Optional[str] = Field(default=None, max_length=7)

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, v: Optional[str]) -> Optional[str]:
        return clean_text(v, max_length=255, field="nombre")

    @field_validator("logo_url")
    @classmethod
    def validar_logo(cls, v: Optional[str]) -> Optional[str]:
        return validate_public_http_url(v, field="logo_url")

    @field_validator("color_primary", "color_secondary")
    @classmethod
    def validar_color(cls, v: Optional[str]) -> Optional[str]:
        return _validar_color_hex(v)


class LineaNegocioIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    familia: Optional[str] = Field(default=None, max_length=80)
    palabras_fuertes: list[str] = Field(default_factory=list)
    palabras_debiles: list[str] = Field(default_factory=list)


class PerfilComercialIn(BaseModel):
    nombre_empresa: Optional[str] = Field(default=None, max_length=255)
    lineas_negocio: list[LineaNegocioIn] = Field(default_factory=list)
    tipos_contrato_validos: list[str] = Field(default_factory=list)
    tipos_excluir: list[str] = Field(default_factory=list)
    tipo_proceso_validos: list[str] = Field(default_factory=list)
    tipo_proceso_excluir: list[str] = Field(default_factory=list)
    unspsc_validos: list[str] = Field(default_factory=list)
    unspsc_excluir: list[str] = Field(default_factory=list)
    valor_minimo_oportunidad: Optional[float] = None


class PerfilComercialOut(BaseModel):
    empresa_id: int
    nombre_empresa: str
    lineas_negocio: list[dict]
    tipos_contrato_validos: list[str]
    tipos_excluir: list[str]
    tipo_proceso_validos: list[str]
    tipo_proceso_excluir: list[str]
    unspsc_validos: list[str]
    unspsc_excluir: list[str]
    valor_minimo_oportunidad: Optional[float]

    class Config:
        from_attributes = True


def _validar_superadmin(usuario: Usuario) -> None:
    if usuario.rol != RolUsuario.SUPERADMIN:
        raise HTTPException(403, "Solo SUPERADMIN puede administrar empresas")


def _validar_acceso_empresa(usuario: Usuario, empresa_id: int) -> None:
    if usuario.rol == RolUsuario.SUPERADMIN:
        return
    if usuario.rol == RolUsuario.ADMIN and usuario.empresa_id == empresa_id:
        return
    raise HTTPException(403, "No tienes permiso para gestionar esta empresa")


@router.get("/", response_model=List[EmpresaOut], summary="Listar empresas [SUPERADMIN]")
def listar(
    incluir_inactivas: bool = True,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    _validar_superadmin(actual)
    q = db.query(Empresa)
    if not incluir_inactivas:
        q = q.filter_by(activo=True)
    return q.order_by(Empresa.nombre.asc()).all()


@router.post("/", response_model=EmpresaOut, status_code=201, summary="Crear empresa [SUPERADMIN]")
def crear(
    data: EmpresaIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    _validar_superadmin(actual)
    if db.query(Empresa).filter_by(nombre=data.nombre).first():
        raise HTTPException(400, "Ya existe una empresa con ese nombre")
    empresa = Empresa(**data.model_dump())
    db.add(empresa)
    db.flush()
    db.add(ConfigScheduler(empresa_id=empresa.id))
    log_action(db, "CREATE_COMPANY", email=actual.email, usuario_id=actual.id, empresa_id=empresa.id, detalle=empresa.nombre)
    db.commit()
    db.refresh(empresa)
    return empresa


@router.put("/{empresa_id}", response_model=EmpresaOut, summary="Actualizar empresa [SUPERADMIN]")
def actualizar(
    empresa_id: int,
    data: EmpresaIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    _validar_superadmin(actual)
    empresa = db.query(Empresa).filter_by(id=empresa_id).first()
    if not empresa:
        raise HTTPException(404, "Empresa no encontrada")
    repetida = db.query(Empresa).filter(Empresa.nombre == data.nombre, Empresa.id != empresa_id).first()
    if repetida:
        raise HTTPException(400, "Ya existe otra empresa con ese nombre")

    for key, value in data.model_dump().items():
        if key in ("correo_contrasena", "token_whatsapp") and value in (None, ""):
            continue
        setattr(empresa, key, value)

    if not db.query(ConfigScheduler).filter_by(empresa_id=empresa.id).first():
        db.add(ConfigScheduler(empresa_id=empresa.id))

    log_action(db, "UPDATE_COMPANY", email=actual.email, usuario_id=actual.id, empresa_id=empresa.id, detalle=empresa.nombre)
    db.commit()
    db.refresh(empresa)
    return empresa


@router.put("/{empresa_id}/branding", response_model=EmpresaOut, summary="Actualizar branding de empresa [ADMIN]")
def actualizar_branding(
    empresa_id: int,
    data: BrandingUpdateIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    if actual.rol not in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN):
        raise HTTPException(403, "Se requiere rol ADMIN o superior")
    if actual.rol == RolUsuario.ADMIN and actual.empresa_id != empresa_id:
        raise HTTPException(403, "No puedes modificar la marca de otra empresa")

    empresa = db.query(Empresa).filter_by(id=empresa_id).first()
    if not empresa:
        raise HTTPException(404, "Empresa no encontrada")

    valores = data.model_dump(exclude_unset=True)
    for key, value in valores.items():
        if value is not None:
            setattr(empresa, key, value)

    log_action(db, "UPDATE_BRANDING", email=actual.email, usuario_id=actual.id, empresa_id=empresa.id, detalle=empresa.nombre)
    db.commit()
    db.refresh(empresa)
    return empresa


@router.delete("/{empresa_id}", summary="Desactivar empresa [SUPERADMIN]")
def desactivar(
    empresa_id: int,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    _validar_superadmin(actual)
    empresa = db.query(Empresa).filter_by(id=empresa_id).first()
    if not empresa:
        raise HTTPException(404, "Empresa no encontrada")
    empresa.activo = False
    log_action(db, "DEACTIVATE_COMPANY", email=actual.email, usuario_id=actual.id, empresa_id=empresa.id, detalle=empresa.nombre)
    db.commit()
    return {"mensaje": f"Empresa {empresa.nombre} desactivada"}


@router.get("/{empresa_id}/perfil-comercial", response_model=PerfilComercialOut, summary="Obtener perfil comercial [ADMIN]")
def obtener_perfil_comercial(
    empresa_id: int,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    _validar_acceso_empresa(actual, empresa_id)
    empresa = db.query(Empresa).filter_by(id=empresa_id).first()
    if not empresa:
        raise HTTPException(404, "Empresa no encontrada")
    perfil = db.query(PerfilComercialEmpresa).filter_by(empresa_id=empresa_id).first()
    if not perfil:
        perfil = PerfilComercialEmpresa(
            empresa_id=empresa.id,
            nombre_empresa=empresa.nombre,
            lineas_negocio_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["lineas_negocio"], ensure_ascii=False),
            tipos_contrato_validos_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["tipos_contrato_validos"], ensure_ascii=False),
            tipos_excluir_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["tipos_excluir"], ensure_ascii=False),
            tipo_proceso_validos_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["tipo_proceso_validos"], ensure_ascii=False),
            tipo_proceso_excluir_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["tipo_proceso_excluir"], ensure_ascii=False),
            unspsc_validos_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["unspsc_validos"], ensure_ascii=False),
            unspsc_excluir_json=json.dumps(DEFAULT_PERFIL_COMERCIAL["unspsc_excluir"], ensure_ascii=False),
            valor_minimo_oportunidad=DEFAULT_PERFIL_COMERCIAL["valor_minimo_oportunidad"],
        )
    return PerfilComercialOut(
        empresa_id=perfil.empresa_id,
        nombre_empresa=perfil.nombre_empresa,
        lineas_negocio=perfil.lineas_negocio,
        tipos_contrato_validos=perfil.tipos_contrato_validos,
        tipos_excluir=perfil.tipos_excluir,
        tipo_proceso_validos=perfil.tipo_proceso_validos,
        tipo_proceso_excluir=perfil.tipo_proceso_excluir,
        unspsc_validos=perfil.unspsc_validos,
        unspsc_excluir=perfil.unspsc_excluir,
        valor_minimo_oportunidad=perfil.valor_minimo_oportunidad,
    )


@router.put("/{empresa_id}/perfil-comercial", response_model=PerfilComercialOut, summary="Actualizar perfil comercial [ADMIN]")
def actualizar_perfil_comercial(
    empresa_id: int,
    data: PerfilComercialIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    _validar_acceso_empresa(actual, empresa_id)
    empresa = db.query(Empresa).filter_by(id=empresa_id).first()
    if not empresa:
        raise HTTPException(404, "Empresa no encontrada")

    perfil = db.query(PerfilComercialEmpresa).filter_by(empresa_id=empresa_id).first()
    if not perfil:
        perfil = PerfilComercialEmpresa(
            empresa_id=empresa.id,
            nombre_empresa=empresa.nombre,
        )
        db.add(perfil)

    payload = data.model_dump(exclude_unset=True)
    base = {
        "nombre_empresa": perfil.nombre_empresa if perfil else empresa.nombre,
        "lineas_negocio": perfil.lineas_negocio if perfil else DEFAULT_PERFIL_COMERCIAL["lineas_negocio"],
        "tipos_contrato_validos": perfil.tipos_contrato_validos if perfil else DEFAULT_PERFIL_COMERCIAL["tipos_contrato_validos"],
        "tipos_excluir": perfil.tipos_excluir if perfil else DEFAULT_PERFIL_COMERCIAL["tipos_excluir"],
        "tipo_proceso_validos": perfil.tipo_proceso_validos if perfil else DEFAULT_PERFIL_COMERCIAL["tipo_proceso_validos"],
        "tipo_proceso_excluir": perfil.tipo_proceso_excluir if perfil else DEFAULT_PERFIL_COMERCIAL["tipo_proceso_excluir"],
        "unspsc_validos": perfil.unspsc_validos if perfil else DEFAULT_PERFIL_COMERCIAL["unspsc_validos"],
        "unspsc_excluir": perfil.unspsc_excluir if perfil else DEFAULT_PERFIL_COMERCIAL["unspsc_excluir"],
        "valor_minimo_oportunidad": perfil.valor_minimo_oportunidad if perfil else DEFAULT_PERFIL_COMERCIAL["valor_minimo_oportunidad"],
    }
    base.update(payload)
    perfil.aplicar_dict(base)
    log_action(db, "UPDATE_COMMERCIAL_PROFILE", email=actual.email, usuario_id=actual.id, empresa_id=empresa.id, detalle=empresa.nombre)
    db.commit()
    db.refresh(perfil)
    return PerfilComercialOut(
        empresa_id=perfil.empresa_id,
        nombre_empresa=perfil.nombre_empresa,
        lineas_negocio=perfil.lineas_negocio,
        tipos_contrato_validos=perfil.tipos_contrato_validos,
        tipos_excluir=perfil.tipos_excluir,
        tipo_proceso_validos=perfil.tipo_proceso_validos,
        tipo_proceso_excluir=perfil.tipo_proceso_excluir,
        unspsc_validos=perfil.unspsc_validos,
        unspsc_excluir=perfil.unspsc_excluir,
        valor_minimo_oportunidad=perfil.valor_minimo_oportunidad,
    )
