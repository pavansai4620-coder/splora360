# Hosting Splora360 on Vercel + Render + Neon Postgres (100% Free, No Domain Required)

Follow these 4 steps to get your permanent free HTTPS URLs (`*.vercel.app` + `*.onrender.com`):

---

## Step 1: Create a Free Database on Neon
1. Sign up at [neon.tech](https://neon.tech) (no credit card required).
2. Create a new project (e.g., `splora360`).
3. Copy your **Connection String** (looks like `postgresql://user:pass@ep-xxxx.aws.neon.tech/neondb?sslmode=require`).
   - Splora360 automatically converts `postgres://` and `postgresql://` into `postgresql+psycopg://` for SQLAlchemy & Alembic.

---

## Step 2: Push Code to GitHub
From `c:\Users\Hp\Downloads\Splora360`:
```powershell
git init
git add .
git commit -m "Initial Splora360 release"
```
Create a new GitHub repository and push:
```powershell
git remote add origin https://github.com/<your-username>/splora360.git
git branch -M main
git push -u origin main
```

---

## Step 3: Deploy Backend on Render
1. Sign in at [render.com](https://render.com) with GitHub.
2. Click **New +** -> **Blueprint** (or **Web Service**) and select your `splora360` repo.
   - If using **Blueprint**, Render reads `render.yaml` automatically!
   - If creating a **Web Service** manually:
     - **Root Directory:** `backend`
     - **Runtime:** Python 3
     - **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
     - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Set Environment Variables on Render:
   - `DATABASE_URL` = your Neon connection string from Step 1
   - `SECRET_KEY` = any long random string (Render Blueprint auto-generates this)
   - `CORS_ORIGINS` = `http://localhost:5173` (you will update this with your Vercel URL right after Step 4)
4. Wait ~2 minutes for Render to build and deploy. Copy your backend URL, e.g.:
   `https://splora360-backend.onrender.com`
   Verify `https://splora360-backend.onrender.com/health` returns `{"status":"ok","service":"Splora360"}`.

---

## Step 4: Deploy Frontend on Vercel
1. Sign in at [vercel.com](https://vercel.com) with GitHub.
2. Click **Add New...** -> **Project** and import your `splora360` repo.
3. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Vite (auto-detected)
   - **Environment Variable:**
     - `VITE_API_BASE_URL` = `https://splora360-backend.onrender.com/api/v1` *(use your exact Render URL + `/api/v1`)*
4. Click **Deploy**. Vercel builds `dist/` and assigns a permanent free URL like `https://splora360.vercel.app`.
5. **Important final step:** Go back to **Render -> Environment -> `CORS_ORIGINS`** and set it to your exact Vercel URL:
   ```
   https://splora360.vercel.app
   ```
   Save & redeploy (Render restarts in seconds).

---

## Important Notes for Free Cloud Hosting
- **Render Cold Start:** Render's free tier spins down after 15 minutes of inactivity; the first request after idle takes ~30–50s to wake up.
- **Crawler Engine:** Use **HTTPX + BeautifulSoup** or **Scrapy** on Render's 512 MB free tier (`Playwright` Chromium requires a paid/larger RAM instance).
- **Local AI (Ollama):** Ollama runs on your local GPU/CPU, so it is optional and disabled on Render unless you point `OLLAMA_BASE_URL` in Admin Settings to a reachable Ollama endpoint.
