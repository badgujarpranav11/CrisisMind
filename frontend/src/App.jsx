import { lazy, Suspense } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import LandingPage from './pages/LandingPage.jsx'
import CitizenPortal from './pages/CitizenPortal.jsx'
import LoginPage from './pages/LoginPage.jsx'
import ProtectedRoute from './components/ProtectedRoute.jsx'

// Lazy-loaded code-split routes (Phase 7 Frontend Performance Optimization)
const CommandDashboard = lazy(() => import('./pages/CommandDashboard.jsx'))
const VolunteerRegistration = lazy(() => import('./pages/VolunteerRegistration.jsx'))
const VolunteerDashboard = lazy(() => import('./pages/VolunteerDashboard.jsx'))
const DisasterRiskLab = lazy(() => import('./pages/DisasterRiskLab.jsx'))
const DigitalTwinLab = lazy(() => import('./pages/DigitalTwinLab.jsx'))
const ResourceOptimizationLab = lazy(() => import('./pages/ResourceOptimizationLab.jsx'))
const SatelliteAnalysisLab = lazy(() => import('./pages/SatelliteAnalysisLab.jsx'))
const ExplainabilityLab = lazy(() => import('./pages/ExplainabilityLab.jsx'))
const AnalyticsDashboard = lazy(() => import('./pages/AnalyticsDashboard.jsx'))
const GeospatialLab = lazy(() => import('./pages/GeospatialLab.jsx'))
const MLIntelligenceLab = lazy(() => import('./pages/MLIntelligenceLab.jsx'))
const CoordinationCenter = lazy(() => import('./pages/CoordinationCenter.jsx'))
const MonitoringDashboard = lazy(() => import('./pages/MonitoringDashboard.jsx'))

function PageFallback() {
  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#0b0f19',
        color: '#38bdf8',
        fontFamily: 'sans-serif',
        gap: '1rem',
      }}
    >
      <div
        style={{
          width: '36px',
          height: '36px',
          border: '3px solid rgba(56, 189, 248, 0.2)',
          borderTopColor: '#38bdf8',
          borderRadius: '50%',
          animation: 'spin 1s linear infinite',
        }}
      />
      <span style={{ fontSize: '0.875rem', fontWeight: 600, letterSpacing: '0.05em' }}>
        LOADING CRISISMIND MODULE...
      </span>
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<PageFallback />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/report" element={<CitizenPortal />} />
        <Route
          path="/risk-lab"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <DisasterRiskLab />
            </ProtectedRoute>
          }
        />
        <Route
          path="/digital-twin"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <DigitalTwinLab />
            </ProtectedRoute>
          }
        />
        <Route
          path="/resource-optimizer"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <ResourceOptimizationLab />
            </ProtectedRoute>
          }
        />
        <Route
          path="/satellite-lab"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <SatelliteAnalysisLab />
            </ProtectedRoute>
          }
        />
        <Route
          path="/explainability"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <ExplainabilityLab />
            </ProtectedRoute>
          }
        />
        <Route
          path="/analytics"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <AnalyticsDashboard />
            </ProtectedRoute>
          }
        />
        <Route path="/geospatial" element={<GeospatialLab />} />
        <Route path="/ml-lab" element={<MLIntelligenceLab />} />
        <Route
          path="/coordination"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <CoordinationCenter />
            </ProtectedRoute>
          }
        />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/volunteer/register" element={<VolunteerRegistration />} />
        <Route
          path="/volunteer/dashboard"
          element={
            <ProtectedRoute allowedRoles={['volunteer', 'responder', 'admin']}>
              <VolunteerDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute allowedRoles={['responder', 'admin']}>
              <CommandDashboard />
            </ProtectedRoute>
          }
        />
        <Route path="/monitoring" element={<MonitoringDashboard />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
