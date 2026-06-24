"""routers/scheduler.py - Configuracion del scheduler y disparo manual por empresa."""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from database import ConfigScheduler, Empresa, RolUsuario, Usuario, get_db
from routers.auth import get_usuario_actual
from utils.job_queue import enqueue_scan_job, get_current_scan_status
from utils.audit import log_action
from utils.security import clean_text

router = APIRouter(prefix="/scheduler", tags=["Scheduler"])


class SchedulerConfigIn(BaseModel):
    empresa_id: Optional[int] = None
    hora_manana: str = Field(pattern=r"^\d{2}:\d{2}$", max_length=5)
    hora_tarde: str = Field(pattern=r"^\d{2}:\d{2}$", max_length=5)
    activo: bool
    umbral_ia: float = Field(ge=0.0, le=1.0)
    filtro_depto: Optional[str] = Field(default=None, max_length=255)

    @field_validator("hora_manana", "hora_tarde")
    @classmethod
    def validar_hora(cls, v: str) -> str:
        try:
            datetime.strptime(v, "%H:%M")
        except ValueError:
            raise ValueError("La hora debe estar en formato HH:MM valido")
        return v

    @field_validator("filtro_depto")
    @classmethod
    def validar_departamento(cls, v: Optional[str]) -> Optional[str]:
        return clean_text(v, max_length=255, field="filtro_depto")


def _resolver_empresa_id(db: Session, actual: Usuario, empresa_id: Optional[int]) -> int:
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


def _validar_fecha(valor: Optional[str], campo: str) -> Optional[str]:
    if not valor:
        return None
    try:
        datetime.strptime(valor, "%Y-%m-%d")
        return valor
    except ValueError:
        raise HTTPException(400, f"El campo {campo} debe tener formato YYYY-MM-DD")


def _get_or_create_config(db: Session, empresa_id: int) -> ConfigScheduler:
    cfg = db.query(ConfigScheduler).filter_by(empresa_id=empresa_id).first()
    if not cfg:
        cfg = ConfigScheduler(empresa_id=empresa_id)
        db.add(cfg)
        db.flush()
    return cfg


@router.get("/config", summary="Obtener configuracion del scheduler")
def get_config(
    empresa_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    eid = _resolver_empresa_id(db, actual, empresa_id)
    cfg = _get_or_create_config(db, eid)
    db.commit()
    return {
        "empresa_id": cfg.empresa_id,
        "hora_manana": cfg.hora_manana,
        "hora_tarde": cfg.hora_tarde,
        "activo": cfg.activo,
        "umbral_ia": cfg.umbral_ia,
        "filtro_depto": cfg.filtro_depto,
    }


@router.put("/config", summary="Actualizar configuracion [ADMIN]")
def update_config(
    data: SchedulerConfigIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    if actual.rol not in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN):
        raise HTTPException(403, "Se requiere rol ADMIN o superior")
    eid = _resolver_empresa_id(db, actual, data.empresa_id)
    cfg = _get_or_create_config(db, eid)
    cfg.hora_manana = data.hora_manana
    cfg.hora_tarde = data.hora_tarde
    cfg.activo = data.activo
    cfg.umbral_ia = data.umbral_ia
    cfg.filtro_depto = data.filtro_depto
    log_action(db, "UPDATE_SCHEDULER", email=actual.email, usuario_id=actual.id, empresa_id=eid, detalle=f"umbral={data.umbral_ia}, activo={data.activo}")
    db.commit()
    return {"mensaje": "Configuracion guardada correctamente"}


@router.post("/ejecutar-ahora", summary="Ejecutar scan manual [ANALISTA+]")
def ejecutar_ahora(
    request: Request,
    empresa_id: Optional[int] = Query(None),
    fecha_desde: Optional[str] = Query(None),
    fecha_hasta: Optional[str] = Query(None),
    departamento: Optional[str] = Query(None, max_length=255),
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    if actual.rol not in (RolUsuario.SUPERADMIN, RolUsuario.ADMIN, RolUsuario.ANALISTA):
        raise HTTPException(403, "Se requiere rol ANALISTA o superior")
    eid = _resolver_empresa_id(db, actual, empresa_id)
    fd = _validar_fecha(fecha_desde, "fecha_desde")
    fh = _validar_fecha(fecha_hasta, "fecha_hasta")
    if fd and fh and fd > fh:
        raise HTTPException(400, "La fecha desde no puede ser mayor a la fecha hasta")
    departamento_limpio = clean_text(departamento, max_length=255, field="departamento")
    job = enqueue_scan_job(
        empresa_id=eid,
        usuario_id=actual.id,
        email=actual.email,
        request_id=getattr(request.state, "request_id", None),
        fecha_desde=fd,
        fecha_hasta=fh,
        departamento=departamento_limpio,
    )
    log_action(
        db,
        "MANUAL_SCAN",
        email=actual.email,
        usuario_id=actual.id,
        empresa_id=eid,
        detalle=f"fecha_desde={fd or ''}, fecha_hasta={fh or ''}, departamento={departamento_limpio or ''}",
    )
    db.commit()
    return {
        "mensaje": "Escaneo encolado para la empresa seleccionada.",
        "estado": job["estado"],
        "empresa_id": eid,
        "job_id": job["job_id"],
    }


@router.get("/estado", summary="Estado del ultimo scan manual")
def estado_scan(
    empresa_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    actual: Usuario = Depends(get_usuario_actual),
):
    eid = _resolver_empresa_id(db, actual, empresa_id)
    status = get_current_scan_status(eid)
    status["empresa_id"] = eid
    return status
