# Amzur AI Chatbot

A full-stack employee chatbot with:

- Frontend: React + TypeScript (Vite)
- Backend: FastAPI + LangChain + PostgreSQL
- LLM routing: Amzur LiteLLM proxy (`litellm.amzur.com`)
- Authentication: Employee email/password (`@amzur.com`) with JWT in `httpOnly` cookie
- Persistent chat storage in PostgreSQL

## Why not direct Gemini API key?

Based on your provided instructions, this implementation does **not** call Gemini directly. All LLM requests are routed through LiteLLM at `LITELLM_PROXY_URL`.

## Project Structure

- `backend/`: FastAPI app and LangChain service
- `frontend/`: React chat UI

## Backend Setup

1. Open terminal in `backend/`
2. Create env file from example
3. Install dependencies
4. Run server

```powershell
cd backend
copy .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Backend health check: `http://localhost:8000/health`

## Frontend Setup

1. Open terminal in `frontend/`
2. Install packages
3. Start dev server

```powershell
cd frontend
npm install
npm run dev
```

Frontend URL: `http://localhost:5173`

## PostgreSQL Setup

Create a PostgreSQL database and update `DATABASE_URL` in `backend/.env`.

Example:

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/amzur_ai_chat
```

## Authentication Flow

- Register endpoint only allows `@amzur.com` emails
- Login sets JWT in `httpOnly` cookie
- Frontend loads previous chat history for the logged-in employee

## API Endpoints

- `POST /api/chat`
- `GET /api/chat/history`
- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`

Request body:

```json
{
  "message": "Explain LangChain in one paragraph"
}
```

Response:

```json
{
  "reply": "...model output..."
}
```

## Notes

- Every AI call passes user attribution (`user_email`) and metadata.
- LangChain uses LCEL (`prompt | llm | parser`).
- If LiteLLM is unreachable, ensure Amzur VPN is connected.
- On startup, backend creates required tables (`users`, `chat_messages`) if missing.
