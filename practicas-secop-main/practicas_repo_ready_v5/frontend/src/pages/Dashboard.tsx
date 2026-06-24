import { useEffect, useMemo, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  TrendingUp, AlertCircle, Minus, Zap, Search,
  ChevronDown, ChevronUp, ExternalLink, Filter, X, Building2,
  Download,
} from 'lucide-react'
import { oportunidadesApi, schedulerApi } from '../api'
import { ScoreBadge } from '../components/Badge'
import { ScanLoader } from '../components/Spinner'
import { useAuthStore } from '../store/authStore'
import { useEmpresaStore } from '../store/empresaStore'
import type { Oportunidad, FiltrosOportunidades, ScanStatus, Estadisticas } from '../types'

const DEPARTAMENTOS_COLOMBIA = [
  'Amazonas', 'Antioquia', 'Arauca', 'Atlántico', 'Bogotá D.C.', 'Bolívar', 'Boyacá', 'Caldas', 'Caquetá',
  'Casanare', 'Cauca', 'Cesar', 'Chocó', 'Córdoba', 'Cundinamarca', 'Guainía', 'Guaviare', 'Huila',
  'La Guajira', 'Magdalena', 'Meta', 'Nariño', 'Norte de Santander', 'Putumayo', 'Quindío', 'Risaralda',
  'San Andrés, Providencia y Santa Catalina', 'Santander', 'Sucre', 'Tolima', 'Valle del Cauca', 'Vaupés', 'Vichada',
]

function StatCard({ label, value, icon: Icon, color }: {
  label: string; value: number; icon: any; color: string
}) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-3">
        <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">{label}</p>
        <div className={`p-1.5 rounded-lg ${color}`}>
          <Icon size={14} className="text-white" />
        </div>
      </div>
      <p className="text-3xl font-semibold text-gray-900">{value.toLocaleString()}</p>
    </div>
  )
}

function SeleccioneEmpresa() {
  return (
    <div className="card p-8 text-center text-gray-500">
      <Building2 size={32} className="mx-auto mb-3 text-gray-300"/>
      <p className="text-sm font-medium text-gray-700">Seleccione una empresa para visualizar información.</p>
      <p className="text-xs mt-1">El SUPERADMIN debe escoger la empresa desde el panel lateral.</p>
    </div>
  )
}

