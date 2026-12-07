# OFBL AI — Knowledge Guide, RAG Deep Dive & Architecture Handbook

> **Purpose of this document**: Explain **what** OFBL AI is built for, **why** Retrieval-Augmented Generation (RAG) works differently from standard ChatGPT, and **how every single technical component flows together** — explained in plain English alongside exact implementation details, architecture diagrams, sequence flows, and a mindmap so anyone on the team can learn and teach this system.

---

## 1. What Is This Project For?

**OFBL AI** (built on a dual-mode WhatsApp-first AI & Grievance Platform) is an automated assistant and staff management system supporting two core workflows:

1. **Information System (RAG Q&A over Official Documents)**  
   Users ask questions (in English or Odia) via WhatsApp or the web simulator. Instead of guessing from internet training data, the system searches **official PDF documents and circulars** synced from Google Drive into a vector database (Qdrant) and gives concise, grounded answers — plus source citations and optional feedback collection.

2. **Grievance / Complaint Registration & Operations Portal**  
   Users can switch to grievance mode via a guided menu, enter locality, description, and photo evidence, receive a tracking complaint number, and have complaints automatically classified by department for staff to review in the React Admin Dashboard (`ui/web/ofbl-ai`) and Django Admin (`django_project/accounts`, `django_project/api`).

---

## 2. Why RAG Is Used & How It Differs from Normal ChatGPT

### The Layman Analogy: Closed-Book Exam vs. Open-Book Exam
- **Normal ChatGPT** is like a student taking a **closed-book exam**. It can only answer from whatever it memorized during training months or years ago. If you ask about *your organization's latest circular from last Tuesday*, it either says *"I don't know"* or confidently **hallucinates (makes up)** an answer.
- **RAG (Retrieval-Augmented Generation)** gives that same smart LLM an **open-book exam with your private binder of official PDFs**. Before answering, the software flips directly to the most relevant 2–3 pages in your documents, hands those exact paragraphs to the LLM, and tells it: *"Read these facts and answer the user's question concisely."*

### Normal ChatGPT vs. OFBL AI (RAG)

| Dimension | Normal ChatGPT (Standalone LLM) | OFBL AI (RAG Architecture) |
|---|---|---|
| **Knowledge Source** | General public internet pre-training (frozen cutoff date) | **Your own live PDFs** synced from Google Drive → S3 → Qdrant |
| **Private / Local Policies** | Does not know internal rules, fees, local offices, or latest PDFs | Reads your exact PDFs + curated system facts before replying |
| **Freshness** | Requires expensive model fine-tuning or waits for vendor updates | Update or delete a file in Google Drive → Qdrant updates automatically |
| **Hallucination Risk** | High when asked specific institutional/domain questions | Low: answers are grounded in retrieved chunks filtered by cosine similarity (`score_threshold = 0.6`) |
| **Traceability** | Cannot prove which internal document an answer came from | Tracks `source_file_path`, database `RAGInputFile.id`, and clickable presigned S3 document links |
| **Languages** | Responds in mixed/uncontrolled styles unless engineered | Supports English (`en`) and Odia (`or`) end-to-end with controlled translation |

---

## 3. Visual Knowledge Map & High-Level Architecture

### Project Mindmap

```mermaid
mindmap
  root((OFBL AI Platform))
    Channels
      WhatsApp via Route Mobile / Twilio
      Local Browser Simulator :9999
      React + Vite Admin Portal :5173
      Django Admin :8000/admin
    Phase 1: Data Indexing
      Google Drive Connector
      AWS S3 Document Vault
      PyMuPDF + Tesseract OCR
      fast_langdetect + OpenAI Translate
      RecursiveCharacterTextSplitter 1000/100
      OpenAI Embeddings text-embedding-3-small
      Qdrant Vector Store ofbl_docs
    Phase 2: Runtime Q&A
      Redis Lock & Session History
      Rule-Based Language & Menu Router
      GPT-4o Query Rewriter + Folder Picker
      Hybrid Qdrant Search Keywords + Vectors
      Neighbor Chunk Expansion +-1
      GPT-4o Grounded Answer Generation
      Google Cloud Translate Back to Odia
    Core Infrastructure
      SQLite Operational DB
      Redis Broker, Cache, Locks, Short URLs
      MongoDB Embedding/OCR/Translation Cache & Chat Logs
      Celery Worker & Beat Scheduler
```

