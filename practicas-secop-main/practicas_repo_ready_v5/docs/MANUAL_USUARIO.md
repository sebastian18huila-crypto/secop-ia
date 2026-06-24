# Manual de usuario

## 1. Ingreso al sistema

Abrir:

```text
http://localhost:5173
```

Credenciales locales:

```text
Ver las credenciales definidas en `.env` o en `docker-compose.yml` durante la ejecucion local.
```

## 2. Seleccion de empresa

Si el usuario es SUPERADMIN, debe seleccionar una empresa desde el menu lateral antes de consultar dashboard, usuarios, servicios o configuracion.

## 3. Dashboard

El dashboard muestra oportunidades detectadas por IA.

Acciones disponibles:

- Escanear ahora.
- Filtrar oportunidades por servicio.
- Filtrar por departamento.
- Filtrar por score.
- Abrir detalle de una oportunidad.
- Ir a SECOP II.

El enlace SECOP II abre:

```text
https://community.secop.gov.co/STS/Users/Login/Index?SkinName=CCE
```

## 4. Buscar en SECOP II

Esta pantalla permite buscar procesos en tiempo real.

Los resultados de esta pantalla no se guardan en base de datos.

Pasos:

1. Escribir una palabra clave.
2. Seleccionar rango de fechas si aplica.
3. Elegir limite de resultados.
4. Presionar `Buscar`.
5. Presionar `SECOP II` para abrir la pagina de ingreso a SECOP.

## 5. Servicios

Los servicios son el catalogo usado por la IA para detectar coincidencias.

Recomendaciones:

- Usar nombres claros.
- Agregar descripcion si aplica.
- Mantener activos solo servicios que se quieren comparar.

## 6. Usuarios

Disponible para SUPERADMIN y ADMIN.

Permite:

- Crear usuario.
- Asignar rol.
- Asignar empresa.
- Activar o desactivar usuarios.
- Ver u ocultar la contrasena temporal al crear usuarios.

## 7. Configuracion

Disponible para SUPERADMIN y ADMIN.

Permite configurar:

- Horarios de escaneo automatico.
- Umbral de similitud IA.
- Filtro por departamento.
- Imagen corporativa.
- Destinatarios de notificacion.

## 8. Destinatarios de notificacion

Cada empresa puede tener destinatarios propios.

Campos:

- Nombre
- Correo
- WhatsApp
- Recibir Email
- Recibir WhatsApp

Para WhatsApp Colombia se puede escribir:

```text
3123254846
```

El sistema lo guarda como:

```text
573123254846
```

## 9. Auditoria

Permite revisar acciones relevantes del sistema:

- Logins
- Creacion de usuarios
- Cambios de configuracion
- Escaneos manuales
- Gestion de destinatarios

## 10. Gobernanza

Permite liberar informacion almacenada.

Antes de eliminar, el sistema permite previsualizar registros afectados.

Usar esta funcion con cuidado.
