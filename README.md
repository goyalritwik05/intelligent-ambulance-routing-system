# Intelligent Ambulance Routing System (IARS)

A full-stack emergency-routing project that computes and serves route recommendations for ambulance dispatch using graph-based pathfinding.

## Repository Layout
- `backend/server.py`: FastAPI backend and routing engine
- `backend/requirements.txt`: Python dependencies
- `backend/.env.example`: Backend environment template
- `frontend/`: React + Vite frontend client
- `frontend/.env.example`: Frontend environment template
- `IARS_Technical_Report_L030_L019_L005.pdf`: Technical report

## Tech Stack
- Backend: Python, FastAPI, Socket.IO, Uvicorn
- Frontend: React, Vite
- Networking: REST + realtime updates

## Local Development

### 1) Backend
```bash
cd backend
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

Backend default URL: `http://localhost:4000`

### 2) Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Frontend default URL: `http://localhost:5173`

## Production Readiness Notes
- Do not commit `.env` or runtime-generated folders.
- Set strict CORS origins in production.
- Use a process manager (systemd/pm2/docker) for deployment.