### Complete System Flow (Phase 1 + Phase 2 Together)

```mermaid
flowchart TB
    subgraph P1["Phase 1: Offline Data Indexing (Background via Celery)"]
        GD["Google Drive Folder<br/>(Authoring Source)"] -->|1. Poll & compare modifiedTime| CON["Celery connector Task<br/>(google_drive_manager.py)"]
        CON -->|2. Download bytes & upload canonical PDF| S3["AWS S3 + SQLite RAGInputFile<br/>(Durable Vault + Status)"]
        S3 -->|3. Fetch PDF bytes| EXT["PyMuPDF Text Extraction<br/>+ Tesseract OCR (images > 300x300)"]
        EXT -->|4. Detect language| TR1{"Hindi or Odia<br/>score > 0.6?"}
        TR1 -->|Yes| OAI_TR["OpenAI Translate -> English<br/>(Cached in MongoDB)"]
        TR1 -->|No| SPL["RecursiveCharacterTextSplitter<br/>chunk_size=1000, overlap=100"]
        OAI_TR --> SPL
        SPL -->|5. Batch embed 1536-d| EMB1["OpenAI text-embedding-3-small<br/>(Cached in MongoDB via xxhash)"]
        EMB1 -->|6. Upsert vectors + payload| QD[("Qdrant Vector DB<br/>Collection: ofbl_docs<br/>Distance: Cosine")]
    end

    subgraph P2["Phase 2: Runtime Q&A (Real-Time on User Message)"]
        USR["Citizen / Tester<br/>(WhatsApp or :9999 Simulator)"] -->|Webhook POST| WH["Django Webhook View<br/>+ Redis 30s User Lock"]
        WH --> MENU{"Language & Mode<br/>Selected in Redis?"}
        MENU -->|No| RULE["Rule-Based Menu Reply<br/>(Odia/English, Grievance vs Info)"]
        MENU -->|Yes, Info/RAG| QRW["GPT-4o Query Rewriter<br/>English Query + Folder Filter"]
        QRW -->|Keywords via zipf_frequency| Q_KW["Qdrant MatchText Filter<br/>(limit=3)"]
        QRW -->|Embed query 1536-d| Q_VEC["Qdrant Cosine Vector Search<br/>(limit=3, score >= 0.6)"]
        Q_KW --> EXP["Neighbor Scroll Expansion<br/>(chunk_index -1, 0, +1)"]
        Q_VEC --> EXP
        EXP -->|Facts + History| LLM["GPT-4o Answer Generator<br/>(final_user_response_system_prompt.txt)"]
        LLM -->|If language == or| TR2["Google Cloud Translate<br/>(en -> or)"]
        LLM -->|If language == en| OUT["Send Reply + Interactive Feedback<br/>+ Shortened S3 Citation URLs"]
        TR2 --> OUT
        OUT --> USR
    end
```

---

## 4. Why Both Google Drive AND AWS S3 Are Used Together

A common beginner question is: *"If PDFs already live in Google Drive, why copy them to AWS S3?"*

Think of it like a **newsroom**:
- **Google Drive is the Editorial Desk**: Non-technical staff and officers upload, organize into department folders (like `Agriculture/`, `Housing & Urban Development/`), replace outdated PDFs, and delete retired circulars effortlessly in a UI they already know.
- **AWS S3 + SQLite (`RAGInputFile`) is the Production Vault**: Once the system sees a file in Drive, it stores an exact snapshot in S3 and logs a database record (`RAGInputFile`) in Django.

