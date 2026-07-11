import os
from typing import List
from pydantic_settings import BaseSettings
from pydantic import Field
from dotenv import load_dotenv

# Load env file if it exists
load_dotenv()

class LimitSettings(BaseSettings):
    # Ingestion limits
    MAX_REPO_SIZE_MB: int = 50
    MAX_FILE_COUNT: int = 500
    MAX_FILE_SIZE_KB: int = 100
    MAX_CHUNKS_PER_REPO: int = 3000
    MAX_CONCURRENT_INDEX_JOBS: int = 5
    ALLOWED_EXTENSIONS: List[str] = [
        ".py", ".js", ".ts", ".go", ".java", ".rs", ".md", ".txt", ".yaml", ".json"
    ]
    EXCLUDED_DIRS: List[str] = [
        "node_modules", ".git", "dist", "build", "__pycache__", ".next", "vendor", "target"
    ]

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

    # API Keys & Connections
    OPENAI_API_KEY: str = Field(default="", env="OPENAI_API_KEY")
    GROQ_API_KEY: str = Field(default="", env="GROQ_API_KEY")
    GITHUB_TOKEN: str = Field(default="", env="GITHUB_TOKEN")
    
    DATABASE_URL: str = Field(default="sqlite:///./docchat.db", env="DATABASE_URL")
    REDIS_URL: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    CHROMA_PERSIST_DIR: str = Field(default="./chromadb_store", env="CHROMA_PERSIST_DIR")

    class Config:
        env_file = ".env"
        extra = "ignore"

limits = LimitSettings()
