# Flujo comercial de matching SECOP II

El motor dejó de usar la similitud semántica como criterio principal. Ahora trabaja en cuatro capas:

1. `Filtro comercial SECOP`
   - valor mínimo de oportunidad
   - UNSPSC permitido / excluido
   - tipos de contrato permitidos / excluidos
   - tipos de proceso permitidos / excluidos
   - descarte temprano de categorías no comerciales

2. `Clasificación de oportunidad`
   - detecta si la oportunidad es tecnológica, administrativa, arrendamiento, talento humano o indefinida
   - marca oportunidades que no son compatibles con el perfil de la empresa

3. `Recuperación con FAISS`
   - FAISS solo recupera candidatos similares
   - no define el score final

4. `Score comercial final`
   - 30% coincidencia con la línea de negocio
   - 25% cobertura de términos fuertes
   - 20% compatibilidad con clasificación SECOP
   - 15% similitud IA
   - 10% compatibilidad de contrato / proceso

## Perfil por empresa

Cada empresa tiene su propio perfil comercial guardado en la tabla `perfil_comercial_empresas`.

Campos principales:

- `lineas_negocio`
- `tipos_contrato_validos`
- `tipos_excluir`
- `tipo_proceso_validos`
- `tipo_proceso_excluir`
- `unspsc_validos`
- `unspsc_excluir`
- `valor_minimo_oportunidad`

## Endpoints

- `GET /empresas/{empresa_id}/perfil-comercial`
- `PUT /empresas/{empresa_id}/perfil-comercial`

Solo `SUPERADMIN` o `ADMIN` de la empresa pueden consultarlo o modificarlo.

## Limpieza de históricos

Script disponible:

- `scripts/limpiar_resultados_historicos.sql`

Elimina:

- `matches_oportunidades`
- `pipeline_jobs`
- `liberacion_procesos_log`

sin tocar usuarios, empresas ni catálogo.
