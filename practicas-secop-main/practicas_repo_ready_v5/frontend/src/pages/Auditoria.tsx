import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Shield, RefreshCw, Building2 } from 'lucide-react'
import { authApi, empresasApi } from '../api'
import { useAuthStore } from '../store/authStore'
import { useEmpresaStore } from '../store/empresaStore'
import type { AuditEntry, Empresa } from '../types'

const ACCION_COLORS: Record<string, string> = {
  LOGIN_OK:             'bg-emerald-100 text-emerald-800',
  LOGIN_FAIL:           'bg-red-100 text-red-800',
  CREATE_USER:          'bg-blue-100 text-blue-800',
  UPDATE_USER:          'bg-blue-100 text-blue-800',
  DEACTIVATE_USER:      'bg-orange-100 text-orange-800',
  CREATE_COMPANY:       'bg-indigo-100 text-indigo-800',
  UPDATE_COMPANY:       'bg-indigo-100 text-indigo-800',
  UPDATE_BRANDING:      'bg-indigo-100 text-indigo-800',
  DEACTIVATE_COMPANY:   'bg-red-100 text-red-800',
  CREATE_SERVICE:       'bg-teal-100 text-teal-800',
  UPDATE_SERVICE:       'bg-teal-100 text-teal-800',
  DELETE_SERVICE:       'bg-red-100 text-red-800',
  CREATE_RECIPIENT:     'bg-cyan-100 text-cyan-800',
  UPDATE_RECIPIENT:     'bg-cyan-100 text-cyan-800',
  DEACTIVATE_RECIPIENT: 'bg-orange-100 text-orange-800',
  DELETE_PROCESSES:     'bg-red-100 text-red-800',
  MANUAL_SCAN:          'bg-purple-100 text-purple-800',
  UPDATE_SCHEDULER:     'bg-amber-100 text-amber-800',
  RESET_PASSWORD:       'bg-gray-100 text-gray-700',
  CHANGE_PASSWORD:      'bg-gray-100 text-gray-700',
}

export default function Auditoria() {
  const usuario = useAuthStore(s => s.usuario)
  const selectedEmpresaId = useEmpresaStore(s => s.selectedEmpresaId)
  const esSuperAdmin = usuario?.rol === 'SUPERADMIN'
  const [empresaFiltro, setEmpresaFiltro] = useState<number | null>(selectedEmpresaId ?? null)
  const [usuarioFiltro, setUsuarioFiltro] = useState('')
  const empresaId = esSuperAdmin ? empresaFiltro : usuario?.empresa_id ?? null

  const { data: empresas = [] } = useQuery<Empresa[]>({
    queryKey: ['empresas-auditoria'],
    queryFn: () => empresasApi.listar(false),
    enabled: esSuperAdmin,
  })

  const { data: logs = [], isLoading, refetch, isFetching } = useQuery<AuditEntry[]>({
    queryKey: ['audit-log', empresaId],
    queryFn: () => authApi.getAuditLog(200, empresaId),
    enabled: esSuperAdmin || !!empresaId,
    staleTime: 30_000,
  })

  const logsFiltrados = usuarioFiltro.trim()
    ? logs.filter(l => (l.email ?? '').toLowerCase().includes(usuarioFiltro.trim().toLowerCase()))
    : logs

  return (
    <div className="space-y-6 p-4 sm:p-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">Log de Auditoria</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            {esSuperAdmin
              ? 'SUPERADMIN puede consultar todos los eventos o filtrar por empresa.'
              : 'Registro limitado a los eventos de tu empresa.'}
          </p>
        </div>
        <button onClick={() => refetch()} disabled={(!empresaId && !esSuperAdmin) || isFetching} className="btn-secondary">
          <RefreshCw size={14} className={isFetching ? 'animate-spin' : ''}/>
          Actualizar
        </button>
      </div>

      <div className="card p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {esSuperAdmin ? (
            <div>
              <label className="label">Empresa</label>
              <select
                className="input"
                value={empresaId ?? ''}
                onChange={e => setEmpresaFiltro(e.target.value ? Number(e.target.value) : null)}
              >
                <option value="">Todas las empresas</option>
                {empresas.map(e => <option key={e.id} value={e.id}>{e.nombre}</option>)}
              </select>
            </div>
          ) : (
            <div className="rounded-lg bg-gray-50 px-3 py-2">
              <p className="text-xs font-medium text-gray-500">Empresa</p>
              <p className="text-sm text-gray-800">{usuario?.empresa_nombre ?? 'Empresa asignada'}</p>
            </div>
          )}

          <div>
            <label className="label">Usuario / correo</label>
            <input
              className="input"
              value={usuarioFiltro}
              onChange={e => setUsuarioFiltro(e.target.value)}
              placeholder="filtrar@empresa.com"
            />
          </div>

          <div className="flex items-end">
            <div className="w-full rounded-lg bg-blue-50 px-3 py-2 text-xs text-blue-700">
              <Building2 size={14} className="mb-1"/>
              {esSuperAdmin ? 'Vista global habilitada por rol SUPERADMIN.' : 'Gobernanza aplicada: solo tu empresa.'}
            </div>
          </div>
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="px-4 py-3 border-b border-gray-100 flex items-center gap-2">
          <Shield size={15} className="text-gray-400"/>
          <span className="text-sm font-medium text-gray-700">Eventos registrados</span>
          <span className="ml-auto bg-gray-100 text-gray-600 text-xs px-2 py-0.5 rounded-full">
            {logsFiltrados.length}
          </span>
        </div>

        {isLoading ? (
          <div className="py-12 text-center text-sm text-gray-400">
            <div className="loader w-6 h-6 mx-auto mb-2"/>Cargando logs...
          </div>
        ) : logsFiltrados.length === 0 ? (
          <div className="py-12 text-center text-sm text-gray-400">No hay eventos registrados</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px]">
              <thead className="bg-gray-50">
                <tr>
                  {['Fecha','Empresa','Accion','Usuario','Detalle','IP'].map(h => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {logsFiltrados.map((l: AuditEntry) => (
                  <tr key={l.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
                      {new Date(l.creado_en).toLocaleString('es-CO')}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-600">
                      {l.empresa_nombre ?? (l.empresa_id ? `Empresa ${l.empresa_id}` : 'Sistema')}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium
                                        ${ACCION_COLORS[l.accion] ?? 'bg-gray-100 text-gray-600'}`}>
                        {l.accion}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-700">{l.email ?? '-'}</td>
                    <td className="px-4 py-3 text-xs text-gray-500 max-w-[280px] truncate">{l.detalle ?? '-'}</td>
                    <td className="px-4 py-3 text-xs text-gray-400 font-mono">{l.ip ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
