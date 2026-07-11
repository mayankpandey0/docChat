import re
import httpx
from pathlib import Path
from typing import List, Set, Dict, Any
from app.core.config import limits

class RepoValidationError(ValueError):
    """Raised when repository validation fails."""
    pass

class RepoTooLargeError(RepoValidationError):
    """Raised when repository exceeds size limits."""
    pass

class ChunkBudgetExceededError(RepoValidationError):
    """Raised when chunk budget is exceeded."""
    pass

class RepoGuard:
    """
    Validates a GitHub repo BEFORE cloning starts.
    Fails fast to protect server resources.
    """

    GITHUB_URL_PATTERN = re.compile(
        r"^https?://(?:www\.)?github\.com/([a-zA-Z0-9_-]+)/([a-zA-Z0-9_\.-]+?)(?:\.git)?/?$"
    )

    def __init__(self):
        self.allowed_extensions: Set[str] = set(limits.ALLOWED_EXTENSIONS)
        self.excluded_dirs: Set[str] = set(limits.EXCLUDED_DIRS)
        self.max_repo_size_mb: int = limits.MAX_REPO_SIZE_MB
        self.max_file_size_kb: int = limits.MAX_FILE_SIZE_KB

    def parse_github_url(self, url: str) -> tuple[str, str]:
        """
        Parses GitHub URL into owner and repo name.
        Raises RepoValidationError if format is invalid.
        """
        match = self.GITHUB_URL_PATTERN.match(url.strip())
        if not match:
            raise RepoValidationError(
                f"Invalid GitHub URL: '{url}'. Only public GitHub repository URLs are supported."
            )
        return match.group(1), match.group(2)

    def validate_repo_url(self, url: str) -> bool:
        """
        Validates GitHub URL syntax.
        """
        self.parse_github_url(url)
        return True

    def check_repo_size(self, repo_url: str) -> Dict[str, Any]:
        """
        Uses GitHub API to check repo size BEFORE cloning.
        GitHub returns size in KB via /repos/{owner}/{repo} endpoint.
        Raises RepoTooLargeError if exceeds MAX_REPO_SIZE_MB.
        """
        owner, repo = self.parse_github_url(repo_url)
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        
        headers = {}
        if limits.GITHUB_TOKEN:
            headers["Authorization"] = f"token {limits.GITHUB_TOKEN}"

        try:
            with httpx.Client() as client:
                response = client.get(api_url, headers=headers, timeout=10.0)
                if response.status_code == 404:
                    raise RepoValidationError(
                        f"Repository not found or is private: '{repo_url}'."
                    )
                elif response.status_code == 403:
                    # Rate limit or forbidden - warning only, fallback to letting clone proceed
                    # since we don't want rate limit to block user usage completely
                    return {"size_kb": 0, "status_code": 403, "warning": "GitHub API rate limit hit. Skipping size pre-check."}
                
                response.raise_for_status()
                data = response.json()
                size_kb = data.get("size", 0)
                size_mb = size_kb / 1024.0

                if size_mb > self.max_repo_size_mb:
                    raise RepoTooLargeError(
                        f"Repository size ({size_mb:.2f} MB) exceeds maximum allowed limit of {self.max_repo_size_mb} MB."
                    )
                return {"size_kb": size_kb, "size_mb": size_mb, "status_code": response.status_code}
        except httpx.HTTPError as e:
            # General networking issue or API change - log and let cloning proceed, it will fail during download if too large
            return {"size_kb": 0, "error": str(e), "warning": "GitHub API query failed. Proceeding with clone."}

    def filter_files(self, all_files: List[Path], base_dir: Path) -> List[Path]:
        """
        Filters file list to only allowed extensions.
        Skips files in excluded directories.
        Skips files larger than MAX_FILE_SIZE_KB.
        Returns filtered list of paths.
        """
        filtered_files = []
        for file_path in all_files:
            try:
                # Resolve relative path for directory checking
                rel_path = file_path.relative_to(base_dir)
            except ValueError:
                rel_path = file_path

            # Check if file is in excluded directory
            if any(part in self.excluded_dirs for part in rel_path.parts):
                continue

            # Check file extension
            if file_path.suffix not in self.allowed_extensions:
                continue

            # Check file size (local file check)
            try:
                file_size_kb = file_path.stat().st_size / 1024.0
                if file_size_kb > self.max_file_size_kb:
                    continue
            except OSError:
                continue

            filtered_files.append(file_path)

        return filtered_files

    def check_chunk_budget(self, current_chunk_count: int, incoming_chunk_count: int) -> bool:
        """
        Checks if adding this repo would exceed ChromaDB limits.
        Raises ChunkBudgetExceededError if no space.
        """
        total = current_chunk_count + incoming_chunk_count
        if total > limits.MAX_CHUNKS_PER_REPO:
            raise ChunkBudgetExceededError(
                f"Adding {incoming_chunk_count} chunks would exceed the maximum repository chunk limit of {limits.MAX_CHUNKS_PER_REPO} chunks (Current: {current_chunk_count})."
            )
        return True

repo_guard = RepoGuard()
