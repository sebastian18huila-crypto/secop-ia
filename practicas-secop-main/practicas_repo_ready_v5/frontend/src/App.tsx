import { Suspense, lazy, useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { authApi } from './api'
import { Spinner } from './components/Spinner'
import ProtectedRoute from './components/ProtectedRoute'
import Layout from './components/Layout'
import { useAuthStore } from './store/authStore'
import { useBrandingStore } from './store/brandingStore'
import { useEmpresaStore } from './store/empresaStore'

const Login = lazy(() => import('./pages/Login'))
const Register = lazy(() => import('./pages/Register'))
const ForgotPassword = lazy(() => import('./pages/ForgotPassword'))
const ResetPassword = lazy(() => import('./pages/ResetPassword'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Buscar = lazy(() => import('./pages/Buscar'))
const Servicios = lazy(() => import('./pages/Servicios'))
const Configuracion = lazy(() => import('./pages/Configuracion'))
const Usuarios = lazy(() => import('./pages/Usuarios'))
const Auditoria = lazy(() => import('./pages/Auditoria'))
const Empresas = lazy(() => import('./pages/Empresas'))

function BrandingLoader() {
  const { setBranding } = useBrandingStore()
  const usuario = useAuthStore(s => s.usuario)
  const selectedEmpresaId = useEmpresaStore(s => s.selectedEmpresaId)

  useEffect(() => {
    const empresaId = usuario?.rol === 'SUPERADMIN' ? selectedEmpresaId : usuario?.empresa_id
    authApi.getBranding(empresaId).then(setBranding).catch(() => {})
  }, [usuario?.empresa_id, usuario?.rol, selectedEmpresaId, setBranding])

  return null
}

function RouteFallback() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <Spinner size="md" text="Cargando modulo..." />
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <BrandingLoader />
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password/:token" element={<ResetPassword />} />

          <Route path="/dashboard" element={
            <ProtectedRoute>
              <Layout><Dashboard /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/buscar" element={
            <ProtectedRoute>
              <Layout><Buscar /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/servicios" element={
            <ProtectedRoute>
              <Layout><Servicios /></Layout>
            </ProtectedRoute>
          } />

          <Route path="/empresas" element={
            <ProtectedRoute roles={['SUPERADMIN']}>
              <Layout><Empresas /></Layout>
            </ProtectedRoute>
          } />

          <Route path="/usuarios" element={
            <ProtectedRoute roles={['SUPERADMIN', 'ADMIN']}>
              <Layout><Usuarios /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/configuracion" element={
            <ProtectedRoute roles={['SUPERADMIN', 'ADMIN']}>
              <Layout><Configuracion /></Layout>
            </ProtectedRoute>
          } />
          <Route path="/auditoria" element={
            <ProtectedRoute roles={['SUPERADMIN', 'ADMIN']}>
              <Layout><Auditoria /></Layout>
            </ProtectedRoute>
          } />

          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