### Why This Two-Step Storage Matters Technically
1. **Speed & Reliability**: Reading PDFs from S3 via Django storage is fast, predictable, and decoupled from Google Drive OAuth quotas or folder-sharing changes during user chat.
2. **File Lifecycle Tracking**: `RAGInputFile` in SQLite records `path`, `client_file_id` (Drive ID), `file_modified_at`, `logs`, and processing `status` (`FILE_RECEIVED` → `STARTING_EMBEDDING` → `INDEXING_COMPLETED`, or `ERROR` / `NO_TEXT_IN_FILE`), visible in Django Admin.
3. **Clickable User Citations**: When answering a question, the backend fetches `rag_input_file.file.url`, generates a **3-day S3 presigned URL** (`s3_manager.py`), shortens it via Redis (`http://localhost:8000/api/s/<code>`), and attaches clean links for authorized testers/staff.
4. **Automatic Sync & Clean Deletions**: When a file is removed from Google Drive, `connector` calls `item.delete()` on `RAGInputFile`. A Django `post_delete` signal (`api/models.py`) automatically **deletes the file from S3 AND deletes all matching vectors from Qdrant** so stale policies are never cited!

*(Note: In local development, if `S3_BUCKET_NAME` is left empty in `.env`, `settings.py` automatically falls back to Django's local `FileSystemStorage` under `django_project/media/`.)*

---

## 5. Phase 1: Data Indexing (Preparation) — Why Step X Flows After Step Y

Let's walk through **what happens in what exact order** during indexing (`api/rag_background/google_drive_manager.py`, `tasks.py`, `steps.py`) and **why that order cannot be scrambled**.

```mermaid
flowchart LR
    A["1. Load from<br/>Google Drive"] --> B["2. Snapshot to<br/>S3 + SQLite"]
    B --> C["3. Extract PDF Text<br/>& Run OCR"]
    C --> D["4. Detect Lang &<br/>Translate -> EN"]
    D --> E["5. Split into<br/>1000-char Chunks"]
    E --> F["6. Vectorize<br/>(1536 floats)"]
    F --> G["7. Upload to Qdrant<br/>+ chunk_index"]
```

### Step 1.1 — Load Data (`google_drive_manager.py`)
- **What happens**: Celery runs the `connector` task (`@singleton_task("connector")` prevents two sync jobs from overlapping via a Redis lock). It recursively scans all subfolders under `GOOGLE_DRIVE_FOLDER_ID`.
- **Incremental check**: For each file, it builds an S3 path mirroring the Drive folder hierarchy (`{CONNECTOR_ID}/{folder}/{filename}`) and compares Drive's `modifiedTime` with `RAGInputFile.file_modified_at`. Unchanged files are **skipped**; new or updated files are downloaded into memory (`BytesIO`).
- **Why this comes first**: You must detect *what changed or was deleted* before spending CPU/OCR/OpenAI money re-indexing unchanged documents.

### Step 1.2 — Save Vault Copy (`RAGInputFile` → S3)
- **What happens**: `steps.save_file_to_rag_storage()` writes the file to S3 (`status = "FILE_RECEIVED"`), then transitions to `STARTING_EMBEDDING`.
- **Why after loading**: Having a persisted `RAGInputFile.id` gives every downstream vector chunk a unique database foreign reference (`"source": str(rag_input_file.id)`).

### Step 1.3 — PDF Text Extraction & OCR (`steps.py`)
- **What happens**: Only `.pdf` files are processed (`SKIPPED_UNSUPPORTED_FILE_TYPE` otherwise). PyMuPDF (`fitz`) loops over every page:
  1. `page.get_text()` extracts selectable digital text.
  2. For scanned/image-based pages (unless OCR is disabled or the file is in `no_ocr_files`), PyMuPDF extracts embedded images **larger than `300x300` pixels** (ignoring tiny logos/icons/decorations).
  3. **`pytesseract`** runs OCR with `lang="eng+hin+ori"` (English + Hindi + Odia) and caches the OCR output permanently in MongoDB (`cache_with_mongo_pytesseract_ocr`) keyed by an `xxh64` hash of the raw image bytes.
- **Why before translation & splitting**: You cannot detect language, translate, or split characters until raw scanned pixels and PDF binary streams are converted into plain text strings.

#### What About Mistral (`MISTRAL_API_KEY`)?
- You will notice `MISTRAL_API_KEY` in `django_project/.env.example` under `# Optional OCR / Experimental`.
- **Why is it there?** Many RAG teams evaluate **Mistral OCR / Mistral API** as an alternative or upgrade for complex multi-column tables and scanned PDFs where open-source Tesseract struggles.
- **Honest code reality**: In the **current codebase**, `MISTRAL_API_KEY` is only a placeholder configuration variable in `.env` — **no Python module currently calls Mistral API yet**. Live OCR right now runs via **PyMuPDF (`fitz`) + Tesseract (`pytesseract`)**.

### Step 1.4 — Why Translation Happens During Indexing (`translate_to_english`)
- **The Problem**: Official circulars can contain English, Hindi (`अ`), or Odia (`କ`), while a user might query in English or Odia, and the embedding/retrieval query pipeline works in **English**.
- **What happens (`steps.py` + `api/utils.py` + `api/helpers/translation.py`)**:
  1. `detect_language()` checks deterministic character hints (`'କ'` → Odia `'or'`, `'अ'` → Hindi `'hi'`) and `fast_langdetect` (`lid.176.ftz`), caching the language result in MongoDB (`cache_with_mongo_language__fast_langdetect`).
  2. If `language['score'] > 0.6` and `language['lang'] in ('hi', 'or')`, `translate_to_english()` calls `gpt-4o` to produce a clean English translation — and **caches it permanently in MongoDB** (`cache_with_mongo_translation_to_english_using_openai_gpt-4o`).
- **Why BEFORE splitting & embedding**: Translating full pages into English creates **one unified semantic space** inside Qdrant. That way, an English query (or an Odia query rewritten to English) matches Odia, Hindi, and English circulars equally well!

### Step 1.5 — How the Splitter Works (`RecursiveCharacterTextSplitter`)
- **Why not embed an entire 50-page PDF as one giant vector?**
  1. Embedding models have token limits.
  2. A single vector averaging 50 pages loses specific details (like averaging every color in a painting turns into muddy gray!).
  3. Feeding 50 pages into a prompt wastes tokens and confuses the LLM.
- **Exact implementation (`steps.py` L188)**:
  ```python
  splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
  chunks = splitter.split_text(text)
  ```
- **Two smart tricks inside this splitter**:
  1. **Recursive boundary awareness**: Instead of chopping blindly at character `1000` (mid-word!), it tries splitting at paragraph breaks (`\n\n`) first, then line breaks (`\n`), then spaces (` `), and only splits characters as a last resort.
  2. **Overlap (`chunk_overlap=100`)**: Each chunk keeps the **last 100 characters of the previous chunk** at its beginning so rules or sentences straddling a chunk boundary don't lose half their meaning:

```text
Document Text (2,500 chars)
├─────────────── Chunk 0 (0..1000) ───────────────┤
                                    ├────── Overlap (900..1000) ──────┤
                                    ├─────────────── Chunk 1 (900..1900) ───────────────┤
                                                                        ├────── Overlap ──────┤
                                                                        ├────── Chunk 2 (1800..2500) ──────┤
```

### Step 1.6 — How Vectorization (Embeddings) Happens (`OpenAIEmbeddings`)
- **Layman explanation**: Computers cannot measure "meaning similarity" directly on raw strings (`"housing grant"` vs. `"home construction subsidy"` look totally different by letters). An **embedding model** converts each 1,000-character chunk into a list of **1,536 numbers** (a point in 1536-dimensional meaning space) where texts with similar meanings sit close together.
- **How OFBL AI implements it (`api/helpers/embedding_providers.py`)**:
  - Uses OpenAI **`text-embedding-3-small`** (`EMBEDDINGS.SIZE = 1536`).
  - Processes chunks in batches of `30` (`batch_size=30`).
  - **MongoDB Cost-Saving Cache**: Before calling OpenAI, every chunk is hashed with `xxhash.xxh64`. Any chunk previously embedded is pulled straight from MongoDB (`cache_with_mongo_openai_embeddings_text-embedding-3-small`) in milliseconds for `$0`. *(For offline/unit testing without calling OpenAI, `DummyEmbeddings` generates random 1536-d vectors.)*

### Step 1.7 — Store in Qdrant Vector DB (`ofbl_docs`)
- `steps.py` uploads all vectors in batches of `64` to Qdrant collection `ofbl_docs` configured with **Cosine distance** (`one_time_setup.py`).
- Every Qdrant point stores:
  - **Vector**: 1,536 floating-point numbers
  - **Payload** (searchable JSON metadata):
    ```json
    {
      "source": "<RAGInputFile UUID>",
      "source_type": "db_file_id",
      "source_file_path": "ofbl/Housing & Urban Development/PMAY.pdf",
      "text": "<1000-char chunk text>",
      "chunk_index": 12
    }
    ```
- **Why `chunk_index` and `source_file_path` are saved**: `source_file_path` enables folder filtering at query time, and `chunk_index` enables fetching surrounding neighbor chunks (`11`, `12`, `13`) during runtime retrieval!

---

## 6. Phase 2: Retrieval & Generation (Runtime Q&A)

Here is what happens millisecond-by-millisecond when a user sends a question (`api/views.py`):

```mermaid
sequenceDiagram
    autonumber
    participant U as User (WhatsApp / :9999)
    participant D as Django Webhook + chat()
    participant R as Redis (db=0 & db=1)
    participant Q1 as GPT-4o Query Rewriter
    participant QD as Qdrant (ofbl_docs)
    participant Q2 as GPT-4o Answer Generator
    participant GT as Google Cloud Translate
    participant M as MongoDB (Logs & Cache)

    U->>D: POST message (e.g. Odia/English text)
    D->>M: Log raw webhook payload
    D->>R: Acquire 30s user lock & load active_conversation + history
    D->>D: rule_based_flow_if_needed() (skip if already in RAG mode)
    D->>Q1: System prompt + history + message (temp=0.1)
    Q1-->>D: Line 1: English query (<=20 words)<br/>Line 2: Folder names (directories)
    par Lexical Keyword Search (BM25-style exact rare words)
        D->>QD: MatchText on rare words (zipf < 2.0), limit=3
        QD-->>D: Up to 3 keyword hits
    and Dense Semantic Vector Search
        D->>M: Check cached query embedding (else call OpenAI)
        D->>QD: query_points(vector, score_threshold=0.6, folder filter, limit=3)
        QD-->>D: Up to 3 semantic hits (>= 0.6 cosine)
    end
    D->>QD: scroll() neighbor chunks (chunk_index -1..+1)
    QD-->>D: Expanded & deduplicated citations
    D->>Q2: SYSTEM_PROMPT + Redis history (max 30) + "User Query + Facts"
    Q2-->>D: Grounded English response (+ REQUEST_FEEDBACK token)
    opt If active_language_code == "or"
        D->>GT: Translate English answer -> Odia
        GT-->>D: Odia response
    end
    D->>R: Save updated history (TTL 1h) & shorten S3 URLs (TTL 24h)
    D->>M: Append user/assistant turn to user_conversations
    D-->>U: Send reply + optional interactive feedback buttons
```

### Step 2.1 — Intake, Lock & Rule-Based Router
1. `route_mobile_whatsapp_webhook()` logs the raw request to MongoDB (`whatsapp_webhook_logs`), sends a typing indicator, and acquires a **30-second per-user Redis lock** (`MESSAGE_PROCESSING_LOCK_BY_USER`) so rapid double-taps from the same phone number do not race or corrupt chat state.
2. `chat()` looks up `ACTIVE_CONVERSATION_BY_USER` and language (`en` or `or`) in Redis.
3. If the user has not yet chosen **Language** (`1=Odia`, `2=English`) or **Mode** (`1=Grievance`, `2=Information System / RAG`), `rule_based_flow_if_needed()` replies immediately from compiled `.mo` translations without spending any LLM or Qdrant calls.

### Step 2.2 — Query Rewriting & Folder Selection (`db_query_generation_prompt.txt`)
- **Why not embed the user's raw WhatsApp message directly?**
  - Users say *"What is the fee for it?"* (needs chat history to resolve *"it"* to *"Income Certificate"*).
  - Users type in **Odia**, **Hindi**, or Hinglish, whereas Qdrant chunks are normalized in **English**.
  - Users say *"Hi"* or *"Thanks"* (`CODE_NO_DB_QUERY` skips Qdrant completely to save cost and avoid weird fake citations).
- **How it works (`views.py` L919–954)**:
  `gpt-4o` (`temperature=0.1`) runs with `DB_QUERY_SYSTEM_PROMPT` + Redis history + latest message and outputs **exactly 2 lines**:
  - **Line 1**: Short English search query (`<= 20 words`), verified by `is_mostly_english()` (auto-retries if non-English).
  - **Line 2**: Comma-separated target department folder names (e.g., `Housing & Urban Development`) used to filter Qdrant `source_file_path`.

### Step 2.3 — Retrieval, "BM25 / Keywords", Cosine Scoring & Reranking (Exact Truth)

This is where many people ask: *"How do BM25, scoring, and reranking work here?"* Here is both the **theory** and **what OFBL AI actually runs in `views.py` (L956–1035)**:

#### A. Lexical Search vs. Classic BM25
- **Concept (BM25)**: Traditional keyword search (like BM25) ranks documents by exact word matches, boosting **rare words** (like `"Vasundhara"` or `"PMSVANidhi"`) and down-weighting common filler words (`"scheme"`, `"form"`, `"the"`).
- **What OFBL AI Actually Implements**: Instead of an external `rank_bm25` index, `api/utils.py` (`get_keywords_for_full_text_search`) computes each query word's English corpus frequency using `wordfreq.zipf_frequency(w.lower(), "en")`. Any word with **frequency `< 2.0`** (rare/proper nouns/scheme acronyms, plus explicit scheme names like `'vasundhara'`) is extracted and queried against Qdrant via **`FieldCondition(key="text", match=MatchText(text=token))`** (`limit=3`).
- **Why**: Dense embeddings sometimes blur rare exact scheme names or local abbreviations; lexical `MatchText` guarantees those chunks appear even if vector cosine similarity is slightly noisy.

#### B. Dense Vector Search & Cosine Score Threshold (`0.6`)
1. `OpenAIEmbeddings().embed_query(db_query)` turns Line 1 into a `1536`-d vector (checked in MongoDB cache first).
2. Qdrant executes `query_points(..., query=query_vector, limit=3, score_threshold=0.6)` (filtered by `source_file_path` if Line 2 returned folders).
3. **How Score Is Calculated**:
   - Qdrant measures the **angle** between `query_vector` and every stored chunk vector using **Cosine Similarity**:
     $$\text{score} = \frac{A \cdot B}{\|A\|\|B\|}$$
   - Identical meaning direction = close to **`1.0`**; unrelated topic = near **`0.0`**.
   - **Cutoff Gate (`RAG_CITATION_SCORE_THRESHOLD=0.6`)**: Any chunk scoring **below `0.6` is dropped automatically** so irrelevant noise never pollutes the prompt!

#### C. Where Does Reranking Fit?
- **Concept**: Advanced RAG pipelines sometimes add a second-stage **Cross-Encoder Reranker** (e.g., BGE-Reranker or Cohere Rerank) to re-score the merged keyword + vector candidates before passing top-k to the generator.
- **What OFBL AI Currently Does**: There is **no separate cross-encoder reranker model** in this codebase. Instead:
  1. Up to `3` keyword hits (`MatchText`) + up to `3` thresholded cosine hits (`score >= 0.6`) are merged into `all_response_points`.
  2. Each hit expands to its neighboring chunks (Step 2.4).
  3. **`gpt-4o` itself acts as the contextual selector**, instructed explicitly by `final_user_response_system_prompt.txt`: *"If the fact is not relevant to user's query then don't use that one for generating the answer."*

### Step 2.4 — Neighbor Chunk Expansion (`chunk_index ± 1`)
- **Why**: Suppose a table or list of eligibility criteria starts at the bottom of Chunk `4` and continues in Chunk `5`, and only Chunk `5` hit `score >= 0.6`. Without expansion, the first two bullet points in Chunk `4` would be missing!
- **What happens (`views.py` L1003–1034)**: For every matched point, Django calls `QdrantService.get_client().scroll(...)` filtering on the same `source` + `source_type` + `chunk_index` in `[chunk_index - 1, chunk_index + 1]`, deduplicates payloads, and formats `Facts`:
  ```text
  Source file: ofbl/Housing & Urban Development/PMAY.pdf
  Text: ...
  ```

### Step 2.5 — Prompt Augmentation & Answer Generation
- `llm_messages` is assembled in order:
  1. **System Prompt** (`final_user_response_system_prompt.txt`) — sets persona (`OFBL AI`), mandates crisp responses (`< 100 words`), step/point formatting, mandatory factual lookup rules, and two control flags:
     - `{conversational_message_code}` (`MESSAGE_TYPE_CONVERSATIONAL`) when the user is just chatting (`"Hii"`)
     - `{request_feedback_code}` (`REQUEST_FEEDBACK`) after answering factual questions
  2. **Recent History** — up to the last `30` messages loaded from Redis (`USER_MESSAGES_HISTORY`)
  3. **Augmented User Turn**:
     ```text
     User Query:
     '<user's message>'

     Facts:
     <expanded source_file_path + text chunks>
     ```
- Sent to `gpt-4o` (`generate_text`).

### Step 2.6 — Post-Processing, S3 Short URLs & Runtime Translation (`en → or`)
1. Strips control tokens (`REQUEST_FEEDBACK`, `MESSAGE_TYPE_CONVERSATIONAL`) and triggers WhatsApp interactive feedback buttons (`yes` / `no` / `somewhat`) if `REQUEST_FEEDBACK` was present.
2. If the response used RAG facts, resolves each `RAGInputFile` citation to an S3 URL; `route_mobile_helper.replace_s3_urls()` shortens any long S3 presigned URLs to `http://.../api/s/<code>` using Redis (`short-url-<code>`, TTL `24h`) so messages stay clean for testers.
3. **Why Runtime Translation Happens Here**: Because `SYSTEM_PROMPT` tells `gpt-4o` to always think and reply in English first (higher reasoning reliability on English facts & prompt rules), if the user selected **Odia (`active_language_code == "or"`)**, `translate_using_google(..., source_language="en", target_language="or")` translates the final reply via **Google Cloud Translate** (`gcp.json`) before sending to WhatsApp!

### Step 2.7 — Memory Persistence
- Saves updated `USER_MESSAGES_HISTORY` back into Redis (sliding window of `30` messages, TTL `3600s` = 1 hour).
- Appends the conversation turn into MongoDB (`user_conversations`) for analytics (`Statistics` & `WordCloud` pages in React).

---

## 7. Why Each Storage Engine Exists (Especially Redis!)

No single database does everything well: relational joins belong in SQL, 1536-d math belongs in a Vector DB, arbitrary JSON logs belong in MongoDB, and millisecond locks/TTLs belong in RAM (Redis).

```mermaid
flowchart LR
    APP["Django + Celery"]
    APP -->|"Structured ACID rows:<br/>Users, Roles, Complaints, RAGInputFile"| SQL[("SQLite<br/>db.sqlite3")]
    APP -->|"1536-d Cosine Search<br/>+ Text Matching"| QD[("Qdrant<br/>ofbl_docs")]
    APP -->|"Original PDF Files<br/>+ Presigned Downloads"| S3[("AWS S3<br/>Configured S3 Bucket")]
    APP -->|"Permanent Cache (OCR, Emb, Trans)<br/>+ Chat/Webhook JSON Logs"| MG[("MongoDB<br/>ofbl_ai")]
    APP -->|"Fast RAM State, Locks,<br/>Celery Queue, Short URLs"| RD[("Redis<br/>db=0 & db=1")]
```

### Why Redis Specifically Is Used (Every Single Role in OFBL AI)
Redis runs completely in memory with automatic key expiration (**TTL**), solving 7 critical problems across **`db=0` (`REDIS_APP_URL` / `CELERY_BROKER_URL`)** and **`db=1` (`REDIS_CACHE_URL`)**:

| Redis Role | Exact Key / Setting | TTL | Why Redis Instead of SQLite? |
|---|---|---|---|
| **1. Celery Task Queue & Results** | `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` (`redis://localhost:6379/0`) | Task lifecycle | Instant async pub/sub queue between Django and Celery worker/beat |
| **2. Per-User Concurrency Lock** | `user:{user_id}:active_conversation:message_processing:lock` (`views.py`) | `30s` | Prevents two rapid WhatsApp messages from the same phone number corrupting state in parallel |
| **3. Singleton Task / API Locks** | `celery-lock:connector` (`tasks.py`), `system-health-api-lock` (`views.py`), `warmup_lock` (`warmup.py`) | `3600s` / `10s` / `30s` | Ensures heavy Drive syncs or health probes never run twice simultaneously |
| **4. Chat Session & Menu State** | `user:{user_id}:active_conversation`, `user:{user_id}:conversation:{id}:info` | `3600s` (1h) | Tracks current `language` (`en`/`or`), `selected_product` (`rag`/`grievance`), and multi-step form fields at RAM speed, auto-expiring idle sessions |
| **5. Sliding Conversation Memory** | `user:{user_id}:messages` (last `30` turns) | `3600s` (1h) | Fast read/write context window passed to `gpt-4o` without hitting MongoDB every turn |
| **6. Pending Interactive Feedback** | `feedback:pending:{feedback_message_id}` | `86400s` (24h) | Maps WhatsApp button reply IDs (`context.id`) back to the user's phone, language, and conversation |
| **7. S3 Link Shortener & Traffic Alerts** | `short-url-{code}` (`db=0`, `24h`) + Django cache `whatsapp_webhook_count` (`db=1`, `3600s`) | `24h` / `1h` | Turns huge AWS presigned URLs into `/api/s/<code>` links and tracks hourly webhook volume for `ntfy` alerts |

---

## 8. 60-Second Explanation Cheat Sheet

If you need to explain **OFBL AI** to someone in one minute:

> *"OFBL AI connects WhatsApp and a React Admin Portal to our internal PDF knowledge base using **RAG (Retrieval-Augmented Generation)**. Unlike normal ChatGPT — which only knows old public internet data — OFBL AI continuously syncs approved PDFs from **Google Drive** into **AWS S3**, extracts digital and scanned text (**PyMuPDF + Tesseract OCR**), translates regional text to English, splits documents into **1,000-character overlapping chunks**, converts them into **1,536-number vectors** via OpenAI, and stores them in **Qdrant**.*
>
> *When a user asks a question at runtime, **Redis** manages their session and lock, **GPT-4o** rewrites their question into a standalone English search query + department folder filter, **Qdrant** fetches both rare-keyword matches and semantically similar chunks above a **0.6 cosine score threshold** (plus adjacent `±1` chunks for full context), **GPT-4o** writes a short grounded answer using those exact facts, **Google Cloud Translate** converts it back to Odia if needed, and **MongoDB** caches embeddings/OCR/translations permanently while archiving full conversations."*
