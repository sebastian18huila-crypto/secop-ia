import { useEffect, useMemo, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Clock, Sliders, Save, Palette, UsersRound, Trash2, Eye, Plus, X, Building2, ShieldCheck } from 'lucide-react'
import { authApi, empresasApi, gobernanzaApi, notificacionesApi, oportunidadesApi, schedulerApi } from '../api'
import { useAuthStore } from '../store/authStore'
import { useBrandingStore } from '../store/brandingStore'
import { useEmpresaStore } from '../store/empresaStore'
import { useToast } from '../components/Badge'
import type { Destinatario, Empresa, PerfilComercial, PerfilComercialLinea, SchedulerConfig } from '../types'

const hoy = new Date().toISOString().slice(0, 10)

const perfilVacio: PerfilComercial = {
  empresa_id: 0,
  nombre_empresa: '',
  lineas_negocio: [],
  tipos_contrato_validos: [],
  tipos_excluir: [],
  tipo_proceso_validos: [],
  tipo_proceso_excluir: [],
  unspsc_validos: [],
  unspsc_excluir: [],
  valor_minimo_oportunidad: null,
}

const lineaVacia: PerfilComercialLinea = {
  nombre: '',
  familia: '',
  palabras_fuertes: [],
  palabras_debiles: [],
}