function OportunidadRow({ o, isNuevo }: { o: Oportunidad; isNuevo?: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <tr
        className={`${isNuevo ? 'bg-emerald-50 hover:bg-emerald-100 border-l-4 border-emerald-500' : 'hover:bg-gray-50'} cursor-pointer transition-colors`}
        onClick={() => setOpen(!open)}
      >
        <td className="px-4 py-3 text-sm font-medium text-gray-900 max-w-[180px] truncate">{o.entidad_publica}</td>
        <td className="px-4 py-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">{o.id_proceso_secop}</span>
            {isNuevo && <span className="text-[10px] font-semibold uppercase tracking-wide bg-emerald-600 text-white px-1.5 py-0.5 rounded">Nuevo</span>}
          </div>
        </td>
        <td className="px-4 py-3 text-sm text-gray-700 max-w-[200px] truncate">{o.servicio_relacionado}</td>
        <td className="px-4 py-3"><ScoreBadge score={o.score_ia} /></td>
        <td className="px-4 py-3 text-sm text-gray-600">{o.fecha_limite}</td>
        <td className="px-4 py-3 text-sm text-gray-500">{o.departamento ?? '—'}</td>
        <td className="px-4 py-3 text-gray-400">{open ? <ChevronUp size={14}/> : <ChevronDown size={14}/>}</td>
      </tr>
      {open && (
        <tr className={isNuevo ? 'bg-emerald-50/70' : 'bg-blue-50/60'}>
          <td colSpan={7} className="px-4 py-3">
            <div className="text-sm space-y-2 animate-fade-in">
              <p className="text-gray-700 leading-relaxed">
                <span className="font-medium">Descripción: </span>{o.descripcion_licitacion}
              </p>
              {o.explicacion_ia && (
                <div className="rounded-lg border border-gray-200 bg-white/80 p-3">
                  <p className="text-xs font-semibold text-gray-700 mb-1">Explicación del match</p>
                  <p className="text-xs text-gray-600 mb-2">{o.explicacion_ia.resumen}</p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div>
                      <p className="font-medium text-gray-500 mb-1">Coincidieron</p>
                      <p className="text-gray-700">{o.explicacion_ia.coincidencias_criticas.length > 0 ? o.explicacion_ia.coincidencias_criticas.join(', ') : 'Ninguna relevante'}</p>
                    </div>
                    <div>
                      <p className="font-medium text-gray-500 mb-1">Faltaron</p>
                      <p className="text-gray-700">{o.explicacion_ia.faltantes_criticas.length > 0 ? o.explicacion_ia.faltantes_criticas.join(', ') : 'Sin faltantes críticos'}</p>
                    </div>
                  </div>
                  {o.explicacion_ia.penalizaciones.length > 0 && (
                    <p className="text-[11px] text-amber-700 mt-2">
                      Penalizaciones: {o.explicacion_ia.penalizaciones.join(' | ')}
                    </p>
                  )}
                </div>
              )}
              <div className="flex flex-wrap gap-4 text-xs text-gray-500">
                {o.modalidad && <span><strong>Modalidad:</strong> {o.modalidad}</span>}
                {o.ciudad    && <span><strong>Ciudad:</strong> {o.ciudad}</span>}
                {o.valor_estimado && o.valor_estimado !== 'None' && (
                  <span><strong>Valor:</strong> ${Number(o.valor_estimado).toLocaleString('es-CO')} COP</span>
                )}
                <span><strong>Detectada:</strong> {o.fecha_descubrimiento}</span>
              </div>
              <a href={o.url_secop}
                 target="_blank" rel="noopener noreferrer" onClick={e => e.stopPropagation()}
                 className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:underline mt-1">
                <ExternalLink size={12}/> Abrir {o.notice_uid || o.id_proceso_secop} en SECOP II
              </a>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

export default function Dashboard() {
  const qc = useQueryClient()
  const usuario = useAuthStore(s => s.usuario)
  const selectedEmpresaId = useEmpresaStore(s => s.selectedEmpresaId)
  const esSuperAdmin = usuario?.rol === 'SUPERADMIN'
  const empresaId = esSuperAdmin ? selectedEmpresaId : usuario?.empresa_id ?? null

  const [filtros,       setFiltros]      = useState<FiltrosOportunidades>({ score_minimo: 0, limite: 100 })
  const [fServicio,     setFServicio]    = useState('')
  const [fDepto,        setFDepto]       = useState('')
  const [fScore,        setFScore]       = useState('0')
  const [scanDesde,     setScanDesde]    = useState('')
  const [scanHasta,     setScanHasta]    = useState('')
  const [scanDepto,     setScanDepto]    = useState('')
  const [scanRunning,   setScanRunning]  = useState(false)
  const [scanMsg,       setScanMsg]      = useState('')
  const [finalizando,   setFinalizando]  = useState(false)
  const [exportando,    setExportando]   = useState(false)
  const [ultimosNuevosIds, setUltimosNuevosIds] = useState<string[]>([])
  const [scanBanner, setScanBanner] = useState<{
    kind: 'success' | 'warning' | 'error' | 'info'
    title: string
    message: string
  } | null>(null)

  const { data: stats } = useQuery<Estadisticas>({
    queryKey: ['estadisticas', empresaId],
    queryFn:  () => oportunidadesApi.estadisticas(empresaId),
    enabled:  !!empresaId,
    refetchInterval: scanRunning ? 5_000 : false,
  })

  const { data: oportunidades = [], isLoading, refetch: refetchOportunidades } = useQuery<Oportunidad[]>({
    queryKey: ['oportunidades', empresaId, filtros],
    queryFn:  () => oportunidadesApi.listar({ ...filtros, empresa_id: empresaId ?? undefined }),
    enabled:  !!empresaId,
    refetchInterval: scanRunning ? 5_000 : false,
  })

  const { data: scanStatus } = useQuery<ScanStatus>({
    queryKey: ['scan-status', empresaId],
    queryFn:  () => schedulerApi.estado(empresaId),
    enabled:  !!empresaId && scanRunning,
    refetchInterval: scanRunning ? 3_000 : false,
  })

  const departamentosFiltro = useMemo(
    () => Array.from(new Set(stats?.departamentos ?? [])).filter(Boolean).sort(),
    [stats?.departamentos],
  )

  const serviciosFiltro = useMemo(
    () => Array.from(new Set(stats?.servicios ?? [])).filter(Boolean).sort(),
    [stats?.servicios],
  )

  const departamentosEscaneo = useMemo(
    () => Array.from(new Set([...DEPARTAMENTOS_COLOMBIA, ...departamentosFiltro])).sort(),
    [departamentosFiltro],
  )

  const nuevosIdsSet = useMemo(() => new Set(ultimosNuevosIds), [ultimosNuevosIds])

  const oportunidadesOrdenadas = useMemo(() => {
    if (nuevosIdsSet.size === 0) return oportunidades
    return [...oportunidades].sort((a, b) => {
      const aNuevo = nuevosIdsSet.has(a.id_proceso_secop) ? 1 : 0
      const bNuevo = nuevosIdsSet.has(b.id_proceso_secop) ? 1 : 0
      if (aNuevo !== bNuevo) return bNuevo - aNuevo
      return b.score_ia - a.score_ia
    })
  }, [oportunidades, nuevosIdsSet])

  const scanMut = useMutation({
    mutationFn: () => schedulerApi.ejecutarAhora(
      empresaId,
      scanDesde || undefined,
      scanHasta || undefined,
      scanDepto || undefined,
    ),
    onMutate: () => {
      setFinalizando(false)
      setScanRunning(true)
      setUltimosNuevosIds([])
      setScanBanner(null)
      setScanMsg('Escaneo en ejecución. La información se actualizará automáticamente al finalizar.')
    },
    onSuccess: (data) => setScanMsg(data.mensaje || 'Escaneo en ejecución.'),
    onError: () => {
      setScanRunning(false)
      setFinalizando(false)
      setScanMsg('')
    },
  })

  useEffect(() => {
    if (!scanRunning || finalizando || !scanStatus) return

    if (scanStatus.estado === 'COMPLETED' || scanStatus.estado === 'COMPLETADO') {
      setFinalizando(true)
      setUltimosNuevosIds(scanStatus.nuevos_ids ?? [])
      const nuevos = scanStatus.nuevos ?? 0
      const bajoScore = scanStatus.bajo_score ?? 0
      const duplicados = scanStatus.duplicados ?? 0
      const duplicadosLote = scanStatus.duplicados_lote ?? 0
      const duplicadosBd = scanStatus.duplicados_bd ?? 0
      if (nuevos > 0) {
        setScanBanner({
          kind: 'success',
          title: 'Escaneo finalizado',
          message: [
            `Se encontraron ${nuevos} nuevas oportunidades.`,
            duplicadosBd > 0 ? `${duplicadosBd} coincidencias ya estaban guardadas en base de datos.` : '',
            duplicadosLote > 0 ? `${duplicadosLote} registros venían repetidos en el mismo lote SECOP.` : '',
            bajoScore > 0 ? `${bajoScore} registros quedaron por debajo del umbral.` : '',
          ].filter(Boolean).join(' '),
        })
      } else {
        setScanBanner({
          kind: 'warning',
          title: 'Escaneo finalizado sin coincidencias',
          message: [
            'No se encontraron nuevas oportunidades por encima del umbral configurado.',
            duplicadosBd > 0 ? `${duplicadosBd} coincidencias ya estaban guardadas en base de datos.` : '',
            duplicadosLote > 0 ? `${duplicadosLote} registros venían repetidos en el mismo lote SECOP.` : '',
            bajoScore > 0 ? `${bajoScore} registros quedaron por debajo del umbral.` : '',
            'Revisa el catálogo de servicios o el umbral de similitud.',
          ].filter(Boolean).join(' '),
        })
      }
      setScanMsg('Escaneo finalizado. Actualizando cards y oportunidades encontradas...')
      Promise.all([
        qc.refetchQueries({ queryKey: ['estadisticas', empresaId] }),
        refetchOportunidades(),
      ]).finally(() => {
        setScanRunning(false)
        setFinalizando(false)
        setScanMsg('')
      })
    }

    if (scanStatus.estado === 'ERROR') {
      setScanBanner({
        kind: 'error',
        title: 'Error en el escaneo',
        message: scanStatus.mensaje || 'Se produjo un error durante el escaneo.',
      })
      setScanMsg(scanStatus.mensaje || 'Error durante el escaneo.')
      setTimeout(() => {
        setScanRunning(false)
        setFinalizando(false)
        setScanMsg('')
      }, 2500)
    }
  }, [scanRunning, finalizando, scanStatus, qc, empresaId, refetchOportunidades])

  const aplicar = () => setFiltros({
    empresa_id:    empresaId ?? undefined,
    servicio:      fServicio  || undefined,
    departamento:  fDepto     || undefined,
    score_minimo:  parseFloat(fScore) || 0,
    limite:        100,
  })

  const limpiar = () => {
    setFServicio(''); setFDepto(''); setFScore('0')
    setFiltros({ score_minimo: 0, limite: 100 })
  }

  const descargarExcel = async () => {
    if (!empresaId || oportunidades.length === 0) return
    setExportando(true)
    try {
      const response = await oportunidadesApi.exportarExcel({
        ...filtros,
        empresa_id: empresaId,
        limite: 5000,
      })
      const disposition = response.headers?.['content-disposition'] || ''
      const match = disposition.match(/filename="?([^"]+)"?/i)
      const filename = match?.[1] || `oportunidades_secop_${new Date().toISOString().slice(0, 10)}.xlsx`
      const url = window.URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } finally {
      setExportando(false)
    }
  }

  const hayFiltros = fServicio || fDepto || fScore !== '0'

  return (
    <div className="p-6 space-y-6">
      {scanRunning && (
        <ScanLoader mensaje={scanMsg || 'Escaneo en ejecución...'} />
      )}

      {scanBanner && (
        <div
          className={`rounded-lg border px-4 py-3 text-sm ${
            scanBanner.kind === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : scanBanner.kind === 'warning'
                ? 'border-amber-200 bg-amber-50 text-amber-800'
                : scanBanner.kind === 'error'
                  ? 'border-red-200 bg-red-50 text-red-800'
                  : 'border-blue-200 bg-blue-50 text-blue-800'
          }`}
        >
          <p className="font-medium">{scanBanner.title}</p>
          <p className="mt-1">{scanBanner.message}</p>
        </div>
      )}

      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">Dashboard</h1>
          <p className="text-sm text-gray-500 mt-0.5">Oportunidades SECOP II detectadas por IA</p>
        </div>
        <button
          onClick={() => scanMut.mutate()}
          disabled={!empresaId || scanRunning || scanMut.isPending}
          className="btn-primary"
        >
          <Zap size={15}/>
          {scanRunning ? 'Escaneando...' : 'Escanear ahora'}
        </button>
      </div>

      {!empresaId ? <SeleccioneEmpresa /> : (
        <>
          <div className="grid grid-cols-4 gap-4">
            <StatCard label="Total detectadas"     value={stats?.total          ?? 0} icon={Search}      color="bg-gray-400"/>
            <StatCard label="Alta prioridad ≥75%"  value={stats?.alta_prioridad ?? 0} icon={TrendingUp}  color="bg-emerald-500"/>
            <StatCard label="Media prioridad ≥55%" value={stats?.media_prioridad ?? 0} icon={AlertCircle} color="bg-amber-500"/>
            <StatCard label="Baja prioridad"       value={stats?.baja_prioridad ?? 0} icon={Minus}       color="bg-gray-400"/>
          </div>

          <div className="card p-4">
            <div className="flex items-center gap-2 mb-3">
              <Zap size={14} className="text-gray-400"/>
              <span className="text-sm font-medium text-gray-700">Parámetros opcionales para escanear ahora</span>
            </div>
            <div className="grid grid-cols-12 gap-3">
              <div className="col-span-12 md:col-span-3">
                <label className="block text-[11px] font-medium text-gray-500 mb-1">Fecha desde</label>
                <input type="date" value={scanDesde} onChange={e => setScanDesde(e.target.value)} className="input" />
              </div>
              <div className="col-span-12 md:col-span-3">
                <label className="block text-[11px] font-medium text-gray-500 mb-1">Fecha hasta</label>
                <input type="date" value={scanHasta} onChange={e => setScanHasta(e.target.value)} className="input" />
              </div>
              <div className="col-span-12 md:col-span-4">
                <label className="block text-[11px] font-medium text-gray-500 mb-1">Departamento SECOP</label>
                <select value={scanDepto} onChange={e => setScanDepto(e.target.value)} className="input">
                  <option value="">Todos los departamentos</option>
                  {departamentosEscaneo.map(d => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <button onClick={() => scanMut.mutate()} disabled={!empresaId || scanRunning || scanMut.isPending}
                      className="btn-primary col-span-12 md:col-span-2 justify-center self-end">
                <Zap size={15}/>{scanRunning ? 'Escaneando...' : 'Escanear'}
              </button>
            </div>
            <p className="text-xs text-gray-400 mt-2">
              Estos campos solo aplican al escaneo manual. No filtran las oportunidades ya almacenadas.
            </p>
          </div>

          <div className="card p-4">
            <div className="flex items-center gap-2 mb-3">
              <Filter size={14} className="text-gray-400"/>
              <span className="text-sm font-medium text-gray-700">Filtros de oportunidades encontradas</span>
              {hayFiltros && (
                <button onClick={limpiar} className="ml-auto flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600">
                  <X size={12}/> Limpiar
                </button>
              )}
            </div>
            <div className="grid grid-cols-12 gap-3">
              <select value={fServicio} onChange={e => setFServicio(e.target.value)} className="input col-span-12 md:col-span-4">
                <option value="">Todos los servicios encontrados</option>
                {serviciosFiltro.map(s => <option key={s} value={s}>{s}</option>)}
              </select>
              <select value={fDepto} onChange={e => setFDepto(e.target.value)} className="input col-span-12 md:col-span-4">
                <option value="">Todos los departamentos encontrados</option>
                {departamentosFiltro.map(d => <option key={d} value={d}>{d}</option>)}
              </select>
              <select value={fScore} onChange={e => setFScore(e.target.value)} className="input col-span-12 md:col-span-2">
                <option value="0">Todos los scores</option>
                <option value="0.75">Alta ≥75%</option>
                <option value="0.55">Media+ ≥55%</option>
                <option value="0.50">≥50%</option>
              </select>
              <button onClick={aplicar} className="btn-primary col-span-12 md:col-span-2 justify-center">Filtrar</button>
            </div>
          </div>

          <div className="card overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-100 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-gray-700">Oportunidades</span>
                <span className="bg-gray-100 text-gray-600 text-xs px-2 py-0.5 rounded-full">
                  {oportunidadesOrdenadas.length}
                </span>
                {ultimosNuevosIds.length > 0 && (
                  <span className="bg-emerald-100 text-emerald-700 text-xs px-2 py-0.5 rounded-full">
                    {ultimosNuevosIds.length} nuevo{ultimosNuevosIds.length !== 1 ? 's' : ''}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3">
                <p className="hidden sm:block text-xs text-gray-400">Haz clic en una fila para ver detalle</p>
                <button
                  onClick={descargarExcel}
                  disabled={!empresaId || oportunidades.length === 0 || exportando}
                  className="btn-secondary text-xs px-3 py-1.5"
                >
                  <Download size={13}/>
                  {exportando ? 'Exportando...' : 'Excel'}
                </button>
              </div>
            </div>

            {isLoading ? (
              <div className="py-16 text-center text-sm text-gray-400">
                <div className="loader w-6 h-6 mx-auto mb-2"/>Cargando oportunidades...
              </div>
            ) : oportunidades.length === 0 ? (
              <div className="py-16 text-center text-sm text-gray-400">
                Sin resultados. Ajusta los filtros o ejecuta un escaneo.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-gray-50">
                    <tr>
                      {['Entidad','ID SECOP','Servicio','Match IA','Cierre','Depto.',''].map(h => (
                        <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wide">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {oportunidadesOrdenadas.map((o: Oportunidad) => (
                      <OportunidadRow key={o.id} o={o} isNuevo={nuevosIdsSet.has(o.id_proceso_secop)} />
                    )) }
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
