# Manual tecnico

## 1. Estructura del proyecto

```text
backend/
  main.py
  config.py
  database.py
  models.py
  pipeline.py
  routers/
  middleware/
  utils/

frontend/
  src/
    api/
    components/
    pages/
    store/
    types/

docker-compose.yml
```

## 2. Backend

Framework:

```text
FastAPI
```

Entrada principal:

```text
backend/main.py
```

Configuracion:

```text
backend/config.py
```

Modelos ORM:

```text
backend/database.py
```

Pipeline IA:

```text
backend/pipeline.py
```

Motor IA:

```text
backend/models.py
```

## 3. Frontend

Framework:

```text
React + Vite + TypeScript
```

Entrada:

```text
frontend/src/main.tsx
```

Rutas:

```text
frontend/src/App.tsx
```

Cliente API:

```text
frontend/src/api/client.ts
frontend/src/api/index.ts
```

Estado global:

```text
frontend/src/store/authStore.ts
frontend/src/store/empresaStore.ts
frontend/src/store/brandingStore.ts
```

## 4. Endpoints principales

Autenticacion:

```text
POST /auth/login
GET  /auth/me
POST /auth/register
POST /auth/forgot-password
POST /auth/reset-password
```

Empresas:

```text
GET    /empresas/
POST   /empresas/
PUT    /empresas/{id}
DELETE /empresas/{id}
```

Servicios:

```text
GET    /servicios/
POST   /servicios/
PUT    /servicios/{id}
DELETE /servicios/{id}
```

Oportunidades:

```text
GET /oportunidades/
GET /oportunidades/estadisticas
```

Scheduler:

```text
GET  /scheduler/config
PUT  /scheduler/config
POST /scheduler/ejecutar-ahora
GET  /scheduler/estado
```

Notificaciones:

```text
GET    /notificaciones/
POST   /notificaciones/
PUT    /notificaciones/{id}
DELETE /notificaciones/{id}
```

Busqueda SECOP:

```text
GET /secop-search/
GET /secop-search/sugerencias
```

Gobernanza:

```text
POST /gobernanza/procesos/previsualizar
POST /gobernanza/procesos/liberar
```

## 5. Pipeline IA

El pipeline se ejecuta desde:

```text
backend/pipeline.py
```

Pasos:

1. Consulta fuentes SECOP configuradas.
2. Detecta columnas relevantes.
3. Filtra licitaciones abiertas y vigentes.
4. Filtra por departamento si aplica.
5. Carga servicios activos de la empresa.
6. Genera embeddings o vectores locales.
7. Calcula similitud.
8. Aplica umbral IA.
9. Omite duplicados.
10. Guarda matches.
11. Envia notificaciones si estan configuradas.

## 6. Configuracion IA

Modo local recomendado:

```env
IA_BACKEND=hashing
MAX_LICITACIONES_IA=500
```

Este modo no descarga modelos externos.

Modo produccion recomendado si hay recursos suficientes:

```env
IA_BACKEND=transformer
IA_MODEL_NAME=sentence-transformers/paraphrase-multilingual-mpnet-base-v2
```

## 7. Base de datos

Tablas principales:

- `empresas`
- `usuarios`
- `catalogo_servicios`
- `matches_oportunidades`
- `config_scheduler`
- `destinatarios_notificacion`
- `audit_logs`
- `liberacion_procesos_log`

Restriccion de duplicados:

```text
empresa_id + id_proceso_secop
```

## 8. Seguridad

Medidas implementadas:

- JWT Bearer Token.
- CORS configurable.
- Rate limiting por IP.
- Headers de seguridad.
- Auditoria de acciones relevantes.
- Documentacion automatica deshabilitada en produccion.

## 9. Comandos utiles

Levantar entorno:

```powershell
docker compose up -d --build
```

Ver logs:

```powershell
docker compose logs -f backend
```

Detener:

```powershell
docker compose down
```

Build frontend:

```powershell
cd frontend
npm.cmd run build
```

Validar backend:

```powershell
python -m py_compile backend\config.py backend\models.py backend\pipeline.py
```

