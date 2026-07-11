# DocChat — Token Limit & Rate Guard PRD
> *Resource Protection, Abuse Prevention & Fair Usage System*

---

## Table of Contents

1. [Why This Module Exists](#1-why-this-module-exists)
2. [What We Are Protecting](#2-what-we-are-protecting)
3. [Limit Definitions](#3-limit-definitions)
4. [Architecture Overview](#4-architecture-overview)
5. [Core Modules & Functions](#5-core-modules--functions)
6. [Middleware & Enforcement Points](#6-middleware--enforcement-points)
7. [Redis Schema](#7-redis-schema)
8. [Error Responses](#8-error-responses)
9. [Configuration Reference](#9-configuration-reference)
10. [Future: Tiered Usage Plans](#10-future-tiered-usage-plans)

---

## 1. Why This Module Exists

DocChat uses Groq's free API tier for LLM inference. While this means **zero dollar cost** today, it does not mean **unlimited resource usage**. This module exists for four distinct reasons:

### Reason 1 — Groq Has Hard Rate Limits
Groq's free tier enforces strict quotas:

| Limit Type | Groq Free Tier Cap |
|---|---|
| Requests per minute | 30 |
| Requests per day | 14,400 |
| Tokens per minute | 6,000 (varies by model) |

If 50 users send queries simultaneously, Groq will reject requests with `429 Too Many Requests`. Without our own guards, the entire app fails for all users — not just the heavy user.

### Reason 2 — Groq Free Tier Can Change Anytime
Groq is a funded startup. Their free tier terms are not a contract. They can reduce limits, introduce billing, or deprecate models. Our internal limits decouple our app from their policy changes.

### Reason 3 — Server & Vector DB Protection
Every repo indexing job:
- Clones files onto **our server disk**
- Consumes **our CPU and RAM** for chunking/embedding
- Stores vectors in **our ChromaDB / Pinecone** (which has its own free tier limits)

A user submitting the Linux kernel repo (70,000+ files) would crash the server and fill the vector DB — blocking all other users.

### Reason 4 — Bot & Abuse Prevention
Without rate limiting, a single bad actor can:
- Write a script hitting `/chat` 10,000 times/hour
- Exhaust Groq's daily quota for all legitimate users
- Fill the vector DB with garbage repos

---

## 2. What We Are Protecting

```
┌─────────────────────────────────────────────────────────┐
│                    RESOURCES TO PROTECT                 │
│                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │  GROQ API   │  │   SERVER    │  │  VECTOR DB  │    │
│  │             │  │             │  │             │    │
│  │ 30 req/min  │  │ CPU / RAM   │  │ ChromaDB    │    │
│  │ 14400 req/d │  │ Disk space  │  │ Pinecone    │    │
│  │ 6000 tok/m  │  │ Bandwidth   │  │ free limits │    │
│  └─────────────┘  └─────────────┘  └─────────────┘    │
└─────────────────────────────────────────────────────────┘
```

---

## 3. Limit Definitions

### 3.1 Repo Ingestion Limits
These run BEFORE cloning starts. Reject invalid repos early.

| Limit | Value | Reason |
|---|---|---|
| Max repo size | 50 MB | Protects disk + RAM during clone |
| Max file count | 500 files | Protects chunking + embedding time |
| Max single file size | 100 KB | Avoids huge generated/minified files |
| Allowed extensions | `.py .js .ts .go .java .rs .md .txt .yaml .json` | Skips binaries, images, lock files |
| Excluded directories | `node_modules/ .git/ dist/ build/ __pycache__/` | Irrelevant to code understanding |
| Max chunks per repo | 3,000 chunks | Protects vector DB storage |
| Max indexing jobs (global) | 5 concurrent | Protects server CPU |

### 3.2 Query / Chat Limits
These run on every `/chat` request.

| Limit | Value | Reason |
|---|---|---|
| Max query length | 500 characters | Prevents prompt injection + token bloat |
| Max context chunks sent to LLM | 5 chunks | Hard caps tokens per LLM call |
| Max tokens per chunk | 400 tokens | Controls context window usage |
| Max total context tokens | 2,000 tokens | ~$0.001 per query on gpt-4o-mini |
| Max conversation history | 10 messages | Prevents memory token blowup |
| Max output tokens | 1,000 tokens | Caps response length |

### 3.3 Per-User Rate Limits (IP-based)
Tracked in Redis with sliding window algorithm.

| Window | Max Requests | Applies To |
|---|---|---|
| Per minute | 5 queries | `/chat` endpoint |
| Per hour | 50 queries | `/chat` endpoint |
| Per day | 100 queries | `/chat` endpoint |
| Per day | 3 repos | `/repos/index` endpoint |
| Per day | 1 large repo (>200 files) | `/repos/index` endpoint |

### 3.4 Global System Limits
Protects Groq quota shared across ALL users.

| Limit | Value | How Enforced |
|---|---|---|
| Global requests/minute | 25 (buffer below Groq's 30) | Redis atomic counter |
| Global tokens/minute | 5,000 (buffer below 6,000) | Redis atomic counter |
| Global requests/day | 10,000 (buffer below 14,400) | Redis daily counter |

---

## 4. Architecture Overview

```
Incoming Request
      │
      ▼
┌─────────────────────────────────┐
│   IP RATE LIMIT MIDDLEWARE      │  ← Runs first, cheapest check
│   (Redis sliding window)        │
└────────────────┬────────────────┘
                 │ pass
                 ▼
┌─────────────────────────────────┐
│   GLOBAL QUOTA MIDDLEWARE       │  ← Checks Groq-level quotas
│   (Redis atomic counters)       │
└────────────────┬────────────────┘
                 │ pass
                 ▼
┌─────────────────────────────────┐
│   REQUEST VALIDATOR             │  ← Query length, repo size
│   (Pydantic + custom guards)    │
└────────────────┬────────────────┘
                 │ pass
                 ▼
┌─────────────────────────────────┐
│   CONTEXT WINDOW GUARD          │  ← Trims chunks before LLM
│   (Token counter + truncator)   │
└────────────────┬────────────────┘
                 │ pass
                 ▼
            LLM / Groq API
```

---

## 5. Core Modules & Functions

### 5.1 `guards/repo_guard.py`

```python
class RepoGuard:
    """
    Validates a GitHub repo BEFORE cloning starts.
    Fails fast to protect server resources.
    """

    MAX_REPO_SIZE_MB = 50
    MAX_FILE_COUNT = 500
    MAX_FILE_SIZE_KB = 100
    ALLOWED_EXTENSIONS = {".py", ".js", ".ts", ".go", ".java", ".rs", ".md", ".txt", ".yaml", ".json"}
    EXCLUDED_DIRS = {"node_modules", ".git", "dist", "build", "__pycache__", ".next", "vendor"}

    def validate_repo_url(self, url: str) -> bool:
        """
        Checks if URL is a valid public GitHub repo.
        Rejects private repos, non-GitHub URLs, raw file URLs.
        """

    def check_repo_size(self, repo_url: str) -> RepoSizeInfo:
        """
        Uses GitHub API to check repo size BEFORE cloning.
        GitHub returns size in KB via /repos/{owner}/{repo} endpoint.
        Raises RepoTooLargeError if exceeds MAX_REPO_SIZE_MB.
        """

    def filter_files(self, all_files: list[Path]) -> list[Path]:
        """
        Filters file list to only allowed extensions.
        Skips files in excluded directories.
        Skips files larger than MAX_FILE_SIZE_KB.
        Returns filtered list with reason log.
        """

    def check_chunk_budget(self, repo_id: str) -> bool:
        """
        Checks if adding this repo would exceed ChromaDB limits.
        Queries current chunk count from vector DB.
        Raises ChunkBudgetExceededError if no space.
        """
```

---

### 5.2 `guards/rate_limiter.py`

```python
class RateLimiter:
    """
    Sliding window rate limiter backed by Redis.
    Uses Redis sorted sets for precise window tracking.
    """

    def __init__(self, redis_client: Redis)

    async def check_ip_limit(
        self,
        ip: str,
        endpoint: str,          # "chat" | "index"
        window: str,             # "minute" | "hour" | "day"
        max_requests: int
    ) -> RateLimitResult:
        """
        Algorithm: Sliding Window with Redis Sorted Set
        
        1. Key: f"ratelimit:{ip}:{endpoint}:{window}"
        2. ZADD current_timestamp to sorted set
        3. ZREMRANGEBYSCORE to remove expired entries
        4. ZCARD to count requests in window
        5. If count > max_requests: raise RateLimitError
        6. Set TTL on key to auto-expire
        
        Returns: RateLimitResult(allowed, remaining, reset_at)
        """

    async def check_global_quota(
        self,
        quota_type: str,         # "requests_per_minute" | "tokens_per_minute" | "requests_per_day"
        increment_by: int = 1
    ) -> GlobalQuotaResult:
        """
        Atomic increment + check for global Groq quota.
        Uses Redis INCR + EXPIRE for simplicity.
        
        Key: f"global_quota:{quota_type}:{current_window}"
        Window for minute quotas: current Unix minute
        Window for day quotas: current UTC date string
        """

    async def get_remaining(self, ip: str, endpoint: str) -> dict:
        """
        Returns remaining quota across all windows.
        Used to populate X-RateLimit-* response headers.
        """
```

---

### 5.3 `guards/context_guard.py`

```python
class ContextWindowGuard:
    """
    Controls exactly how many tokens are sent to the LLM.
    Runs AFTER retrieval, BEFORE LLM call.
    """

    MAX_CONTEXT_TOKENS = 2000
    MAX_CHUNKS = 5
    MAX_CHUNK_TOKENS = 400
    MAX_HISTORY_MESSAGES = 10
    MAX_OUTPUT_TOKENS = 1000

    def __init__(self, tokenizer: tiktoken.Encoding)

    def count_tokens(self, text: str) -> int:
        """
        Counts tokens using tiktoken cl100k_base encoding.
        Works accurately for both OpenAI and Llama-based models.
        """

    def trim_chunks(self, chunks: list[Chunk]) -> list[Chunk]:
        """
        1. Take top MAX_CHUNKS (already ranked by reranker)
        2. Truncate any single chunk exceeding MAX_CHUNK_TOKENS
        3. Accumulate total token count
        4. Stop adding chunks once MAX_CONTEXT_TOKENS reached
        5. Returns trimmed list with token_count metadata
        """

    def trim_history(self, messages: list[Message]) -> list[Message]:
        """
        Keeps only the last MAX_HISTORY_MESSAGES messages.
        Always keeps system prompt regardless.
        Summarizes older history if conversation_summary_enabled.
        """

    def build_prompt(
        self,
        query: str,
        chunks: list[Chunk],
        history: list[Message]
    ) -> PromptBundle:
        """
        Assembles the final prompt sent to LLM.
        Returns token count breakdown:
        {
            system_tokens: int,
            context_tokens: int,
            history_tokens: int,
            query_tokens: int,
            total_tokens: int,
            output_budget: int     # MAX_OUTPUT_TOKENS
        }
        """
```

---

### 5.4 `guards/query_validator.py`

```python
class QueryValidator:
    """
    Validates and sanitizes incoming user queries.
    """

    MAX_QUERY_LENGTH = 500

    def validate(self, query: str) -> ValidatedQuery:
        """
        Checks:
        - Not empty or whitespace only
        - Does not exceed MAX_QUERY_LENGTH
        - Basic prompt injection detection
          (looks for: "ignore previous", "system:", "you are now")
        - Strips leading/trailing whitespace
        Returns sanitized query or raises ValidationError
        """

    def _detect_prompt_injection(self, query: str) -> bool:
        """
        Simple heuristic injection detector.
        Flags suspicious patterns without blocking legitimate queries.
        Logs flagged queries for review.
        """
```

---

## 6. Middleware & Enforcement Points

### 6.1 FastAPI Middleware Stack

```python
# main.py — middleware registered in order (outermost first)

app.add_middleware(IPRateLimitMiddleware)      # 1st: cheapest, reject fast
app.add_middleware(GlobalQuotaMiddleware)      # 2nd: protect Groq quota
app.add_middleware(RequestLoggingMiddleware)   # 3rd: log all requests
```

### 6.2 IPRateLimitMiddleware

```python
class IPRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Runs on EVERY request before it hits any route handler.
    Extracts real IP from X-Forwarded-For (behind proxy/Railway).
    """
    async def dispatch(self, request: Request, call_next):
        ip = self._get_real_ip(request)
        endpoint = self._classify_endpoint(request.url.path)

        if endpoint == "chat":
            await rate_limiter.check_ip_limit(ip, "chat", "minute", max=5)
            await rate_limiter.check_ip_limit(ip, "chat", "hour", max=50)
            await rate_limiter.check_ip_limit(ip, "chat", "day", max=100)

        elif endpoint == "index":
            await rate_limiter.check_ip_limit(ip, "index", "day", max=3)

        response = await call_next(request)
        self._inject_rate_limit_headers(response, ip, endpoint)
        return response
```

### 6.3 GlobalQuotaMiddleware

```python
class GlobalQuotaMiddleware(BaseHTTPMiddleware):
    """
    Tracks global Groq API usage across ALL users.
    Prevents collective overuse of shared free tier.
    """
    async def dispatch(self, request: Request, call_next):
        if self._is_llm_request(request):
            await rate_limiter.check_global_quota("requests_per_minute")
            await rate_limiter.check_global_quota("requests_per_day")
        return await call_next(request)
```

### 6.4 Enforcement in Repo Indexing Route

```python
# routers/repos.py
@router.post("/index")
async def index_repo(payload: IndexRepoRequest, request: Request):
    
    # Step 1: Validate repo URL
    repo_guard.validate_repo_url(payload.repo_url)

    # Step 2: Check repo size via GitHub API BEFORE cloning
    size_info = repo_guard.check_repo_size(payload.repo_url)

    # Step 3: Check concurrent job limit
    if active_jobs_count() >= MAX_CONCURRENT_JOBS:
        raise ServiceBusyError("Too many indexing jobs. Try again in a few minutes.")

    # Step 4: Queue Celery task
    task = index_repo_task.delay(payload.repo_url)
    return {"repo_id": task.id, "status": "queued"}
```

### 6.5 Enforcement in Chat Route

```python
# routers/chat.py
@router.post("/chat")
async def chat(payload: ChatRequest, request: Request):
    
    # Step 1: Validate query
    validated_query = query_validator.validate(payload.query)

    # Step 2: Retrieve chunks
    chunks = retriever.retrieve(validated_query.text, top_k=10)

    # Step 3: Rerank
    chunks = reranker.rerank(validated_query.text, chunks, top_n=5)

    # Step 4: Trim context to token budget  ← KEY GUARD
    trimmed = context_guard.trim_chunks(chunks)
    history = context_guard.trim_history(session.messages)
    prompt = context_guard.build_prompt(validated_query.text, trimmed, history)

    # Step 5: Call LLM with hard max_tokens cap
    response = await llm.agenerate(
        prompt.text,
        max_tokens=context_guard.MAX_OUTPUT_TOKENS   # hard cap
    )

    return ChatResponse(answer=response, sources=trimmed, tokens_used=prompt.total_tokens)
```

---

## 7. Redis Schema

```
# Per-IP sliding window (sorted set)
ratelimit:{ip}:{endpoint}:{window}
  TYPE: Sorted Set
  MEMBER: {timestamp_ms}:{uuid}    ← unique per request
  SCORE: {timestamp_ms}
  TTL: window duration (60s / 3600s / 86400s)

# Global quota counters (simple string)
global_quota:requests_per_minute:{unix_minute}
  TYPE: String (integer)
  TTL: 60 seconds

global_quota:tokens_per_minute:{unix_minute}
  TYPE: String (integer)
  TTL: 60 seconds

global_quota:requests_per_day:{utc_date}
  TYPE: String (integer)
  TTL: 86400 seconds

# Query result cache (optional optimization)
query_cache:{repo_id}:{query_hash}
  TYPE: String (JSON)
  TTL: 3600 seconds (1 hour)
```

---

## 8. Error Responses

All limit violations return structured JSON with helpful messages.

### 429 — Rate Limit Exceeded (User)
```json
{
  "error": "rate_limit_exceeded",
  "message": "You have sent 5 queries this minute. Limit resets in 43 seconds.",
  "limit_type": "per_ip_per_minute",
  "retry_after_seconds": 43,
  "limit": 5,
  "remaining": 0
}
```

### 429 — Global Quota Exhausted
```json
{
  "error": "service_quota_exhausted",
  "message": "DocChat is experiencing high demand. Please try again in a few minutes.",
  "retry_after_seconds": 120
}
```

### 413 — Repo Too Large
```json
{
  "error": "repo_too_large",
  "message": "This repo is 180MB. DocChat supports repos up to 50MB.",
  "repo_size_mb": 180,
  "max_size_mb": 50
}
```

### 422 — Query Too Long
```json
{
  "error": "query_too_long",
  "message": "Your query is 623 characters. Maximum allowed is 500.",
  "query_length": 623,
  "max_length": 500
}
```

### 503 — Server Busy
```json
{
  "error": "service_busy",
  "message": "Too many indexing jobs running. Please try again in a few minutes.",
  "active_jobs": 5,
  "max_concurrent_jobs": 5
}
```

### Response Headers (always included on chat/index routes)
```
X-RateLimit-Limit-Minute: 5
X-RateLimit-Remaining-Minute: 3
X-RateLimit-Limit-Day: 100
X-RateLimit-Remaining-Day: 87
X-RateLimit-Reset: 1718123460
```

---

## 9. Configuration Reference

All limits defined in one place via Pydantic Settings:

```python
# core/config.py

class LimitSettings(BaseSettings):

    # Repo ingestion
    MAX_REPO_SIZE_MB: int = 50
    MAX_FILE_COUNT: int = 500
    MAX_FILE_SIZE_KB: int = 100
    MAX_CHUNKS_PER_REPO: int = 3000
    MAX_CONCURRENT_INDEX_JOBS: int = 5
    ALLOWED_EXTENSIONS: list[str] = [".py", ".js", ".ts", ".go", ".java", ".rs", ".md", ".txt", ".yaml", ".json"]

    # Context window
    MAX_CONTEXT_TOKENS: int = 2000
    MAX_CHUNKS_TO_LLM: int = 5
    MAX_CHUNK_TOKENS: int = 400
    MAX_HISTORY_MESSAGES: int = 10
    MAX_OUTPUT_TOKENS: int = 1000

    # Per-user rate limits
    CHAT_LIMIT_PER_MINUTE: int = 5
    CHAT_LIMIT_PER_HOUR: int = 50
    CHAT_LIMIT_PER_DAY: int = 100
    INDEX_LIMIT_PER_DAY: int = 3

    # Global Groq quota guards
    GLOBAL_REQUESTS_PER_MINUTE: int = 25   # Groq limit: 30
    GLOBAL_TOKENS_PER_MINUTE: int = 5000   # Groq limit: 6000
    GLOBAL_REQUESTS_PER_DAY: int = 10000   # Groq limit: 14400

    # Query validation
    MAX_QUERY_LENGTH: int = 500

    class Config:
        env_file = ".env"

limits = LimitSettings()
```

---

## 10. Future: Tiered Usage Plans

When DocChat grows, limits become the foundation for monetization:

| Tier | Price | Queries/Day | Repos | Notes |
|---|---|---|---|---|
| **Free** | $0 | 100 | 3/day | IP-based limits |
| **Dev** | $9/mo | 1,000 | 20/day | API key, larger repos |
| **Pro** | $29/mo | 10,000 | Unlimited | Priority queue, private repos |
| **Self-Host** | Free | Unlimited | Unlimited | Bring your own API key |

The Self-Host tier is the open source angle — users run locally with their own Groq/OpenAI key, bypassing all server limits. This is a powerful community growth lever.

---

*DocChat Token Limit & Rate Guard PRD v1.0*
*To be integrated into main PRD after review.*
