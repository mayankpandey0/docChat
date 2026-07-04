# 🧠 DocChat — AI-powered Q&A for any GitHub Repository

[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python Version](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](requirements.txt)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688.svg)](https://fastapi.tiangolo.com)
[![Groq API](https://img.shields.io/badge/LLM-Groq-orange.svg)](https://groq.com)

**DocChat** is an open-source developer tool that lets you point at any public GitHub repository URL and instantly chat with its codebase and documentation. Ask natural language questions in real-time and get precise, context-aware answers grounded in the actual source code with citations.

---

## 🗺️ System Flow & RAG Architecture

```
                 GitHub URL
                     │
                     ▼
┌──────────────────────────────────────────┐
│  1. INGESTION                            │
│     Shallow clone (depth=1)              │
│     Filter files by extension            │
│     Parse + extract metadata             │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  2. CHUNKING & PROCESSING                │
│     Code-aware AST splitting             │
│     Preserve function/class boundaries   │
│     Tag chunk_type in metadata           │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  3. EMBEDDING & STORAGE                  │
│     Model: text-embedding-3-small (OpenAI)│
│     Store -> local ChromaDB              │
└──────────────────┬───────────────────────┘
                   │
       ────────────┴──── QUERY TIME ────
                   │
                   ▼
┌──────────────────────────────────────────┐
│  4. RETRIEVAL (Hybrid Search & RRF)      │
│     Dense: cosine-similarity in ChromaDB │
│     Sparse: BM25 keyword matching        │
│     Merge: Reciprocal Rank Fusion (RRF)  │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  5. CROSS-ENCODER RERANKING              │
│     Model: ms-marco-MiniLM-L-6-v2        │
│     Trim to top-5 highest scoring chunks │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  6. SYSTEM GUARDS & GENERATION           │
│     Verify API budget & limits           │
│     Assemble context & trim history      │
│     Stream response with citations       │
└──────────────────────────────────────────┘
```

---

## ✨ Features

- **AST Code-Aware Chunking**: Intelligently chunks source code (Python, JS/TS, Go, Java, Rust) without breaching class or function boundaries.
- **Hybrid Search Engine**: Merges semantic vectors (dense) and BM25 token keywords (sparse) using Reciprocal Rank Fusion (RRF) for maximized recall.
- **Local Reranking Component**: Runs a lightweight local Cross-Encoder model (`ms-marco-MiniLM-L-6-v2`) to re-score the top matching structures.
- **Resource & Token Guards**: Built-in context windows, token limits, rate counters, and validation rules to stay safely below LLM quota limits.
- **Multiple Client Triggers**: Works as a command-line tool (CLI) as well as an async API (FastAPI) web backend.

---

## 🛠️ Tech Stack

- **Backend**: Python 3.11+, FastAPI, LangChain, ChromaDB, Celery + Redis, PostgreSQL (SQLAlchemy + Alembic).
- **LLM Engine**: Swappable base support (GPT-4o-Mini via OpenAI / Llama-3/Gemma via Groq API / local Ollama).
- **CLI Client**: Typer, Rich.

---

## 🚀 Quickstart

### Prerequisites

Create a `.env` file in the root of the project with the following properties:

```bash
# LLM APIs
OPENAI_API_KEY=your-openai-key
GROQ_API_KEY=your-groq-key

# Database Connections
DATABASE_URL=postgresql://user:pass@localhost:5432/docchat
REDIS_URL=redis://localhost:6379/0
```

### 1. Local setup (Virtuallenv)

```bash
# Initialize and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # Or `.venv\Scripts\activate` on Windows

# Install requirements
pip install -r requirements.txt
```

### 2. Run the CLI Ingress task

```bash
# Index a public repository
python cli/docchat/main.py index https://github.com/fastapi/fastapi

# Chat with the codebase
python cli/docchat/main.py ask "How does dependency injection work under the hood?"
```

### 3. Run Backend API

```bash
# Start FastAPI application
uvicorn backend.app.main:app --reload
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
