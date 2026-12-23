# Hotel AI Receptionist (demo)

Needs Python 3.11+, Node 20+, Docker, ngrok, plus Retell and OpenRouter API keys.

Flow: browser ⇄ Retell (voice) ⇄ Django websocket ⇄ OpenRouter → PostgreSQL → admin page.

## Run
1. Database: `docker compose up -d`
2. Backend:

       cd backend
       python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
       pip install -r requirements.txt
       cp .env.example .env        # fill in the values
       python manage.py makemigrations hotel
       python manage.py migrate
       python manage.py runserver 8000

3. Tunnel (so Retell can reach you): `ngrok http 8000`
4. Retell dashboard: create a voice agent with **Custom LLM** and set the URL to
   `wss://YOUR-NGROK-HOST/llm-websocket/YOUR_LLM_SECRET`
   (Retell adds the call ID). Copy the agent ID into `.env`, then restart Django.
5. Frontend: `cd frontend && npm install && npm run dev`
   - Guest: http://localhost:5173
   - Admin: http://localhost:5173/admin

## Try it
"How much is the Sea View Suite? Book it from 10 to 12 January for two."

## Before real use
Set DEBUG off and restrict ALLOWED_HOSTS; add staff logins, rate limiting on
/api/web-call, room availability checks, and SMS/email after approval.
