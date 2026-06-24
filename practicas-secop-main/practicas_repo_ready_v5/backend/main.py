"""
main.py - Entrada principal de la API.
Incluye: seguridad, CORS, scheduler, cola de jobs y Swagger personalizado.
"""
import os
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from config import settings
from database import ConfigScheduler, Empresa, SessionLocal, inicializar_base_de_datos
from middleware.security import RequestLoggingMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware
from routers import auth, empresas, gobernanza, notificaciones, oportunidades, scheduler, secop_search, servicios
from utils.job_queue import start_job_worker, stop_job_worker

os.environ["HF_TOKEN"] = settings.HF_TOKEN

apscheduler = BackgroundScheduler(timezone="America/Bogota")


def arrancar_jobs() -> None:
    if not settings.ENABLE_SCHEDULER:
        print("[Scheduler] Deshabilitado por configuracion")
        return

    from pipeline import ejecutar_pipeline

    db = SessionLocal()
    configs = (
        db.query(ConfigScheduler, Empresa)
        .join(Empresa, Empresa.id == ConfigScheduler.empresa_id)
        .filter(ConfigScheduler.activo == True, Empresa.activo == True)
        .all()
    )
    db.close()

    for cfg, empresa in configs:
        h_m, min_m = cfg.hora_manana.split(":")
        h_t, min_t = cfg.hora_tarde.split(":")
        apscheduler.add_job(
            ejecutar_pipeline,
            "cron",
            hour=int(h_m),
            minute=int(min_m),
            id=f"scan_manana_empresa_{empresa.id}",
            replace_existing=True,
            kwargs={"empresa_id": empresa.id},
        )
        apscheduler.add_job(
            ejecutar_pipeline,
            "cron",
            hour=int(h_t),
            minute=int(min_t),
            id=f"scan_tarde_empresa_{empresa.id}",
            replace_existing=True,
            kwargs={"empresa_id": empresa.id},
        )
        print(f"[Scheduler] {empresa.nombre}: {cfg.hora_manana} y {cfg.hora_tarde} (Bogota)")


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("\n=======================================================")
    print("  Netthplus - SECOP Intelligence multiempresa")
    print("=======================================================")
    inicializar_base_de_datos()
    if settings.ENABLE_JOB_QUEUE:
        start_job_worker()
    arrancar_jobs()
    if settings.ENABLE_SCHEDULER:
        apscheduler.start()
    print("[App] API lista en http://localhost:8000")
    print("[App] Docs en      http://localhost:8000/docs")
    print(f"[App] Ambiente:    {settings.ENVIRONMENT}\n")
    yield
    if settings.ENABLE_SCHEDULER and apscheduler.running:
        apscheduler.shutdown()
    if settings.ENABLE_JOB_QUEUE:
        stop_job_worker()
    print("[App] Servidor detenido")


app = FastAPI(
    title="Netthplus SECOP Intelligence API",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    description="""
## Deteccion de oportunidades en SECOP II con IA semantica y operacion multiempresa

La aplicacion analiza licitaciones publicadas en SECOP II y las compara semanticamente
contra catalogos de servicios configurados por empresa.

### Funcionalidades principales

- Multiempresa: empresas, usuarios, servicios, branding y oportunidades separados por empresa.
- Matching semantico: comparacion entre servicios y licitaciones con sentence-transformers + FAISS.
- Destinatarios configurables: correo y WhatsApp por empresa.
- Roles: SUPERADMIN / ADMIN / ANALISTA / VIEWER.
- Gobernanza: eliminacion controlada de procesos almacenados para liberar informacion de BD.
- Auditoria: registro de acciones importantes.
""",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(empresas.router)
app.include_router(servicios.router)
app.include_router(oportunidades.router)
app.include_router(scheduler.router)
app.include_router(secop_search.router)
app.include_router(notificaciones.router)
app.include_router(gobernanza.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "name": "Netthplus SECOP Intelligence",
        "version": "3.0.0",
        "status": "ok",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    openapi_schema.setdefault("components", {}).setdefault("securitySchemes", {})
    openapi_schema["components"]["securitySchemes"]["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
    }
    for path in openapi_schema["paths"].values():
        for method in path.values():
            method.setdefault("security", [{"BearerAuth": []}])
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi
