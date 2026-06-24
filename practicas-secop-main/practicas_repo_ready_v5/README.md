# Netthplus - SECOP Intelligence

Aplicacion multiempresa para buscar, clasificar y gestionar oportunidades de SECOP II con backend FastAPI, frontend React/Vite y PostgreSQL.

## Estado funcional

- Matching IA y scoring comercial: ya ajustados y no se modifican en esta revision.
- Perfil comercial por empresa: disponible en backend y expuesto en frontend.
- Notificaciones: soportan multiples destinatarios por empresa.
- Gobernanza: conserva filtros y confirmacion antes de eliminar oportunidades.

## Arquitectura

- Backend: FastAPI + SQLAlchemy.
- Base de datos: PostgreSQL.
- Frontend: React + Vite + TypeScript.
- Jobs: cola interna de procesamiento para escaneos y notificaciones.
- Observabilidad: audit log y request log por peticion.

## Configuracion empresarial

### Perfil comercial

En `Configuracion` el SUPERADMIN o ADMIN pueden editar:

- lineas de negocio
- servicios ofrecidos
- categorias comerciales
- palabras clave fuertes y debiles
- tecnologias
- familias
- criterios de exclusion
- UNSPSC validos y excluidos
- valor minimo de oportunidad

### Notificaciones

Los receptores se manejan como registros independientes por empresa. Cada fila de la pantalla de notificaciones crea un receptor nuevo, por lo que puedes registrar:

- varios correos receptores
- varios numeros de WhatsApp
- uno o ambos canales por receptor

Esto no altera el envio actual: el backend toma todos los destinatarios activos de la empresa.

## Requisitos

- Python 3.11
- Node.js 20 o superior
- Docker y Docker Compose

## Variables de entorno

Usa los ejemplos incluidos:

- [.env.example](.env.example)
- [backend/.env.example](backend/.env.example)
- [backend/.env.railway.example](backend/.env.railway.example)
- [frontend/.env.example](frontend/.env.example)

No versionar secretos reales.

## Ejecucion local

### Con Docker

```powershell
docker compose up --build
```

Servicios:

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- Health: http://localhost:8000/health

### Sin Docker

Backend:

```powershell
cd backend
py -3.11 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install --prefer-binary -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

## Produccion en VPS HostGator

### 1. Clonar repositorio

```powershell
git clone <URL_DEL_REPOSITORIO>
cd practicas-secop-main
```

### 2. Configurar variables

1. Copia `.env.example` a `.env`.
2. Completa credenciales de base de datos, JWT, SMTP y WhatsApp.
3. Ajusta:
   - `ENVIRONMENT=production`
   - `ALLOWED_ORIGINS`
   - `FRONTEND_URL`
   - `DATABASE_URL`
   - `SECRET_KEY`

### 3. Levantar Docker

```powershell
docker compose up -d --build
```

### 4. Validar servicios

- Backend responde en `/health`.
- Frontend carga en el puerto publicado.
- La base de datos persiste en volumen.

## Migraciones y compatibilidad

- El proyecto crea tablas nuevas al iniciar el backend si no existen.
- Si la BD ya existe y necesitas aplicar cambios manuales, usa los scripts de `scripts/`.
- El matching no depende de esta parametrizacion y no se altera en esta revision.

## Pruebas recomendadas antes de produccion

- Crear empresa.
- Editar branding.
- Configurar perfil comercial.
- Registrar varios destinatarios de correo y WhatsApp.
- Ejecutar una busqueda SECOP.
- Validar que se generen oportunidades.
- Confirmar envio de correo y WhatsApp.
- Probar liberacion de oportunidades con confirmacion.

## Checklist final de produccion

- [ ] `.env` configurado en el VPS.
- [ ] Credenciales SMTP reales verificadas.
- [ ] Credenciales WhatsApp reales verificadas.
- [ ] Base de datos PostgreSQL persistente.
- [ ] `docker compose up -d --build` ejecutado sin errores.
- [ ] Frontend accesible desde la URL publica.
- [ ] Backend responde en `/health`.
- [ ] Perfil comercial editable por empresa.
- [ ] Destinatarios multiples funcionando.
- [ ] Logs y auditoria activos.
- [ ] No hay secretos en el repositorio.

## Archivos clave

- `frontend/src/pages/Configuracion.tsx`
- `frontend/src/pages/Empresas.tsx`
- `frontend/src/api/index.ts`
- `frontend/src/types/index.ts`
- `backend/routers/empresas.py`
- `backend/routers/notificaciones.py`
- `scripts/limpiar_resultados_historicos.sql`
- `scripts/migracion_perfil_comercial.sql`