export default function Configuracion() {
  const qc = useQueryClient()
  const usuario  = useAuthStore(s => s.usuario)
  const esAdmin  = usuario?.rol === 'SUPERADMIN' || usuario?.rol === 'ADMIN'
  const esSuperAdmin = usuario?.rol === 'SUPERADMIN'
  const { setBranding } = useBrandingStore()
  const { selectedEmpresaId, setSelectedEmpresaId } = useEmpresaStore()
  const { show, ToastComponent } = useToast()

  const { data: empresas = [] } = useQuery<Empresa[]>({
    queryKey: ['empresas'],
    queryFn: () => empresasApi.listar(false),
    enabled: esSuperAdmin,
  })

  const empresaId = esSuperAdmin ? selectedEmpresaId : usuario?.empresa_id ?? null

  const empresaActual = useMemo(() => {
    if (esSuperAdmin) return empresas.find(e => e.id === empresaId) ?? null
    return null
  }, [empresas, empresaId, esSuperAdmin])

  const { data: brandingActual } = useQuery({
    queryKey: ['branding-config', empresaId],
    queryFn: () => authApi.getBranding(empresaId),
    enabled: !!empresaId,
  })

  const { data: perfilComercial } = useQuery<PerfilComercial>({
    queryKey: ['perfil-comercial', empresaId],
    queryFn: () => empresasApi.obtenerPerfilComercial(empresaId!),
    enabled: !!empresaId,
  })

  const [form, setForm] = useState<SchedulerConfig>({
    empresa_id: empresaId,
    hora_manana: '09:00', hora_tarde: '15:00',
    activo: true, umbral_ia: 0.55, filtro_depto: null,
  })

  const [brandingForm, setBrandingForm] = useState({
    nombre: '', logo_url: '', color_primary: '#1a56db', color_secondary: '#0e3a8c',
  })

  const [perfilForm, setPerfilForm] = useState<PerfilComercial>(perfilVacio)

  const [destForm, setDestForm] = useState<any>({
    nombre: '', email: '', telefono_whatsapp: '', recibe_email: true, recibe_whatsapp: false, activo: true,
  })

  const [limpieza, setLimpieza] = useState({
    antes_de: hoy, score_maximo: '0.60', servicio: '', departamento: '', borrar_todo: false,
  })
  const [preview, setPreview] = useState<any>(null)

  const { data: config } = useQuery<SchedulerConfig>({
    queryKey: ['scheduler-config', empresaId],
    queryFn: () => schedulerApi.getConfig(empresaId),
    enabled: !!empresaId,
  })

  const { data: destinatarios = [] } = useQuery<Destinatario[]>({
    queryKey: ['destinatarios', empresaId],
    queryFn: () => notificacionesApi.listar(empresaId),
    enabled: !!empresaId,
  })

  const { data: stats } = useQuery({
    queryKey: ['estadisticas-config', empresaId],
    queryFn: () => oportunidadesApi.estadisticas(empresaId),
    enabled: !!empresaId,
  })

  useEffect(() => { if (config) setForm(config) }, [config])
  useEffect(() => {
    if (empresaActual) {
      setBrandingForm({
        nombre: empresaActual.nombre,
        logo_url: empresaActual.logo_url ?? '',
        color_primary: empresaActual.color_primary,
        color_secondary: empresaActual.color_secondary,
      })
    } else if (brandingActual) {
      setBrandingForm({
        nombre: brandingActual.empresa_nombre,
        logo_url: brandingActual.empresa_logo_url ?? '',
        color_primary: brandingActual.empresa_color_primary,
        color_secondary: brandingActual.empresa_color_secondary,
      })
    }
  }, [empresaActual, brandingActual])
  useEffect(() => {
    if (perfilComercial) setPerfilForm(perfilComercial)
  }, [perfilComercial])

  const saveMut = useMutation({
    mutationFn: () => schedulerApi.updateConfig({ ...form, empresa_id: empresaId }),
    onSuccess: (d) => show(d.mensaje),
    onError: (e: any) => show(e.response?.data?.detail ?? 'Error al guardar', 'error'),
  })

  const brandingMut = useMutation({
    mutationFn: () => empresasApi.actualizarBranding(empresaId!, brandingForm),
    onSuccess: (empresa: Empresa) => {
      qc.invalidateQueries({ queryKey: ['empresas'] })
      setBranding({
        empresa_id: empresa.id,
        empresa_nombre: empresa.nombre,
        empresa_logo_url: empresa.logo_url ?? '',
        empresa_color_primary: empresa.color_primary,
        empresa_color_secondary: empresa.color_secondary,
      })
      show('Imagen corporativa actualizada')
    },
    onError: (e: any) => show(e.response?.data?.detail ?? 'Error al guardar branding', 'error'),
  })

  const perfilMut = useMutation({
    mutationFn: () => empresasApi.actualizarPerfilComercial(empresaId!, perfilForm),
    onSuccess: (perfil: PerfilComercial) => {
      qc.invalidateQueries({ queryKey: ['perfil-comercial', empresaId] })
      setPerfilForm(perfil)
      show('Perfil comercial guardado')
    },
    onError: (e: any) => show(e.response?.data?.detail ?? 'Error al guardar perfil comercial', 'error'),
  })

  const crearDestMut = useMutation({
    mutationFn: () => notificacionesApi.crear({ ...destForm, empresa_id: empresaId }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['destinatarios'] })
      setDestForm({ nombre: '', email: '', telefono_whatsapp: '', recibe_email: true, recibe_whatsapp: false, activo: true })
      show('Destinatario agregado')
    },
    onError: (e: any) => show(e.response?.data?.detail ?? 'Error al crear destinatario', 'error'),
  })

  const eliminarDestMut = useMutation({
    mutationFn: (id: number) => notificacionesApi.eliminar(id, empresaId),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['destinatarios'] }); show('Destinatario desactivado') },
    onError: () => show('Error al desactivar destinatario', 'error'),
  })

  const previewMut = useMutation({
    mutationFn: () => gobernanzaApi.previsualizar({
      empresa_id: empresaId,
      antes_de: limpieza.borrar_todo ? null : (limpieza.antes_de || null),
      score_maximo: limpieza.borrar_todo ? null : (limpieza.score_maximo ? Number(limpieza.score_maximo) : null),
      servicio: limpieza.borrar_todo ? null : (limpieza.servicio || null),
      departamento: limpieza.borrar_todo ? null : (limpieza.departamento || null),
      borrar_todo: limpieza.borrar_todo,
    }),
    onSuccess: setPreview,
    onError: (e: any) => show(e.response?.data?.detail ?? 'Error al previsualizar', 'error'),
  })

  const liberarMut = useMutation({
    mutationFn: () => gobernanzaApi.liberar({
      empresa_id: empresaId,
      antes_de: limpieza.borrar_todo ? null : (limpieza.antes_de || null),
      score_maximo: limpieza.borrar_todo ? null : (limpieza.score_maximo ? Number(limpieza.score_maximo) : null),
      servicio: limpieza.borrar_todo ? null : (limpieza.servicio || null),
      departamento: limpieza.borrar_todo ? null : (limpieza.departamento || null),
      borrar_todo: limpieza.borrar_todo,
      confirmar: true,
    }),
    onSuccess: (d) => {
      setPreview(null)
      qc.invalidateQueries({ queryKey: ['oportunidades'] })
      qc.invalidateQueries({ queryKey: ['estadisticas'] })
      show(`Procesos eliminados: ${d.registros_eliminados}`)
    },
    onError: (e: any) => show(e.response?.data?.detail ?? 'Error al liberar procesos', 'error'),
  })

  const set = (k: keyof SchedulerConfig, v: any) => setForm(f => ({ ...f, [k]: v }))
  const setPerfil = (k: keyof PerfilComercial, v: any) => setPerfilForm(f => ({ ...f, [k]: v }))
  const setLinea = (idx: number, k: keyof PerfilComercialLinea, v: any) =>
    setPerfilForm(f => ({
      ...f,
      lineas_negocio: f.lineas_negocio.map((linea, i) => i === idx ? { ...linea, [k]: v } : linea),
    }))
  const agregarLinea = () => setPerfilForm(f => ({ ...f, lineas_negocio: [...f.lineas_negocio, { ...lineaVacia }] }))
  const eliminarLinea = (idx: number) => setPerfilForm(f => ({ ...f, lineas_negocio: f.lineas_negocio.filter((_, i) => i !== idx) }))
  const normalizarLista = (valor: string) =>
    valor
      .split('\n')
      .map(item => item.trim())
      .filter(Boolean)

  return (
    <div className="max-w-5xl space-y-6 p-4 sm:p-6">
      {ToastComponent}

      <div>
        <h1 className="text-xl font-semibold text-gray-900">Configuración</h1>
        <p className="text-sm text-gray-500 mt-0.5">Parámetros por empresa, destinatarios y gobernanza de información</p>
      </div>

      {esSuperAdmin && (
        <div className="card p-5">
          <label className="label">Empresa a configurar</label>
          <select className="input max-w-md" value={empresaId ?? ''} onChange={e => { setSelectedEmpresaId(e.target.value ? Number(e.target.value) : null); setPreview(null); setPerfilForm(perfilVacio) }}>
            <option value="">Seleccione empresa</option>
            {empresas.map(e => <option key={e.id} value={e.id}>{e.nombre}</option>)}
          </select>
        </div>
      )}

      {!empresaId ? (
        <div className="card p-8 text-center text-gray-500">
          <Building2 size={32} className="mx-auto mb-3 text-gray-300"/>
          <p className="text-sm font-medium text-gray-700">Seleccione una empresa para configurar parámetros.</p>
          <p className="text-xs mt-1">El SUPERADMIN debe escoger la empresa desde el panel lateral o desde este selector.</p>
        </div>
      ) : (
      <>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5 space-y-5">
          <div className="flex items-center gap-2">
            <Clock size={16} className="text-brand-600"/>
            <h2 className="text-sm font-semibold text-gray-800">Horario de escaneo automático</h2>
          </div>

          <div className="flex items-center justify-between py-3 border-b border-gray-100">
            <div>
              <p className="text-sm font-medium text-gray-700">Escaneo activo</p>
              <p className="text-xs text-gray-500">Habilita o deshabilita el ciclo automático diario para la empresa.</p>
            </div>
            <button onClick={() => esAdmin && set('activo', !form.activo)} disabled={!esAdmin} className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${form.activo ? 'bg-brand-600' : 'bg-gray-300'} ${!esAdmin ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}>
              <span className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${form.activo ? 'translate-x-6' : 'translate-x-1'}`}/>
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Escaneo mañana</label>
              <input type="time" value={form.hora_manana} onChange={e => set('hora_manana', e.target.value)} disabled={!esAdmin} className="input"/>
            </div>
            <div>
              <label className="label">Escaneo tarde</label>
              <input type="time" value={form.hora_tarde} onChange={e => set('hora_tarde', e.target.value)} disabled={!esAdmin} className="input"/>
            </div>
          </div>

          <div>
            <label className="label">Filtro por departamento</label>
            <input type="text" value={form.filtro_depto ?? ''} onChange={e => set('filtro_depto', e.target.value || null)} disabled={!esAdmin} placeholder="Ej: Huila — vacío busca en Colombia" className="input"/>
          </div>
        </div>

        <div className="card p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-brand-600"/>
            <h2 className="text-sm font-semibold text-gray-800">Parámetros de IA</h2>
          </div>

          <div>
            <label className="label">Umbral de similitud — <strong>{(form.umbral_ia * 100).toFixed(0)}%</strong></label>
            <p className="text-xs text-gray-500 mb-3">Ajusta el mínimo de similitud según el volumen y ruido que quieras aceptar. El valor recomendado es 55%, pero puedes moverlo libremente.</p>
            <div className="flex items-center gap-4">
              <input type="range" min="0" max="1" step="0.01" value={form.umbral_ia} onChange={e => set('umbral_ia', parseFloat(e.target.value))} disabled={!esAdmin} className="flex-1 accent-brand-600 disabled:opacity-50"/>
              <span className="w-14 text-center text-sm font-semibold bg-gray-100 px-2 py-1 rounded-lg">{(form.umbral_ia * 100).toFixed(0)}%</span>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {[0, 0.25, 0.5, 0.75, 1].map(valor => (
                <button key={valor} type="button" onClick={() => set('umbral_ia', valor)} disabled={!esAdmin} className="rounded-lg border border-gray-200 px-2.5 py-1 text-xs text-gray-600 hover:bg-gray-50 disabled:opacity-50">
                  {(valor * 100).toFixed(0)}%
                </button>
              ))}
            </div>
          </div>

          {esAdmin && (
            <button onClick={() => saveMut.mutate()} disabled={saveMut.isPending || !empresaId} className="btn-primary">
              <Save size={15}/>{saveMut.isPending ? 'Guardando...' : 'Guardar configuración'}
            </button>
          )}
        </div>
      </div>

      {esAdmin && empresaId && (
        <div className="card p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Palette size={16} className="text-brand-600"/>
            <h2 className="text-sm font-semibold text-gray-800">Imagen corporativa</h2>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Nombre visible</label>
              <input className="input" value={brandingForm.nombre} onChange={e => setBrandingForm(f => ({ ...f, nombre: e.target.value }))}/>
            </div>
            <div>
              <label className="label">Logo URL</label>
              <input className="input" value={brandingForm.logo_url} onChange={e => setBrandingForm(f => ({ ...f, logo_url: e.target.value }))}/>
            </div>
            <div>
              <label className="label">Color primario</label>
              <input type="color" className="input h-10 p-1" value={brandingForm.color_primary} onChange={e => setBrandingForm(f => ({ ...f, color_primary: e.target.value }))}/>
            </div>
            <div>
              <label className="label">Color secundario</label>
              <input type="color" className="input h-10 p-1" value={brandingForm.color_secondary} onChange={e => setBrandingForm(f => ({ ...f, color_secondary: e.target.value }))}/>
            </div>
          </div>
          <button onClick={() => brandingMut.mutate()} disabled={brandingMut.isPending} className="btn-primary"><Save size={15}/>Guardar imagen corporativa</button>
        </div>
      )}

      {esAdmin && empresaId && (
        <div className="card p-5 space-y-5">
          <div className="flex items-center gap-2">
            <ShieldCheck size={16} className="text-brand-600"/>
            <div>
              <h2 className="text-sm font-semibold text-gray-800">Perfil comercial por empresa</h2>
              <p className="text-xs text-gray-500">Este perfil alimenta la parametrización comercial sin tocar el score ni el matching.</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Nombre del perfil</label>
              <input
                className="input"
                value={perfilForm.nombre_empresa}
                onChange={e => setPerfil('nombre_empresa', e.target.value)}
                placeholder="Nombre visible del perfil"
              />
            </div>
            <div>
              <label className="label">Valor mínimo de oportunidad</label>
              <input
                type="number"
                min="0"
                step="1000000"
                className="input"
                value={perfilForm.valor_minimo_oportunidad ?? ''}
                onChange={e => setPerfil('valor_minimo_oportunidad', e.target.value ? Number(e.target.value) : null)}
                placeholder="50000000"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {[
              ['Líneas de negocio', 'lineas_negocio', 'Soporte SAP, ciberseguridad, cloud'],
              ['Tipos de contrato válidos', 'tipos_contrato_validos', 'consultoría\nimplementación\nsoporte software'],
              ['Tipos de contrato excluidos', 'tipos_excluir', 'talento humano\narrendamiento'],
              ['Tipos de proceso válidos', 'tipo_proceso_validos', 'licitación pública\nselección abreviada'],
              ['Tipos de proceso excluidos', 'tipo_proceso_excluir', 'mínima cuantía'],
              ['UNSPSC válidos', 'unspsc_validos', '43230000\n81110000'],
              ['UNSPSC excluidos', 'unspsc_excluir', '80111600'],
            ].map(([label, key, placeholder]) => (
              <div key={String(key)} className="space-y-2">
                <label className="label">{label}</label>
                {key === 'lineas_negocio' ? (
                  <div className="space-y-3">
                    {perfilForm.lineas_negocio.length === 0 && (
                      <div className="rounded-lg border border-dashed border-gray-200 p-3 text-xs text-gray-500">
                        Agrega una o más líneas para definir el perfil comercial.
                      </div>
                    )}
                    {perfilForm.lineas_negocio.map((linea, idx) => (
                      <div key={`${linea.nombre || 'linea'}-${idx}`} className="rounded-lg border border-gray-200 p-3 space-y-3">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-gray-600">Línea {idx + 1}</span>
                          <button type="button" onClick={() => eliminarLinea(idx)} className="text-xs text-red-600 hover:underline">Eliminar</button>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <input
                            className="input"
                            value={linea.nombre}
                            onChange={e => setLinea(idx, 'nombre', e.target.value)}
                            placeholder="Nombre de la línea"
                          />
                          <input
                            className="input"
                            value={linea.familia ?? ''}
                            onChange={e => setLinea(idx, 'familia', e.target.value)}
                            placeholder="Familia comercial"
                          />
                        </div>
                        <textarea
                          className="input min-h-[84px]"
                          value={linea.palabras_fuertes.join('\n')}
                          onChange={e => setLinea(idx, 'palabras_fuertes', normalizarLista(e.target.value))}
                          placeholder="Palabras fuertes, una por línea"
                        />
                        <textarea
                          className="input min-h-[84px]"
                          value={linea.palabras_debiles.join('\n')}
                          onChange={e => setLinea(idx, 'palabras_debiles', normalizarLista(e.target.value))}
                          placeholder="Palabras débiles, una por línea"
                        />
                      </div>
                    ))}
                    <button type="button" onClick={agregarLinea} className="btn-secondary">
                      <Plus size={15}/>Agregar línea
                    </button>
                  </div>
                ) : (
                  <textarea
                    className="input min-h-[92px]"
                    value={(perfilForm[key as keyof PerfilComercial] as string[]).join('\n')}
                    onChange={e => setPerfil(key as keyof PerfilComercial, normalizarLista(e.target.value))}
                    placeholder={placeholder}
                  />
                )}
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button onClick={() => perfilMut.mutate()} disabled={perfilMut.isPending} className="btn-primary">
              <Save size={15}/>{perfilMut.isPending ? 'Guardando...' : 'Guardar perfil comercial'}
            </button>
          </div>
        </div>
      )}

      {esAdmin && empresaId && (
        <div className="card p-5 space-y-4">
          <div className="flex items-center gap-2">
            <UsersRound size={16} className="text-brand-600"/>
            <h2 className="text-sm font-semibold text-gray-800">Destinatarios de notificación</h2>
          </div>
          <p className="text-xs text-gray-500">Cada fila crea un receptor independiente para la empresa seleccionada. Puedes registrar tantos correos y teléfonos como necesites; para Colombia puedes escribir WhatsApp como 3123254846 y se guardará con indicativo 57.</p>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
            <input className="input" placeholder="Nombre" value={destForm.nombre} onChange={e => setDestForm((f: any) => ({ ...f, nombre: e.target.value }))}/>
            <input type="email" className="input" placeholder="Correo destino" value={destForm.email} onChange={e => setDestForm((f: any) => ({ ...f, email: e.target.value }))}/>
            <input type="tel" className="input" placeholder="WhatsApp: 3123254846" value={destForm.telefono_whatsapp} onChange={e => setDestForm((f: any) => ({ ...f, telefono_whatsapp: e.target.value }))}/>
            <div className="flex items-center gap-3 text-xs text-gray-600">
              <label className="flex items-center gap-1"><input type="checkbox" checked={destForm.recibe_email} onChange={e => setDestForm((f: any) => ({ ...f, recibe_email: e.target.checked }))}/> Email</label>
              <label className="flex items-center gap-1"><input type="checkbox" checked={destForm.recibe_whatsapp} onChange={e => setDestForm((f: any) => ({ ...f, recibe_whatsapp: e.target.checked }))}/> WhatsApp</label>
            </div>
            <button className="btn-primary" onClick={() => crearDestMut.mutate()} disabled={!destForm.nombre.trim()}><Plus size={15}/>Agregar</button>
          </div>
          <div className="overflow-hidden rounded-lg border">
            <div className="overflow-x-auto">
            <table className="w-full min-w-[720px]">
              <thead className="bg-gray-50">
                <tr>{['Nombre','Correo','WhatsApp','Canales','Estado',''].map(h => <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {destinatarios.map(d => (
                  <tr key={d.id}>
                    <td className="px-4 py-3 text-sm font-medium text-gray-900">{d.nombre}</td>
                    <td className="px-4 py-3 text-sm text-gray-600">{d.email ?? '—'}</td>
                    <td className="px-4 py-3 text-sm text-gray-600">{d.telefono_whatsapp ?? '—'}</td>
                    <td className="px-4 py-3 text-xs text-gray-600">{[d.recibe_email && 'Email', d.recibe_whatsapp && 'WhatsApp'].filter(Boolean).join(' / ') || '—'}</td>
                    <td className="px-4 py-3"><span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${d.activo ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-700'}`}>{d.activo ? 'Activo' : 'Inactivo'}</span></td>
                    <td className="px-4 py-3 text-right">{d.activo && <button onClick={() => window.confirm(`¿Desactivar ${d.nombre}?`) && eliminarDestMut.mutate(d.id)} className="p-1.5 bg-red-50 text-red-600 rounded-lg hover:bg-red-100"><X size={13}/></button>}</td>
                  </tr>
                ))}
                {destinatarios.length === 0 && <tr><td colSpan={6} className="px-4 py-8 text-center text-sm text-gray-400">No hay destinatarios configurados</td></tr>}
              </tbody>
            </table>
            </div>
          </div>
        </div>
      )}

      {esAdmin && empresaId && (
        <div className="card p-5 space-y-5 border-red-200">
          <div className="flex items-start gap-3">
            <div className="rounded-lg bg-red-50 p-2 text-red-600">
              <Trash2 size={16}/>
            </div>
            <div className="space-y-1">
              <h2 className="text-sm font-semibold text-gray-800">Gobernanza y liberación de BD</h2>
              <p className="text-xs text-gray-500">
                Esta acción elimina oportunidades almacenadas para la empresa seleccionada.
                No borra servicios del catálogo ni destinatarios de notificación.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <p className="text-[11px] uppercase tracking-wide text-gray-500">Empresa</p>
              <p className="mt-1 text-sm font-medium text-gray-900">{empresaActual?.nombre ?? usuario?.empresa_nombre ?? 'Empresa seleccionada'}</p>
            </div>
            <div className="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <p className="text-[11px] uppercase tracking-wide text-gray-500">Proceso</p>
              <p className="mt-1 text-sm font-medium text-gray-900">Eliminar oportunidades filtradas</p>
            </div>
            <div className="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <p className="text-[11px] uppercase tracking-wide text-gray-500">Impacto</p>
              <p className="mt-1 text-sm font-medium text-gray-900">Solo registros de Match Oportunidad</p>
            </div>
          </div>

          <label className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <input
              type="checkbox"
              className="mt-1"
              checked={limpieza.borrar_todo}
              onChange={e => setLimpieza(f => ({ ...f, borrar_todo: e.target.checked }))}
            />
            <span>
              <strong>Borrar todo</strong>
              <span className="block text-xs text-red-700">
                Ignora los filtros y elimina todos los procesos almacenados para la empresa seleccionada.
              </span>
            </span>
          </label>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div>
              <label className="label">Antes de</label>
              <input type="date" className="input" value={limpieza.antes_de} disabled={limpieza.borrar_todo} onChange={e => setLimpieza(f => ({ ...f, antes_de: e.target.value }))}/>
            </div>
            <div>
              <label className="label">Score máximo</label>
              <input type="number" min="0" max="1" step="0.05" className="input" value={limpieza.score_maximo} disabled={limpieza.borrar_todo} onChange={e => setLimpieza(f => ({ ...f, score_maximo: e.target.value }))}/>
            </div>
            <div>
              <label className="label">Servicio contiene</label>
              <input className="input" value={limpieza.servicio} disabled={limpieza.borrar_todo} onChange={e => setLimpieza(f => ({ ...f, servicio: e.target.value }))}/>
            </div>
            <div>
              <label className="label">Departamento</label>
              <select className="input" value={limpieza.departamento} disabled={limpieza.borrar_todo} onChange={e => setLimpieza(f => ({ ...f, departamento: e.target.value }))}>
                <option value="">Todos</option>
                {(preview?.departamentos ?? stats?.departamentos ?? []).map((d: string) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap gap-3">
            <button onClick={() => previewMut.mutate()} className="btn-secondary"><Eye size={15}/>Calcular borrado</button>
            <button
              onClick={() => {
                if (!preview?.total) return
                const mensaje = limpieza.borrar_todo
                  ? `Se eliminarán TODOS los procesos de ${empresaActual?.nombre ?? 'la empresa seleccionada'}. ¿Continuar?`
                  : `Se eliminarán ${preview.total} procesos de ${empresaActual?.nombre ?? 'la empresa seleccionada'}. ¿Continuar?`
                if (window.confirm(mensaje)) liberarMut.mutate()
              }}
              disabled={!preview?.total}
              className="btn-danger"
            >
              <Trash2 size={15}/>
              {limpieza.borrar_todo ? 'Eliminar todo' : 'Eliminar procesos filtrados'}
            </button>
          </div>

          {preview ? (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-red-800">Resultados de la previsualización</p>
                  <p className="text-xs text-red-700">Se eliminarán solo los registros que coincidan con los filtros actuales.</p>
                </div>
                <div className="rounded-lg bg-white px-3 py-2 text-right shadow-sm">
                  <p className="text-[11px] uppercase tracking-wide text-gray-500">Total</p>
                  <p className="text-lg font-semibold text-red-700">{preview.total}</p>
                </div>
              </div>
              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs text-red-700">
                <div className="rounded-md bg-white/70 p-3"><strong>Modo:</strong> {limpieza.borrar_todo ? 'Borrar todo' : 'Borrado filtrado'}</div>
                <div className="rounded-md bg-white/70 p-3"><strong>Antes de:</strong> {limpieza.borrar_todo ? 'No aplica' : (limpieza.antes_de || 'Sin filtro')}</div>
                <div className="rounded-md bg-white/70 p-3"><strong>Score máximo:</strong> {limpieza.borrar_todo ? 'No aplica' : (limpieza.score_maximo || 'Sin filtro')}</div>
              </div>
              {!limpieza.borrar_todo && (
                <div className="mt-3 rounded-md bg-white/70 p-3 text-xs text-red-700">
                  <strong>Departamento:</strong> {limpieza.departamento || 'Todos'}
                </div>
              )}
              <div className="mt-4 space-y-1 text-xs text-red-700">
                {preview.muestras?.map((m: any) => <p key={m.id}>• {m.id_proceso_secop} — {m.entidad_publica} — {m.departamento ?? 'Sin departamento'} — {(m.score_ia * 100).toFixed(1)}%</p>)}
              </div>
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-red-200 bg-red-50/50 p-4 text-xs text-red-700">
              Ejecuta <strong>Calcular borrado</strong> para ver cuántos procesos coinciden con los filtros antes de eliminar.
            </div>
          )}
        </div>
      )}
      </>
      )}
    </div>
  )
}
