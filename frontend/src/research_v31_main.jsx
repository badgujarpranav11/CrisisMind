import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import NandedResearchDashboardV31 from './pages/NandedResearchDashboardV31.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <NandedResearchDashboardV31 />
  </StrictMode>
)
