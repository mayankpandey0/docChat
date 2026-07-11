# DocChat — Product Requirements Document
> *AI-powered Q&A for any GitHub Repository*

---

## Table of Contents

1. [Product Overview](#1-product-overview)
2. [Tech Stack PRD](#2-tech-stack-prd)
3. [Design PRD](#3-design-prd)
4. [System Architecture](#4-system-architecture)
5. [Core Modules](#5-core-modules)
6. [API Specification](#6-api-specification)
7. [Data Models](#7-data-models)
8. [RAG Pipeline Design](#8-rag-pipeline-design)
9. [Project Structure](#9-project-structure)
10. [Development Phases](#10-development-phases)
11. [Open Source Strategy](#11-open-source-strategy)

---

## 1. Product Overview

### What is DocChat?
DocChat is an open-source developer tool that lets you point at any public GitHub repository URL and instantly chat with its codebase and documentation. Ask natural language questions and get precise, context-aware answers grounded in the actual source code.

### Problem Statement
Developers waste hours reading through unfamiliar codebases trying to answer simple questions:
- *"How does authentication work in this repo?"*
- *"Where is rate limiting implemented?"*
- *"What does this error mean and which file causes it?"*

### Solution
An end-to-end RAG pipeline that indexes a GitHub repo intelligently and serves answers via a conversational interface — accessible as a **CLI tool**, **web app**, and **VS Code extension** (v2).

### Target Users
- Open source contributors onboarding to new projects
- Developers evaluating third-party libraries
- Engineers doing code reviews on large PRs
- Indie hackers and students learning from real codebases

### Success Metrics
- GitHub stars: 500 in 30 days (community signal)
- Avg query response time < 3 seconds
- Answer relevance score > 80% (human eval on test set)
- Supported languages: Python, JS/TS, Go, Java, Rust

---

## 2. Tech Stack PRD

### 2.1 Backend

| Layer | Technology | Reason |
|---|---|---|
| Language | Python 3.11+ | ML ecosystem, FastAPI support |
| Web Framework | FastAPI | Async, fast, auto OpenAPI docs |
| LLM Orchestration | LangChain + LlamaIndex | RAG pipeline abstractions |
| Embedding Model | `text-embedding-3-small` (OpenAI) | Cost-efficient, strong performance |
| LLM | `gpt-4o-mini` (default) / Ollama (local) | Affordable, swappable |
| Vector Database | ChromaDB (local) / Pinecone (cloud) | Local-first, easy to swap |
| GitHub Ingestion | PyGithub + GitPython | Repo cloning and file traversal |
| Task Queue | Celery + Redis | Async repo indexing jobs |
| Cache | Redis | Query result caching |
| Database | PostgreSQL (SQLAlchemy ORM) | Session, repo metadata storage |

### 2.2 Frontend

| Layer | Technology | Reason |
|---|---|---|
| Framework | Next.js 14 (App Router) | SSR, easy deployment on Vercel |
| Styling | Tailwind CSS + shadcn/ui | Fast, consistent, customizable |
| State Management | Zustand | Lightweight, simple |
| API Client | TanStack Query | Caching, loading states |
| Code Highlighting | Shiki | Beautiful code snippets in answers |
| Markdown Rendering | react-markdown + remark-gfm | Rich responses |

### 2.3 CLI

| Layer | Technology |
|---|---|
| CLI Framework | Typer (Python) |
| Rich Terminal UI | Rich library |
| Config Management | Pydantic Settings |

### 2.4 Infrastructure & DevOps

| Layer | Technology |
|---|---|
| Containerization | Docker + Docker Compose |
| CI/CD | GitHub Actions |
| Experiment Tracking | MLflow |
| Observability | LangSmith (LLM traces) |
| Deployment | Railway / Render (free tier friendly) |
| Secrets Management | python-dotenv + `.env.example` |

### 2.5 Key Dependencies (requirements.txt)

```
fastapi==0.111.0
uvicorn[standard]==0.29.0
langchain==0.2.0
langchain-openai==0.1.7
langchain-community==0.2.0
llama-index==0.10.0
chromadb==0.5.0
openai==1.30.0
gitpython==3.1.43
PyGithub==2.3.0
celery==5.4.0
redis==5.0.4
sqlalchemy==2.0.30
alembic==1.13.1
pydantic==2.7.1
pydantic-settings==2.2.1
typer==0.12.3
rich==13.7.1
tiktoken==0.7.0
python-dotenv==1.0.1
pytest==8.2.0
httpx==0.27.0
```

---

## 3. Design PRD

### 3.1 Design Philosophy
**Industrial Precision** — DocChat is a developer tool. The design should feel like a high-quality terminal crossed with a modern IDE: dark, dense with information, but beautifully organized. Not a consumer app. Not corporate SaaS.

### 3.2 Color Palette

```css
--bg-primary:     #0d1117   /* GitHub-dark base */
--bg-secondary:   #161b22   /* Card/panel surfaces */
--bg-tertiary:    #21262d   /* Input, code blocks */
--border:         #30363d   /* Subtle separators */
--text-primary:   #e6edf3   /* Main text */
--text-secondary: #8b949e   /* Muted labels */
--accent-blue:    #58a6ff   /* Links, highlights */
--accent-green:   #3fb950   /* Success, indexed */
--accent-orange:  #d29922   /* Warnings */
--accent-red:     #f85149   /* Errors */
--accent-purple:  #bc8cff   /* AI response accent */
```

### 3.3 Typography

```
Display / Headings : JetBrains Mono (monospace — fits developer context)
Body / UI labels   : Inter (clean, readable)
Code Blocks        : JetBrains Mono
```

### 3.4 Core UI Screens

#### Screen 1: Landing Page
- Hero: Large monospace headline + animated repo URL input
- Live demo section (pre-indexed popular repos)
- Feature grid: Speed, multi-language, local mode, CLI
- GitHub star CTA prominent

#### Screen 2: Indexing View
```
┌─────────────────────────────────────────────────┐
│  🔗 github.com/vercel/next.js                   │
│                                                 │
│  Cloning repo...          ████████░░  80%       │
│  Parsing files...         ██████░░░░  60%       │
│  Generating embeddings... ████░░░░░░  40%       │
│                                                 │
│  Files found: 1,243   Est. time: ~45s           │
└─────────────────────────────────────────────────┘
```

#### Screen 3: Chat Interface
```
┌──────────────┬──────────────────────────────────┐
│ REPO         │  CHAT                            │
│              │                                  │
│ 📁 src/      │  > How does middleware work?     │
│  ├ app/      │                                  │
│  ├ lib/      │  ◆ DocChat                       │
│  └ utils/    │  Middleware in Next.js is        │
│              │  handled in `middleware.ts`...   │
│ 📄 README    │  [src/middleware.ts:23-45] ↗     │
│              │                                  │
│ 🔍 Search    │  ________________________        │
│              │  Ask anything...        [Send]   │
└──────────────┴──────────────────────────────────┘
```

#### Screen 4: CLI Output Style
```bash
$ docchat index https://github.com/fastapi/fastapi
 ✓  Cloned repo (1.2s)
 ✓  Parsed 423 files
 ✓  Chunked into 2,841 segments
 ✓  Embedded and stored in ChromaDB
 ✓  Ready! Run: docchat ask "How does dependency injection work?"

$ docchat ask "How does dependency injection work?"
 ◆  Searching 2,841 chunks...

  FastAPI's dependency injection is handled via the `Depends()`
  function. You declare dependencies as function parameters and
  FastAPI resolves them at request time.

  Sources:
  → fastapi/dependencies/utils.py (lines 112–158)
  → docs/tutorial/dependencies.md
```

### 3.5 Component Library (shadcn/ui components used)
- `<Command>` — repo search
- `<ScrollArea>` — chat history
- `<Badge>` — file type tags
- `<Skeleton>` — loading states
- `<Toast>` — indexing notifications
- `<Tooltip>` — source file previews on hover

---

## 4. System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                         │
│          Next.js Web App  │  CLI (Typer)                    │
└────────────────┬──────────────────┬────────────────────────┘
                 │                  │
                 ▼                  ▼
┌─────────────────────────────────────────────────────────────┐
│                      FASTAPI BACKEND                        │
│                                                             │
│   /repos  │  /index  │  /chat  │  /sessions  │  /health    │
└────────────────────────┬────────────────────────────────────┘
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   INGESTION  │ │  RAG ENGINE  │ │   STORAGE    │
│   PIPELINE   │ │              │ │              │
│              │ │  Retriever   │ │  ChromaDB    │
│  GitLoader   │ │  Reranker    │ │  PostgreSQL  │
│  FileParser  │ │  LLM Chain   │ │  Redis       │
│  Chunker     │ │              │ │              │
│  Embedder    │ └──────────────┘ └──────────────┘
└──────────────┘
          │
          ▼
┌──────────────────────────────┐
│         CELERY WORKERS       │
│   (async indexing jobs)      │
└──────────────────────────────┘
```

---

## 5. Core Modules

### 5.1 `ingestion/` — Repo Ingestion Pipeline

#### `git_loader.py`
```python
class GitRepoLoader:
    """
    Clones a GitHub repo (shallow clone) and walks the file tree.
    Filters irrelevant files (node_modules, .git, binaries, etc.)
    """
    def __init__(self, repo_url: str, tmp_dir: str = "/tmp/docchat")
    def clone(self) -> Path
    def get_files(self, extensions: list[str]) -> list[Path]
    def cleanup(self) -> None
```

#### `file_parser.py`
```python
class FileParser:
    """
    Reads files and extracts structured content.
    Handles: .py, .js, .ts, .go, .java, .rs, .md, .txt, .yaml, .json
    """
    def parse(self, file_path: Path) -> ParsedFile
    def extract_metadata(self, file_path: Path) -> FileMetadata
        # Returns: language, file_size, last_modified, relative_path
```

#### `chunker.py`
```python
class CodeAwareChunker:
    """
    Intelligent chunking that respects code boundaries.
    - Python: splits on class/function definitions
    - JS/TS: splits on function/class/module boundaries
    - Markdown: splits on headers
    - Fallback: RecursiveCharacterTextSplitter (chunk_size=1000, overlap=200)
    """
    def chunk(self, parsed_file: ParsedFile) -> list[Chunk]
    def _chunk_python(self, content: str) -> list[str]
    def _chunk_markdown(self, content: str) -> list[str]
    def _chunk_generic(self, content: str) -> list[str]
```

#### `embedder.py`
```python
class Embedder:
    """
    Generates embeddings via OpenAI or local HuggingFace model.
    Batches requests to stay within rate limits.
    """
    def __init__(self, model: str = "text-embedding-3-small", batch_size: int = 100)
    async def embed_chunks(self, chunks: list[Chunk]) -> list[EmbeddedChunk]
    def embed_query(self, query: str) -> list[float]
```

---

### 5.2 `retrieval/` — RAG Engine

#### `retriever.py`
```python
class HybridRetriever:
    """
    Combines dense (vector) + sparse (BM25 keyword) retrieval.
    Dense: ChromaDB cosine similarity
    Sparse: BM25 over file contents
    Merge: Reciprocal Rank Fusion (RRF)
    """
    def __init__(self, vector_store: ChromaDB, bm25_index: BM25)
    def retrieve(self, query: str, top_k: int = 10) -> list[Chunk]
    def _dense_retrieve(self, query: str, k: int) -> list[Chunk]
    def _sparse_retrieve(self, query: str, k: int) -> list[Chunk]
    def _reciprocal_rank_fusion(self, *ranked_lists) -> list[Chunk]
```

#### `reranker.py`
```python
class CrossEncoderReranker:
    """
    Reranks retrieved chunks using a cross-encoder model.
    Model: cross-encoder/ms-marco-MiniLM-L-6-v2 (lightweight, local)
    """
    def rerank(self, query: str, chunks: list[Chunk], top_n: int = 5) -> list[Chunk]
```

#### `qa_chain.py`
```python
class DocChatChain:
    """
    Main RAG chain: retrieval → context assembly → LLM generation
    Uses LangChain LCEL (LangChain Expression Language)
    """
    def __init__(self, retriever, llm, memory: ConversationBufferMemory)

    SYSTEM_PROMPT = """
    You are DocChat, an expert code assistant.
    Answer questions strictly based on the provided code context.
    Always cite the source file and line numbers.
    If you don't know, say so — never hallucinate code.
    """

    async def astream(self, query: str, session_id: str) -> AsyncIterator[str]
    def invoke(self, query: str, session_id: str) -> ChatResponse
```

---

### 5.3 `api/` — FastAPI Routes

#### `routers/repos.py`
```
POST   /api/v1/repos/index        # Trigger repo indexing (async)
GET    /api/v1/repos/{repo_id}    # Get repo index status
GET    /api/v1/repos/             # List all indexed repos
DELETE /api/v1/repos/{repo_id}    # Remove repo index
```

#### `routers/chat.py`
```
POST   /api/v1/chat               # Send a query, get answer
GET    /api/v1/chat/stream        # SSE streaming response
GET    /api/v1/chat/history       # Get session history
DELETE /api/v1/chat/history       # Clear session
```

#### `routers/health.py`
```
GET    /api/v1/health             # Service health
GET    /api/v1/health/metrics     # Basic usage metrics
```

---

### 5.4 `workers/` — Celery Tasks

#### `tasks/index_repo.py`
```python
@celery_app.task(bind=True, max_retries=3)
def index_repo_task(self, repo_url: str, repo_id: str):
    """
    Steps:
    1. Clone repo
    2. Parse all files
    3. Chunk intelligently
    4. Generate embeddings (batched)
    5. Store in ChromaDB
    6. Update PostgreSQL status
    7. Cleanup temp files
    """
```

---

### 5.5 `cli/` — CLI Tool

#### `main.py` (Typer app)
```python
app = typer.Typer()

@app.command()
def index(repo_url: str):
    """Index a GitHub repository for chatting."""

@app.command()
def ask(question: str, repo: str = typer.Option(...)):
    """Ask a question about an indexed repo."""

@app.command()
def list():
    """List all indexed repositories."""

@app.command()
def clear(repo: str):
    """Remove a repo index."""
```

---

## 6. API Specification

### POST `/api/v1/repos/index`

**Request:**
```json
{
  "repo_url": "https://github.com/fastapi/fastapi",
  "branch": "main",
  "file_extensions": [".py", ".md"],
  "exclude_patterns": ["tests/", "docs/"]
}
```

**Response:**
```json
{
  "repo_id": "uuid-xxxx",
  "status": "indexing",
  "estimated_seconds": 45,
  "files_found": 423
}
```

---

### POST `/api/v1/chat`

**Request:**
```json
{
  "query": "How does dependency injection work?",
  "repo_id": "uuid-xxxx",
  "session_id": "sess-yyyy",
  "stream": false
}
```

**Response:**
```json
{
  "answer": "FastAPI's dependency injection works via `Depends()`...",
  "sources": [
    {
      "file": "fastapi/dependencies/utils.py",
      "lines": [112, 158],
      "snippet": "def solve_dependencies(...)"
    }
  ],
  "tokens_used": 312,
  "latency_ms": 1240
}
```

---

## 7. Data Models

### PostgreSQL Tables (SQLAlchemy)

```python
class Repository(Base):
    id: UUID
    url: str
    name: str                  # e.g. "fastapi/fastapi"
    branch: str
    status: Enum               # pending | indexing | ready | failed
    file_count: int
    chunk_count: int
    indexed_at: datetime
    created_at: datetime

class ChatSession(Base):
    id: UUID
    repo_id: UUID (FK)
    created_at: datetime
    last_active: datetime

class Message(Base):
    id: UUID
    session_id: UUID (FK)
    role: Enum                 # user | assistant
    content: str
    sources: JSON
    tokens_used: int
    created_at: datetime
```

### ChromaDB Collection Schema

```python
collection.add(
    ids=["chunk_001", ...],
    embeddings=[[0.1, 0.2, ...], ...],
    documents=["def solve_dependencies...", ...],
    metadatas=[{
        "repo_id": "uuid-xxxx",
        "file_path": "fastapi/dependencies/utils.py",
        "start_line": 112,
        "end_line": 158,
        "language": "python",
        "chunk_type": "function"   # function | class | module | prose
    }]
)
```

---

## 8. RAG Pipeline Design

```
GitHub URL
    │
    ▼
┌──────────────────────────────────┐
│  1. INGESTION                    │
│     Shallow clone (depth=1)      │
│     Filter files by extension    │
│     Parse + extract metadata     │
└────────────────┬─────────────────┘
                 │
                 ▼
┌──────────────────────────────────┐
│  2. CHUNKING                     │
│     Code-aware splitting         │
│     Preserve function/class ctx  │
│     Add overlap (200 tokens)     │
│     Tag chunk_type in metadata   │
└────────────────┬─────────────────┘
                 │
                 ▼
┌──────────────────────────────────┐
│  3. EMBEDDING                    │
│     Batch: 100 chunks/req        │
│     Model: text-embedding-3-small│
│     Store → ChromaDB             │
└────────────────┬─────────────────┘
                 │
    ─────────────── QUERY TIME ───────────────
                 │
                 ▼
┌──────────────────────────────────┐
│  4. RETRIEVAL (Hybrid)           │
│     Dense: top-10 by cosine sim  │
│     Sparse: BM25 keyword match   │
│     Merge: RRF algorithm         │
└────────────────┬─────────────────┘
                 │
                 ▼
┌──────────────────────────────────┐
│  5. RERANKING                    │
│     Cross-encoder reranker       │
│     Select top-5 chunks          │
└────────────────┬─────────────────┘
                 │
                 ▼
┌──────────────────────────────────┐
│  6. GENERATION                   │
│     Assemble context window      │
│     Inject conversation memory   │
│     Stream LLM response          │
│     Extract + format sources     │
└──────────────────────────────────┘
```

---

## 9. Project Structure

```
docchat/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routers/
│   │   │   │   ├── repos.py
│   │   │   │   ├── chat.py
│   │   │   │   └── health.py
│   │   │   └── dependencies.py
│   │   ├── core/
│   │   │   ├── config.py          # Pydantic settings
│   │   │   ├── database.py        # SQLAlchemy setup
│   │   │   └── security.py        # API key auth
│   │   ├── ingestion/
│   │   │   ├── git_loader.py
│   │   │   ├── file_parser.py
│   │   │   ├── chunker.py
│   │   │   └── embedder.py
│   │   ├── retrieval/
│   │   │   ├── retriever.py
│   │   │   ├── reranker.py
│   │   │   └── qa_chain.py
│   │   ├── models/
│   │   │   ├── repository.py
│   │   │   ├── session.py
│   │   │   └── message.py
│   │   ├── workers/
│   │   │   ├── celery_app.py
│   │   │   └── tasks/
│   │   │       └── index_repo.py
│   │   └── main.py
│   ├── tests/
│   │   ├── test_ingestion.py
│   │   ├── test_retrieval.py
│   │   └── test_api.py
│   ├── alembic/                   # DB migrations
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx               # Landing
│   │   ├── chat/[repoId]/
│   │   │   └── page.tsx           # Chat interface
│   │   └── layout.tsx
│   ├── components/
│   │   ├── RepoInput.tsx
│   │   ├── IndexingProgress.tsx
│   │   ├── ChatWindow.tsx
│   │   ├── MessageBubble.tsx
│   │   ├── SourceCard.tsx
│   │   └── FileTree.tsx
│   ├── lib/
│   │   ├── api.ts
│   │   └── store.ts               # Zustand
│   └── package.json
│
├── cli/
│   ├── docchat/
│   │   ├── main.py
│   │   ├── config.py
│   │   └── api_client.py
│   └── pyproject.toml             # pip installable
│
├── docker-compose.yml
├── .env.example
├── README.md
├── CONTRIBUTING.md
└── LICENSE
```

---

## 10. Development Phases

### Phase 1 — Core RAG (Week 1–2)
- [ ] GitRepoLoader: clone + file walk
- [ ] FileParser: multi-language support
- [ ] CodeAwareChunker
- [ ] Embedder (OpenAI)
- [ ] ChromaDB storage
- [ ] Basic retriever (dense only)
- [ ] Simple QA chain (no memory)
- [ ] CLI: `index` + `ask` commands

### Phase 2 — Production Backend (Week 3–4)
- [ ] FastAPI app skeleton
- [ ] PostgreSQL models + Alembic migrations
- [ ] Celery + Redis async indexing
- [ ] Hybrid retrieval (dense + BM25)
- [ ] Cross-encoder reranker
- [ ] Conversation memory
- [ ] SSE streaming responses
- [ ] Docker Compose setup

### Phase 3 — Frontend (Week 5–6)
- [ ] Next.js app setup
- [ ] Landing page
- [ ] Repo indexing UI with progress
- [ ] Chat interface with streaming
- [ ] Source citation cards
- [ ] File tree sidebar

### Phase 4 — Polish + Launch (Week 7–8)
- [ ] Local mode (Ollama + local embeddings)
- [ ] MLflow experiment tracking
- [ ] LangSmith tracing
- [ ] README with GIF demo
- [ ] GitHub Actions CI
- [ ] Deploy to Railway
- [ ] Post on HN, Reddit r/MachineLearning, r/Python

---

## 11. Open Source Strategy

### README Must-Haves
- Animated GIF demo (use Terminalizer or Asciinema for CLI)
- One-command quickstart: `docker compose up`
- Clear architecture diagram
- "How it works" section explaining the RAG pipeline

### Community Growth Levers
- `good first issue` labels on GitHub from day 1
- CONTRIBUTING.md with local setup guide
- Discord server link in README
- Weekly changelog in Releases

### Launch Channels
- Hacker News: "Show HN: DocChat — Chat with any GitHub repo"
- Reddit: r/MachineLearning, r/Python, r/programming, r/opensource
- X/Twitter: demo video thread
- Dev.to / Hashnode: technical blog post on the RAG architecture

---

*DocChat PRD v1.0 — Built for developers, by developers.*
