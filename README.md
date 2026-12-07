# OFBL AI — Ordnance Factory Badmal AI Platform

**OFBL AI** is a Django REST + Celery + Qdrant RAG + MongoDB + React platform with local WhatsApp simulation support.

---

## 1. Repository Layout

```text
ofbl-ai/
├── docker-compose.yml                  # Local Qdrant (6333) & MongoDB (27017) services
├── CLAUDE.md                           # Architecture & developer notes
├── README.md                           # This setup & usage guide
├── django_project/                     # Outer Django project root (run manage.py & celery here)
│   ├── ofbl_ai/                        # Inner Python project package (settings, urls, wsgi, asgi, celery)
│   ├── accounts/                       # Custom User, Role, UserRole models & Django Admin config
│   ├── api/                            # REST APIs, webhooks, complaints, RAG pipeline & simulator
│   ├── locale/                         # English (en) & Odia (or) .po/.mo translations
│   ├── .env.example                    # Environment variable template (copy to .env)
│   ├── requirements.txt                # Python dependencies
│   └── manage.py
└── ui/web/ofbl-ai/                     # React + Vite + Tailwind frontend dashboard
    ├── .env.example                    # Frontend API URL template
    └── package.json
```

---

## 2. System Prerequisites

Install the following tools on your development machine (Ubuntu/Debian example shown):

```bash
sudo apt update
sudo apt install -y git python3.12 python3.12-venv redis-server tesseract-ocr gettext docker.io docker-compose-v2
```

Also install **Node.js (v20+) and npm** (for example via `nvm`):

```bash
node -v
npm -v
```

Make sure **Docker** and **Redis** are running:

```bash
sudo systemctl enable --now docker
sudo systemctl enable --now redis-server
redis-cli ping   # Should print: PONG
```

*(If your user cannot run `docker` without `sudo`, add yourself to the `docker` group and re-login: `sudo usermod -aG docker $USER`.)*

---

## 3. Fresh Clone & Step-by-Step Setup

### Step 1: Clone the Repository

```bash
git clone git@github.com:sayandeepmaity/ofbl-ai.git
cd ofbl-ai
```

### Step 2: Create & Activate Python Virtual Environment

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r django_project/requirements.txt
```

### Step 3: Configure Backend Environment Variables

Copy the template file and edit it with your credentials:

```bash
cp django_project/.env.example django_project/.env
```

Generate a Django `SECRET_KEY`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Edit `django_project/.env` and set at minimum:
- `SECRET_KEY=` — paste the generated key above (required; Django refuses to boot without it)
- `DEBUG=True` and `ALLOWED_HOSTS=localhost,127.0.0.1`
- `OPENAI_API_KEY=` — your OpenAI API key (used for LLM replies & `text-embedding-3-small` embeddings)
- `MONGO_URI=mongodb://localhost:27017/` and `MONGO_DB_NAME=ofbl_ai`
- `QDRANT_URL=http://localhost:6333` and `QDRANT_COLLECTION_NAME=ofbl_docs`
- `REDIS_CACHE_URL=redis://127.0.0.1:6379/1`, `REDIS_APP_URL=redis://localhost:6379/0`, `CELERY_BROKER_URL=redis://localhost:6379/0`, `CELERY_RESULT_BACKEND=redis://localhost:6379/0`
- `ROUTE_MOBILE_BASE_URL=http://localhost:9999` (uses the built-in local browser WhatsApp simulator)
- **Optional external integrations**:
  - **AWS S3**: Fill `S3_BUCKET_NAME`, `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`. Leave `S3_BUCKET_NAME=` blank during local development to store media files locally in `django_project/media/`.
  - **Google Drive**: Place your service account key at `django_project/gcp.json`, set `GOOGLE_DRIVE_CREDENTIALS_PATH=gcp.json`, and set `GOOGLE_DRIVE_FOLDER_ID=`.

### Step 4: Start Qdrant & MongoDB with Docker Compose

`docker-compose.yml` uses named external volumes (`suniba-ai_qdrant_storage` and `suniba-ai_mongo_data`) to preserve existing data across migrations.

On a **brand-new machine**, create those two Docker volumes once before starting Compose:

```bash
docker volume create suniba-ai_qdrant_storage
docker volume create suniba-ai_mongo_data
docker compose up -d
```

Verify both containers are up:

```bash
docker ps
```

