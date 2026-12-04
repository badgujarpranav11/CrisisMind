# CrisisMind 3.0 — AI-Assisted Disaster Decision Support

CrisisMind 3.0 is an academic and research prototype that demonstrates how AI, geospatial analysis, risk scoring, voice interfaces and simulation can support disaster-reporting and emergency coordination workflows.

The project focuses primarily on flood-related reporting and decision-support scenarios. Other disaster categories and modules are prototype capabilities and are not equally validated.

## Project Architecture

```text
Citizen Portal
     |
     | Text, location, optional image and voice report
     v
React Frontend
     |
     | REST API / WebSocket
     v
FastAPI Backend
     |
     +-- Incident analysis and risk scoring
     +-- AI-assisted report extraction
     +-- Geospatial analysis and clustering
     +-- Weather context
     +-- Voice report processing
     +-- Resource optimization simulation
     +-- Digital Twin simulation
     |
     v
Command Dashboard
     |
     +-- Incident monitoring
     +-- Report review
     +-- Risk visualization
     +-- Decision-support insights
     +-- Simulation and analytics
```

## Main Features

### 1. Citizen Reporting
- Text-based incident reporting.
- Location-assisted reporting.
- Optional image-based report analysis.
- Voice-assisted reporting.
- Report review and confirmation workflows.

### 2. AI-Assisted Analysis
- Gemini-assisted text and image extraction.
- Explainable incident risk scoring.
- Structured report extraction.
- Fallback processing when external AI services are unavailable.

### 3. Geospatial Intelligence
- Map-based incident visualization.
- Location-based clustering.
- Duplicate incident detection.
- Geographic privacy protections.

### 4. Voice Assistance
- Hindi, Marathi and English language support.
- Speech-based incident reporting.
- Review before report submission.
- Read-only administrative voice assistance for supported queries.

### 5. Digital Twin and Simulation
- Simplified cellular-automata flood simulation.
- Scenario comparison.
- Hypothetical risk visualization.
- Resource optimization experiments.

### 6. Offline and Low-Bandwidth Support
- Local report queue using IndexedDB.
- Retry and synchronization mechanisms.
- Image compression for lower-bandwidth connections.
- Best-effort offline operation.

### 7. Security and Privacy
- Authentication and authorization.
- API rate limiting.
- Input validation.
- Privacy-aware location handling.
- Idempotency protections.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI | Google Gemini API |
| Mapping | Leaflet and OpenStreetMap |
| Voice | Browser speech capabilities and AI-assisted extraction |
| Testing | Pytest, Oxlint, Node.js tests |
| Simulation | Python-based simplified simulation models |

## Requirements

- Windows, Linux or macOS.
- Python 3.11 or compatible supported version.
- Node.js and npm.
- Git.
- Optional Gemini API key for AI-assisted functionality.

## Installation

### 1. Clone the repository

```bash
git clone -b feature/crisismind-v2 https://github.com/badgujarpranav11/CrisisMind.git
cd CrisisMind
```

### 2. Install backend dependencies

Windows PowerShell:

```powershell
python -m venv backend/venv
backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 3. Install frontend dependencies

```powershell
cd frontend
npm ci
cd ..
```

### 4. Configure environment variables

Copy the example files:

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env
```

Add your own credentials only when required. Never commit actual API keys, passwords or private service-account credentials.

### 5. Start the application

From the project root:

```powershell
backend\venv\Scripts\python.exe run_all.py
```

The unified runner starts the backend and frontend.

Local development addresses:

- Frontend: http://localhost:5173
- Backend API: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs

Press Ctrl+C in the runner terminal to stop the services.

## Testing

Backend:

```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests -q
```

Frontend lint:

```powershell
cd frontend
npm.cmd run lint
```

Frontend production build:

```powershell
npm.cmd run build
```

Test results can change as the project evolves. Refer to the latest testing reports in the repository rather than treating historical counts as permanent.

## Documentation

The repository includes project documentation covering:

- Technical architecture.
- API documentation.
- Database design.
- AI/ML methodology.
- Security and privacy.
- Testing and verification.
- Demonstration instructions.
- Presentation and viva preparation.

## Important Limitations

CrisisMind 3.0 is an academic and technical research prototype.

- It is not a certified emergency response or dispatch platform.
- It does not contact official emergency services such as India's 112.
- Simulation outputs are hypothetical and should not be interpreted as verified real-world predictions.
- The Digital Twin uses a simplified cellular-automata model, not a validated hydrodynamic model.
- ML benchmarking uses synthetic data and does not establish real-world predictive accuracy.
- Weather and map information may be incomplete or unavailable.
- Offline synchronization is best-effort.
- Resource recommendations are decision-support simulations, not confirmed rescue assignments.
- Human review is required before acting on system-generated information.

For real emergencies in India, contact the official emergency number 112.

## Project Status

CrisisMind 3.0 is developed as an academic prototype for demonstrating AI-assisted disaster reporting, analysis, visualization and decision-support workflows.

Contributions, testing feedback and suggestions are welcome.
