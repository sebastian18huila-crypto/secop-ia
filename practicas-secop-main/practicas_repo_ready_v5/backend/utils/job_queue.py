from __future__ import annotations

import json
import queue
import threading
import traceback
from datetime import datetime
from typing import Optional

from database import EstadoJob, PipelineJob, SessionLocal


_job_queue: queue.Queue[int] = queue.Queue()
_worker_thread: threading.Thread | None = None
_stop_event = threading.Event()


def _job_to_status(job: PipelineJob | None) -> dict:
    if not job:
        return {
            "estado": "IDLE",
            "mensaje": "Sin trabajos en ejecucion.",
            "empresa_id": None,
            "iniciado_en": None,
            "finalizado_en": None,
            "nuevos": 0,
            "nuevos_ids": [],
            "duplicados": 0,
            "duplicados_lote": 0,
            "duplicados_bd": 0,
            "bajo_score": 0,
            "job_id": None,
        }
    payload = job.payload
    resultado = job.resultado
    empresa_id = job.empresa_id
    resumen = resultado.get("empresas", {}).get(str(empresa_id), {}) if resultado else {}
    return {
        "estado": job.estado.value if hasattr(job.estado, "value") else str(job.estado),
        "mensaje": job.error or (
            "Trabajo pendiente" if job.estado == EstadoJob.PENDIENTE else
            "Trabajo en ejecucion" if job.estado == EstadoJob.PROCESANDO else
            "Trabajo finalizado"
        ),
        "empresa_id": empresa_id,
        "iniciado_en": job.iniciado_en.isoformat(timespec="seconds") if job.iniciado_en else None,
        "finalizado_en": job.finalizado_en.isoformat(timespec="seconds") if job.finalizado_en else None,
        "nuevos": int(resumen.get("nuevos", 0) or 0),
        "nuevos_ids": resumen.get("nuevos_ids", []) or [],
        "duplicados": int(resumen.get("duplicados", 0) or 0),
        "duplicados_lote": int(resumen.get("duplicados_lote", 0) or 0),
        "duplicados_bd": int(resumen.get("duplicados_bd", 0) or 0),
        "bajo_score": int(resumen.get("bajo_score", 0) or 0),
        "job_id": job.id,
        "payload": payload,
    }


def get_latest_job(db, empresa_id: Optional[int] = None) -> PipelineJob | None:
    q = db.query(PipelineJob).filter(PipelineJob.tipo == "SCAN")
    if empresa_id:
        q = q.filter(PipelineJob.empresa_id == empresa_id)
    return q.order_by(PipelineJob.id.desc()).first()


def get_current_scan_status(empresa_id: Optional[int] = None) -> dict:
    db = SessionLocal()
    try:
        return _job_to_status(get_latest_job(db, empresa_id))
    finally:
        db.close()


def enqueue_scan_job(
    empresa_id: int,
    usuario_id: Optional[int],
    email: Optional[str],
    request_id: Optional[str],
    fecha_desde: Optional[str],
    fecha_hasta: Optional[str],
    departamento: Optional[str],
) -> dict:
    db = SessionLocal()
    try:
        job = PipelineJob(
            tipo="SCAN",
            empresa_id=empresa_id,
            usuario_id=usuario_id,
            email=email,
            request_id=request_id,
            estado=EstadoJob.PENDIENTE,
            payload_json=json.dumps(
                {
                    "empresa_id": empresa_id,
                    "fecha_desde": fecha_desde,
                    "fecha_hasta": fecha_hasta,
                    "departamento": departamento,
                },
                ensure_ascii=False,
            ),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        _job_queue.put(job.id)
        return _job_to_status(job)
    finally:
        db.close()


def _process_job(job_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.query(PipelineJob).filter_by(id=job_id).first()
        if not job or job.estado != EstadoJob.PENDIENTE:
            return
        job.estado = EstadoJob.PROCESANDO
        job.iniciado_en = datetime.now()
        db.commit()

        payload = job.payload
        from pipeline import ejecutar_pipeline

        resumen = ejecutar_pipeline(
            empresa_id=payload.get("empresa_id"),
            fecha_desde=payload.get("fecha_desde"),
            fecha_hasta=payload.get("fecha_hasta"),
            departamento=payload.get("departamento"),
        )
        job.resultado_json = json.dumps(resumen, ensure_ascii=False, default=str)
        job.estado = EstadoJob.COMPLETADO
        job.finalizado_en = datetime.now()
        job.error = None
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.query(PipelineJob).filter_by(id=job_id).first()
        if job:
            job.estado = EstadoJob.ERROR
            job.error = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
            job.finalizado_en = datetime.now()
            db.commit()
    finally:
        db.close()


def _worker_loop() -> None:
    while not _stop_event.is_set():
        try:
            job_id = _job_queue.get(timeout=1.0)
        except queue.Empty:
            continue
        try:
            _process_job(job_id)
        finally:
            _job_queue.task_done()


def start_job_worker() -> None:
    global _worker_thread
    if _worker_thread and _worker_thread.is_alive():
        return
    _stop_event.clear()
    db = SessionLocal()
    try:
        pendientes = (
            db.query(PipelineJob.id)
            .filter(PipelineJob.tipo == "SCAN", PipelineJob.estado == EstadoJob.PENDIENTE)
            .order_by(PipelineJob.id.asc())
            .all()
        )
        for (job_id,) in pendientes:
            _job_queue.put(job_id)
    finally:
        db.close()
    _worker_thread = threading.Thread(target=_worker_loop, daemon=True, name="pipeline-job-worker")
    _worker_thread.start()


def stop_job_worker() -> None:
    _stop_event.set()
