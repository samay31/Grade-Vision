# Grade Vision

A faculty-facing result analytics platform with:

- JWT-based login/register
- Drag-and-drop CSV/XLSX upload with preview validation
- Responsive SaaS dashboard with sidebar navigation
- Smart insights stored in UI state and backend history
- Dataset comparison, history, student profile exploration, and settings
- PDF report generation with embedded insights

## Project Structure

- `frontend/` React app
- `backend/` Django + DRF API

## Quick Start

### 1. Start the backend

```powershell
cd backend
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

Backend runs at `http://127.0.0.1:8000`.

### 2. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm.cmd start
```

Frontend runs at `http://localhost:3000`.

## Default Flow

1. Register a faculty account or log in.
2. Open `Upload Results`.
3. Upload a `.csv` or `.xlsx` file.
4. Review the preview table and click `Analyze Data`.
5. Explore the dashboard, analytics, history, reports, and settings.

## Sample File Requirements

Required columns:

- `Roll No`
- `Name`
- one or more subject columns
- `Total`
- `Result`

A sample CSV can be downloaded directly from the upload page.

## Verification

Frontend production build:

```powershell
cd frontend
npm.cmd run build
```

Backend health check:

```powershell
cd backend
.\venv\Scripts\python.exe manage.py check
```
