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

Microphone capture requires localhost or HTTPS. Audio is transcribed on the computer running the backend. With the local installation, recording and supported workshop commands work offline after setup.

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

## Deploy the frontend to Vercel

The Vercel project serves the React interface. It needs a reachable HTTPS FastAPI backend for every workshop operation, including transcription. SQLite and the CPU speech worker run on that persistent backend. [Vercel project configuration](https://vercel.com/docs/project-configuration/vercel-json)

1. Deploy the backend container on a host with persistent storage. Use **build context** `backend/`, **Dockerfile** `backend/Dockerfile` (relative to that context: `Dockerfile`), and **container port** `8000`. Mount a writable disk or Docker volume at `/data`. The image uses `DATABASE_URL=sqlite:////data/workshop.db`. Keep one backend instance per ledger.
2. Give the backend an HTTPS origin. Open `https://YOUR-BACKEND/api/health` and check for `"status": "ok"`. Configure any optional Gemini credentials on this host.
3. In Vercel, import **AbhishekNair050/Karigar-AI**, select **frontend** as the Root Directory and **Vite** as the framework. Set `VITE_BACKEND_ORIGIN` to the backend HTTPS origin, without `/api`. Apply the variable to each environment you use. Deploy. The included configuration runs `npm ci` and `npm run build`, then serves `dist/`.
4. Set `FRONTEND_ORIGINS` on the **backend** to the exact Vercel origin, for example `https://your-workshop.vercel.app`, and restart the backend. Use comma-separated origins for a custom domain or a specific preview deployment. Changing `VITE_BACKEND_ORIGIN` requires a new frontend deployment.
5. Open the Vercel URL, confirm the overview loads, and submit a typed balance or collection query. Then allow microphone access and try a voice command.

This is a single shared workshop without sign-in. For real customer records, restrict access to both the interface and the API through your hosting or network access controls. The allowed-origin setting controls browser access and is separate from authentication.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Microphone unavailable | Use HTTPS or localhost, allow microphone access, and select the intended input device. |
| Wrong transcription language | Select the language you are speaking before pressing the mic. |
| Local model missing | Rerun `.\setup.bat` and restart. On Docker, rebuild the backend image. |
| Hosted UI opens but the workshop does not load | Check the backend health URL, Vercel build-time backend origin, and backend allowed origins. |
| Changes disappear after deployment | Check the backend disk mount and SQLite path. |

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