You should see `qdrant` (`0.0.0.0:6333->6333/tcp`) and `mongo` (`0.0.0.0:27017->27017/tcp`).

### Step 5: Initialize Database, Translations, Admin User & Qdrant Collection

All Django commands run from `django_project/` with `venv` activated:

```bash
cd django_project

# 1. Apply all SQLite migrations (creates django_project/db.sqlite3)
python manage.py migrate

# 2. Compile English & Odia locale files (.po -> .mo)
python manage.py compilemessages

# 3. Create your local Django superuser for Admin login
python manage.py createsuperuser

# 4. Create the Qdrant vector collection (default: ofbl_docs, 1536-d Cosine)
python manage.py one_time_setup

# 5. Sanity-check Django configuration
python manage.py check
```

> **Note for React Web Dashboard roles**: `createsuperuser` grants access to Django Admin (`/admin/`). To unlock all tabs in the React Web UI (`Complaints`, `WordCloud`, `AI Chat`, `Statistics`, `User Management`), log into Django Admin (see Section 5.1) and assign the `admin` role to your user under **Accounts → User roles**.

### Step 6: Install Frontend Dependencies

Open a new terminal tab from the repo root:

```bash
cd ui/web/ofbl-ai
cp .env.example .env    # Sets VITE_API_URL=http://localhost:8000/api
npm install
```

---

## 4. Running the Application

You can run the backend services either **from PyCharm** (pre-configured in `.idea/`) or **from terminal tabs**.

### Option A: Running from PyCharm (Top-Right Run Configurations Dropdown)

1. In PyCharm, click **File → Open** and select the `ofbl-ai/` root folder *(close any older `suniba-ai` window if still open)*.
2. Confirm the interpreter in **Settings → Project: ofbl-ai → Python Interpreter** is **`Python 3.12 (ofbl-ai)`** pointing to `ofbl-ai/venv/bin/python3`.
3. Look at the **Run/Debug Configurations** dropdown in the top-right PyCharm toolbar (with the **Run ▶** and **Debug 🐞** buttons beside it). The dropdown lists **5 pre-configured runners** whose working directory is automatically set to `ofbl-ai/django_project`:

| PyCharm Configuration Name | Underlying Command | What It Runs & Shows | Start Order |
|---|---|---|---|
| **`manage`** | `python django_project/manage.py runserver` | Starts the Django REST API + Django Admin server at **`http://localhost:8000`**. Console shows HTTP request logs and correlation IDs. | **1st** |
| **`celery worker`** | `venv/bin/celery -A ofbl_ai worker --loglevel=info --pool=solo` | Starts the Celery worker consuming tasks from Redis (`api.rag_background.tasks.connector` and `chunking_and_embedding`). Console shows task pickup and completion logs. | **2nd** |
| **`celery beat-db-scheduler`** | `venv/bin/celery -A ofbl_ai beat --loglevel=info -S django_celery_beat.schedulers:DatabaseScheduler` | Runs periodic background tasks scheduled inside Django Admin (`Periodic tasks`). | **3rd** *(optional)* |
| **`temp_chat_routemobile_v2`** | `python django_project/api/temp_chat_routemobile_v2.py` | Launches the local Route Mobile WhatsApp web simulator at **`http://localhost:9999`** and auto-opens Chrome so you can test chatbot conversations locally. | **4th** *(when testing chat)* |
| **`temp_routemobile_chat`** | `python django_project/api/temp_chat_routemobile.py` | Interactive **terminal CLI** alternative for sending WhatsApp webhook payloads via console prompts instead of the browser simulator. | *(alternative to v2)* |

**How to start in PyCharm:**
1. Select **`manage`** from the dropdown and click **Run ▶** (keep this tab running).
2. Select **`celery worker`** from the dropdown and click **Run ▶** (opens a second Run tab).
3. *(Optional)* Select **`celery beat-db-scheduler`** and click **Run ▶**.
4. *(For local WhatsApp testing)* Select **`temp_chat_routemobile_v2`** and click **Run ▶** — this opens **`http://localhost:9999`** in your browser.
5. Run the React frontend separately in PyCharm's **Terminal** tool window:
   ```bash
   cd ui/web/ofbl-ai
   npm run dev
   ```

---

### Option B: Running Everything from Terminal Tabs

Ensure `redis-server`, `qdrant`, and `mongo` containers are running (`docker compose up -d`), then launch each process in its own terminal from the repo root:

**Terminal 1 — Django API & Admin Server (`:8000`)**
```bash
cd ofbl-ai/django_project
../venv/bin/python manage.py runserver
```

**Terminal 2 — Celery Worker**
```bash
cd ofbl-ai/django_project
../venv/bin/celery -A ofbl_ai worker --loglevel=info --pool=solo
```

**Terminal 3 — Celery Beat Scheduler *(optional)***
```bash
cd ofbl-ai/django_project
../venv/bin/celery -A ofbl_ai beat --loglevel=info -S django_celery_beat.schedulers:DatabaseScheduler
```

**Terminal 4 — React Web Frontend (`:5173`)**
```bash
cd ofbl-ai/ui/web/ofbl-ai
npm run dev
```

**Terminal 5 — WhatsApp Browser Simulator (`:9999`) *(optional, for local chat testing)***
```bash
cd ofbl-ai/django_project
../venv/bin/python api/temp_chat_routemobile_v2.py
```

---

## 5. Chrome URLs & What Shows What

Once the services above are running, open **Google Chrome** and visit these localhost URLs:

| Service | Chrome URL | What It Visualizes |
|---|---|---|
| **Django Admin** | `http://localhost:8000/admin/` *(or `http://127.0.0.1:8000/admin/`)* | Database records, users/roles, complaints, RAG files, exception logs, user feedback, and Celery schedules |
| **Qdrant Dashboard** | `http://localhost:6333/dashboard` | Vector collections (`ofbl_docs`), stored document chunk points, payloads/metadata, vector dimensions, and similarity search console |
| **Qdrant REST API** | `http://localhost:6333/collections` | Raw JSON status of all Qdrant collections |
| **React Admin Web App** | `http://localhost:5173` | End-user / staff web portal (Complaints, Statistics, WordCloud, AI Chat, User Management) |
| **WhatsApp Simulator** | `http://localhost:9999` | Local browser UI that sends/receives WhatsApp messages against `http://localhost:8000/api/route_mobile/whatsapp/webhook/` |
| **API Health Check** | `http://localhost:8000/api/ping/` | Returns `{"message": "pong"}` when Django is up |

---

### 5.1 Opening & Visualizing Django Admin in Chrome

1. Make sure Django is running (`manage` in PyCharm or `python manage.py runserver`).
2. Open Chrome and navigate to:
   ```text
   http://localhost:8000/admin/
   ```
3. Sign in with the superuser credentials you created in `python manage.py createsuperuser` (for example, your local `admin` account).
4. **What shows what inside Django Admin:**
   - **ACCOUNTS**:
     - **Users** — View/create user accounts (`username`, `phone_number`, `designation`, `is_staff`) and attach **User Roles** directly inline at the bottom of a user's edit page.
     - **Roles** — Lists departmental roles (`is_departmental=True`) and special permission roles (`admin`, `stat_viewer`, `wordcloud_viewer`, `ai_chat_viewer`, `user_management`).
     - **User roles** — Maps users to roles, optionally scoped by `block`, `gp`, or `village`. *(Tip: add an `admin` UserRole for your user here so you can access every section in the React Web UI.)*
   - **API**:
     - **Complaints** — Lists registered complaints (`complaint_number`, citizen `name`, `user_phone_number`, `department`, `created_at`) plus attached media thumbnails/files inline.
     - **Complaint audit logs** — Read-only changelog showing field updates (`old_value` → `new_value`, `changed_by`, `changed_at`).
     - **Rag input files** — Every document tracked by the Google Drive / S3 RAG pipeline (`name`, S3 `file`, processing `status` such as `INDEXING_COMPLETED`, and `client_file_id`).
     - **Exception logs** — Captured runtime tracebacks and `extra_data` from failed views or Celery tasks.
     - **User feedbacks** — WhatsApp bot helpfulness feedback ratings (`helpfulness`, `response_raw`, `language_code`).
   - **PERIODIC TASKS (`django_celery_beat`)**:
     - **Periodic tasks / Interval schedules / Crontab schedules** — Create or toggle scheduled jobs (such as `api.rag_background.tasks.connector` and `api.rag_background.tasks.chunking_and_embedding`) used by `celery beat-db-scheduler`.

---

### 5.2 Opening & Visualizing Qdrant in Chrome

1. Ensure the `qdrant` container is running (`docker compose up -d`).
2. Open Chrome and navigate to:
   ```text
   http://localhost:6333/dashboard
   ```
3. **What shows what inside the Qdrant Dashboard:**
   - **Collections** (left sidebar) → Click **`ofbl_docs`**:
     - **Points tab**: Displays indexed document chunks (point IDs alongside JSON **payload** metadata such as document name, source metadata, and chunk text, once documents have been indexed).
     - **Info / Cluster tab**: Shows point count, indexing status (`green`), and vector configuration (**Size: `1536`**, **Distance: `Cosine`**).
   - **Console tab** (left sidebar): Lets you run Qdrant HTTP/JSON API calls directly in Chrome (for example `GET collections` or `GET collections/ofbl_docs`).
   - **Raw JSON check** in Chrome:
     - `http://localhost:6333/collections` → lists `ofbl_docs`
     - `http://localhost:6333/collections/ofbl_docs` → shows collection status and vector count (`points_count`)

---

### 5.3 Opening & Visualizing the React Web Dashboard in Chrome

1. Start both **Django** (`:8000`) and **Vite frontend** (`npm run dev` on `:5173`).
2. Open Chrome and go to:
   ```text
   http://localhost:5173
   ```
3. Log in on `/login` using a Django user that has an assigned `UserRole` (e.g., `admin`).
4. **Pages & what shows what:**
   - `/complaints` — Searchable/filterable complaint table (by status, department, locality)
   - `/complaints/<id>` — Full complaint details, notes editor, status/department updates, Janasunani token dialog, attached image gallery, and audit history
   - `/wordcloud` — Generates word clouds from grievance data *(requires `admin` or `wordcloud_viewer` role)*
   - `/ai-chat` — Web AI chat test view *(requires `admin` or `ai_chat_viewer` role)*
   - `/statistics` — Conversation, unique user, and message summary charts *(requires `admin` or `stat_viewer` role)*
   - `/users` — User and role management portal *(requires `admin` or `user_management` role)*

---

### 5.4 Opening & Using the WhatsApp Browser Simulator in Chrome

1. Confirm `django_project/.env` has:
   ```env
   ROUTE_MOBILE_BASE_URL=http://localhost:9999
   WHATSAPP_ENABLE_SENDING_MESSAGES=True
   ```
2. Start **`manage`** (`:8000`), **`celery worker`**, and **`temp_chat_routemobile_v2`** (`:9999`).
3. If Chrome did not open automatically, navigate to:
   ```text
   http://localhost:9999
   ```
4. Enter a test phone number and send messages like `Hii` or `restart` — the simulator posts webhooks to Django (`http://localhost:8000/api/route_mobile/whatsapp/webhook/`) and renders the bot's multilingual replies and interactive options inside Chrome.

---

### 5.5 Inspecting MongoDB & Redis from Terminal *(Optional)*

```bash
# Inspect MongoDB collections & cached/conversation docs in database "ofbl_ai"
docker exec -it mongo mongosh ofbl_ai --eval "db.getCollectionNames()"

# Inspect Redis status and keys
redis-cli ping
redis-cli keys "*"
```

---

## 6. Useful Verification & Troubleshooting Commands

```bash
# Verify Django system checks & pending migrations
cd ofbl-ai/django_project
../venv/bin/python manage.py check
../venv/bin/python manage.py migrate --check
../venv/bin/python manage.py showmigrations

# Check API health endpoint from terminal
curl http://localhost:8000/api/ping/

# Production build check for React frontend
cd ../ui/web/ofbl-ai
npm run build
```

**Common Issues & Fixes:**
- **`ImproperlyConfigured: Set the SECRET_KEY environment variable`**: Ensure `django_project/.env` exists (`cp django_project/.env.example django_project/.env`) and has a non-empty `SECRET_KEY`.
- **`external volume "suniba-ai_qdrant_storage" not found` during `docker compose up -d`**: Run `docker volume create suniba-ai_qdrant_storage && docker volume create suniba-ai_mongo_data` once on a fresh machine, then run `docker compose up -d`.
- **`401 invalid_api_key` during chat or RAG embedding**: Set a valid `OPENAI_API_KEY` in `django_project/.env` and restart both `manage` and `celery worker`.
- **Blank React dashboard tabs after logging in**: Assign the `admin` role to your user in Django Admin under **Accounts → User roles**.
- **PyCharm shows "Invalid Python SDK"**: Open **Settings → Project: ofbl-ai → Python Interpreter** and point `Python 3.12 (ofbl-ai)` to `ofbl-ai/venv/bin/python3`.
