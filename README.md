# KarigarAI

KarigarAI is a voice-operated repair ledger for a two-wheeler workshop. A mechanic can dictate a repair, correct a price, record a payment, update stock, or ask what a customer owes. The app reads back proposed changes and saves them after confirmation.

## Run on Windows

Install Python 3.11 and Node.js 22 with npm on PATH. Open PowerShell and run:

```powershell
git clone https://github.com/AbhishekNair050/Karigar-AI.git
cd Karigar-AI
.\setup.bat
.\start.bat
```

Setup installs the dependencies, downloads the multilingual Whisper base model and builds the interface. Internet access is required for setup. Start opens the workshop in your browser at [localhost:8000](http://localhost:8000). Keep the terminal open. Use Ctrl+C to stop the server. On subsequent launches, run `.\start.bat`. After pulling source changes, rerun setup and restart.

A fresh installation starts with an empty job ledger and zero on-hand quantities for the stock catalog. Open **Settings** to name the workshop. On Windows the ledger, drafts, and payment history live in `data/workshop.db`. To back up a local installation, stop the server and copy the data directory.

## Operate the workshop

1. Select **English**, **हिन्दी**, or **मराठी** before recording. The selection guides speech recognition and spoken replies.
2. Open **Voice Assistant**, press the microphone, and allow microphone access. Wait for **Listening** and speak. Pause or tap again to finish. Use the text box to enter the same commands by keyboard.
3. For a repair, give the customer, vehicle, work, parts price, labour charge, and delivery date. For example: “Sharma's Activa brake pad replacement, parts 450 and labour 200, tomorrow evening.”
4. Review the draft and total. Answer any missing-field question or say “Labour 250” to correct the draft. Say “Yes, save” to commit it or “Cancel” to discard it.
5. To record a receipt, say “Sharma paid 400 cash.” Check the customer, amount, method, and remaining balance, then confirm. “Sharma ji ke kitne paise baaki hain?” reads the balance back.

| To do this | Use this command or screen |
| --- | --- |
| Find a vehicle or see its bill | **Repair Jobs** → select the job |
| Set an opening stock count | “4 brake pad left”, then confirm |
| Deduct stock | “2 brake pad used”, then confirm |
| Check collections | “Aaj kitna collection hua?” or open **Payments** |
| Review recent changes | **Activity History** |
| Continue speaking after each reply | Enable **Hands-free mode** and **Spoken responses** |

Microphone capture requires localhost or HTTPS. On Windows and Docker, audio is transcribed on the computer running the backend. With the local installation, recording and supported workshop commands work offline after setup.

## Optional Gemini interpretation

The standard commands work without a key. To use Gemini for unfamiliar wording, copy `.env.example` to `.env` in the repository root if you do not already have one. Set these values and restart the backend:

```dotenv
AI_PROVIDER=gemini
GEMINI_MODEL=gemini-flash-latest
GEMINI_API_KEY=your-server-side-key
```

Gemini can receive transcript text for interpretation. Whisper handles audio, and the backend validates amounts and writes confirmed changes. Keep credentials in the backend environment.

## Run with Docker

From the repository root, run `docker compose up --build` and open [localhost:8080](http://localhost:8080). The backend image includes the speech model. The named volume `workshop-data` stores the ledger across container restarts. Run `docker compose down` to stop.

## Deploy as one Vercel project

1. In Vercel, import **AbhishekNair050/Karigar-AI** as one project. Choose **Other** for the framework, **repository root (`.`)** for Root Directory, and leave build settings on their defaults. If you already created a frontend-only project, change its Root Directory to the repository root and remove its Vite preset and build overrides.
2. In the project dashboard, open **Storage → Create or connect database**, select **Neon Postgres**, and connect it to this project. Check that Vercel has a server-side `DATABASE_URL` or `POSTGRES_URL` for Production. An existing Postgres connection string with TLS also works. Use a separate database or branch for preview deployments if you want previews to have their own ledger.
3. Optionally set `AI_PROVIDER=gemini`, `GEMINI_MODEL=gemini-flash-latest`, and `GEMINI_API_KEY` under **Settings → Environment Variables**. The keyless parser works without these. Keep the database URL and API key server-side.
4. **Deploy** (or redeploy after connecting storage). Visit `/api/health` on your production domain and check for `"status":"ok"`. Open the homepage, send a typed command, select a language, and try the microphone.

The root configuration builds React and routes requests under `/api/` to FastAPI on the same domain. Tables and the stock catalog are created on the first API request. New hosted workshops start empty. The Windows SQLite ledger remains on your machine.

Hosted voice uses a multilingual Whisper Tiny model in a browser worker. First use downloads the speech runtime and weights from jsDelivr and Hugging Face; keep the tab open while **Loading voice model** is shown. Subsequent recordings reuse the model while the tab is open and can reuse downloaded files from browser cache. Audio stays in the browser. The transcript goes to the workshop API. Windows and Docker installations continue to use the local Whisper base worker.

This is a shared workshop without application sign-in. Restrict deployment access before entering real customer records.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Microphone unavailable | Use HTTPS or localhost, allow microphone access, and select the intended input device. |
| Wrong transcription language | Select the language you are speaking before pressing the mic. |
| Local model missing | Rerun `.\setup.bat` and restart. On Docker, rebuild the backend image. |
| Hosted UI opens but the workshop does not load | Open /api/health, verify that the project root is the repository root and that Postgres is connected, and redeploy after changing environment variables. |
| Changes disappear after deployment | Check the Postgres database and environment on Vercel, or the disk mount and SQLite path on Docker. |

## Development checks

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd run build
Pop-Location
```

With the local app running, `backend\.venv\Scripts\python.exe scripts\smoke.py http://127.0.0.1:8000` checks the interface, API health, and ledger summary.

