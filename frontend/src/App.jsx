import { Routes, Route, Navigate } from 'react-router-dom'
import LandingPage from './pages/LandingPage.jsx'
import CitizenPortal from './pages/CitizenPortal.jsx'
import CommandDashboard from './pages/CommandDashboard.jsx'
import LoginPage from './pages/LoginPage.jsx'
import VolunteerRegistration from './pages/VolunteerRegistration.jsx'
import VolunteerDashboard from './pages/VolunteerDashboard.jsx'
import DisasterRiskLab from './pages/DisasterRiskLab.jsx'
import DigitalTwinLab from './pages/DigitalTwinLab.jsx'
import ResourceOptimizationLab from './pages/ResourceOptimizationLab.jsx'
import SatelliteAnalysisLab from './pages/SatelliteAnalysisLab.jsx'
import ExplainabilityLab from './pages/ExplainabilityLab.jsx'
import AnalyticsDashboard from './pages/AnalyticsDashboard.jsx'
import GeospatialLab from './pages/GeospatialLab.jsx'
import MLIntelligenceLab from './pages/MLIntelligenceLab.jsx'
import CoordinationCenter from './pages/CoordinationCenter.jsx'
import ProtectedRoute from './components/ProtectedRoute.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/report" element={<CitizenPortal />} />
      <Route path="/risk-lab" element={<DisasterRiskLab />} />
      <Route path="/digital-twin" element={<DigitalTwinLab />} />
      <Route path="/resource-optimizer" element={<ResourceOptimizationLab />} />
      <Route path="/satellite-lab" element={<SatelliteAnalysisLab />} />
      <Route path="/explainability" element={<ExplainabilityLab />} />
      <Route path="/analytics" element={<AnalyticsDashboard />} />
      <Route path="/geospatial" element={<GeospatialLab />} />
      <Route path="/ml-lab" element={<MLIntelligenceLab />} />
      <Route
        path="/coordination"
        element={
          <ProtectedRoute>
            <CoordinationCenter />
          </ProtectedRoute>
        }
      />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/volunteer/register" element={<VolunteerRegistration />} />
      <Route
        path="/volunteer/dashboard"
        element={
          <ProtectedRoute>
            <VolunteerDashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <CommandDashboard />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
