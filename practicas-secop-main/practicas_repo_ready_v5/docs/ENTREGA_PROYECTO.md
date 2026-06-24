# Documentacion de entrega - Practicas SECOP Intelligence

## 1. Resumen del proyecto

Practicas SECOP Intelligence es una aplicacion web multiempresa para buscar, analizar y gestionar oportunidades de contratacion publicadas en SECOP II.

El sistema permite:

- Buscar procesos en SECOP II en tiempo real.
- Ejecutar escaneos automaticos o manuales.
- Comparar licitaciones contra un catalogo de servicios por empresa.
- Guardar oportunidades relevantes en una base de datos.
- Evitar duplicados por empresa y proceso SECOP.
- Configurar destinatarios de notificacion por email y WhatsApp.
- Gestionar usuarios, roles, empresas, servicios, branding y auditoria.

## 2. Tecnologias utilizadas

Backend:

- Python 3.11
- FastAPI
- SQLAlchemy
- PostgreSQL
- APScheduler
- FAISS
- scikit-learn / sentence-transformers segun configuracion

Frontend:

- React
- Vite
- TypeScript
- Tailwind CSS
- React Query
- Zustand

Infraestructura local:

- Docker
- Docker Compose
- PostgreSQL 16

## 3. Arquitectura general

La aplicacion esta separada en tres servicios:

- `frontend`: interfaz web React/Vite.
- `backend`: API REST con FastAPI.
- `postgres`: base de datos relacional.

Flujo principal:

1. El usuario inicia sesion.
2. El usuario selecciona o administra una empresa.
3. La empresa configura servicios, destinatarios y umbral IA.
4. El sistema consulta SECOP II.
5. El motor IA compara licitaciones contra servicios activos.
6. Los matches se guardan si superan el umbral configurado.
7. Se omiten oportunidades ya reportadas anteriormente para la misma empresa.
8. Se muestran resultados en dashboard y se notifican por canales configurados.

## 4. Roles y permisos

SUPERADMIN:

- Gestiona todas las empresas.
- Crea usuarios para cualquier empresa.
- Configura branding, destinatarios, scheduler y gobernanza.
- Consulta auditoria.

ADMIN:

- Gestiona usuarios de su empresa.
- Configura servicios, destinatarios, scheduler y branding de su empresa.
- Consulta auditoria de su empresa.

ANALISTA:

- Consulta dashboard.
- Busca en SECOP.
- Ejecuta escaneos manuales.

VIEWER:

- Consulta informacion y oportunidades.
- No administra configuraciones.

## 5. Funcionalidades principales

### Login y autenticacion

El sistema usa JWT para autenticar usuarios. Las rutas protegidas requieren token Bearer.

### Empresas

Permite crear y administrar empresas con:

- Nombre
- NIT
- Dominio
- Logo
- Colores corporativos
- Configuracion SMTP
- Configuracion WhatsApp

### Servicios

Cada empresa tiene un catalogo de servicios activos. Estos servicios son usados por el motor IA para comparar contra licitaciones.

### Buscar en SECOP

La pantalla `Buscar en SECOP II` consulta procesos en tiempo real. Estos resultados no se guardan en base de datos.

El boton `SECOP II` redirecciona a:

```text
https://community.secop.gov.co/STS/Users/Login/Index?SkinName=CCE
```

### Dashboard

Muestra oportunidades detectadas y guardadas:

- Total detectadas
- Alta prioridad
- Media prioridad
- Baja prioridad
- Filtros por servicio, departamento y score
- Detalle de cada oportunidad

### Escaneo IA

El escaneo consulta SECOP II, filtra procesos vigentes y compara semanticamente cada licitacion contra servicios activos.

En local se usa:

```env
IA_BACKEND=hashing
MAX_LICITACIONES_IA=500
```

Esto evita depender de descargas externas de Hugging Face durante pruebas locales.

En produccion puede usarse:

```env
IA_BACKEND=transformer
IA_MODEL_NAME=sentence-transformers/paraphrase-multilingual-mpnet-base-v2
```

### Duplicados

El sistema evita reportar oportunidades duplicadas con la clave:

```text
empresa_id + id_proceso_secop
```

Si una oportunidad ya fue reportada para una empresa, no se vuelve a guardar ni notificar para esa misma empresa.

### Notificaciones

Los destinatarios se configuran por empresa.

Canales soportados:

- Email
- WhatsApp

Solo SUPERADMIN y ADMIN pueden administrar destinatarios.

Para Colombia, el sistema normaliza numeros como:

```text
3123254846 -> 573123254846
```

### Gobernanza

Permite previsualizar y eliminar oportunidades guardadas segun filtros:

- Fecha
- Score maximo
- Servicio
- Departamento

## 6. Ejecucion local con Docker

Desde la raiz del proyecto:

```powershell
docker compose up -d --build
```

Servicios:

```text
Frontend: http://localhost:5173
Backend:  http://localhost:8000
Health:   http://localhost:8000/health
Docs:     http://localhost:8000/docs
```

Credenciales locales:

Las credenciales locales deben definirse en el archivo `.env` o en las variables
de entorno del entorno Docker de desarrollo.

Detener servicios:

```powershell
docker compose down
```

## 7. Documentacion API

En desarrollo:

```text
http://localhost:8000/docs
http://localhost:8000/redoc
http://localhost:8000/openapi.json
```

En produccion, la documentacion automatica se desactiva por seguridad cuando:

```env
ENVIRONMENT=production
```

Si se necesita ver la documentacion en un ambiente de pruebas, usar:

```env
ENVIRONMENT=development
```

## 8. Pruebas realizadas

Pruebas locales ejecutadas:

- Build frontend con `npm.cmd run build`.
- Compilacion Python de backend.
- Docker Compose backend, frontend y PostgreSQL.
- Health check del backend.
- Login con superadmin local.
- Creacion de destinatario de prueba.
- Escaneo manual filtrado por Huila.
- Validacion de finalizacion del pipeline IA local.

Resultado de prueba de escaneo:

```text
Estado: COMPLETED
Departamento: Huila
Licitaciones procesadas: 39
Tiempo aproximado: 4 segundos
```

## 9. Consideraciones para produccion

- Usar PostgreSQL administrado.
- No usar SQLite en produccion.
- Configurar `SECRET_KEY` segura.
- Configurar `ALLOWED_ORIGINS` con la URL real del frontend.
- Configurar SMTP si se requieren correos reales.
- Configurar token WhatsApp si se requieren mensajes reales.
- Usar `IA_BACKEND=transformer` si se requiere matching semantico avanzado.
- Validar capacidad de memoria y CPU si se usa sentence-transformers.

## 10. Variables principales

Backend:

```env
ENVIRONMENT=production
DATABASE_URL=postgresql://...
SECRET_KEY=clave_segura_de_32_o_mas_caracteres
ADMIN_EMAIL=admin@empresa.com
ADMIN_PASSWORD=ClaveSeguraProduccion123
ALLOWED_ORIGINS=https://frontend.example.com
FRONTEND_URL=https://frontend.example.com
IA_BACKEND=transformer
IA_MODEL_NAME=sentence-transformers/paraphrase-multilingual-mpnet-base-v2
UMBRAL_SIMILITUD=0.50
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=465
CORREO_EMISOR=
CORREO_CONTRASENA=
URL_API_WHATSAPP=https://api.callmebot.com/whatsapp.php
TOKEN_WHATSAPP=
```

Frontend:

```env
VITE_API_URL=https://backend.example.com
```
