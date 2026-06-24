BEGIN;

CREATE TABLE IF NOT EXISTS perfil_comercial_empresas (
    id SERIAL PRIMARY KEY,
    empresa_id INTEGER NOT NULL UNIQUE REFERENCES empresas(id) ON DELETE CASCADE,
    nombre_empresa VARCHAR(255) NOT NULL,
    lineas_negocio_json TEXT NOT NULL DEFAULT '[]',
    tipos_contrato_validos_json TEXT,
    tipos_excluir_json TEXT,
    tipo_proceso_validos_json TEXT,
    tipo_proceso_excluir_json TEXT,
    unspsc_validos_json TEXT,
    unspsc_excluir_json TEXT,
    valor_minimo_oportunidad DOUBLE PRECISION,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),
    actualizado_en TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_perfil_comercial_empresas_empresa_id
    ON perfil_comercial_empresas (empresa_id);

COMMIT;
