# AI Mental Health Companion (Python / FastAPI)

This is a learning-focused application that combines:
- Mood check-ins (store daily mood/anxiety/energy + optional note)
- An AI chat experience (supportive, non-therapeutic guidance)
- Simple insights from your recent mood entries
- Safety resources and basic crisis keyword handling

## Important safety note
This app is **not** a medical device and **not** a substitute for professional care.
If you are in immediate danger or considering self-harm, contact your local emergency number.

## Requirements
- Python 3.10+ recommended
- Internet access (only needed if you switch `AI_PROVIDER` to `openai`)

## Setup
From the project folder:
```bash
cd "ai-mental-health-companion"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Set your `JWT_SECRET` and (optionally) an `OPENAI_API_KEY` in `.env`.

## Run
```bash
uvicorn app.main:app --reload --port 8000
```
Open: `http://127.0.0.1:8000`

## AI providers
- `AI_PROVIDER=mock` (default): no external calls; returns safe canned responses.
- `AI_PROVIDER=openai`: uses the OpenAI Chat Completions API via `httpx`.

If you run `openai`, ensure `OPENAI_API_KEY` is set.

## Data
By default the app uses SQLite at `/tmp/app.db`.

On Vercel (serverless), this is the correct writable location.

---
Learning only. For a production app you would add migrations, rate limiting, robust safety evaluation, and privacy controls.

