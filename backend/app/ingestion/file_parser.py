import os
import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

@dataclass
class FileMetadata:
    language: str
    file_size_kb: float
    last_modified: float
    relative_path: str

@dataclass
class ParsedFile:
    content: str
    metadata: FileMetadata
    file_path: Path

class FileParser:
    """
    Reads files and extracts structured content and metadata.
    """

    EXTENSION_MAP = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".jsx": "javascript",
        ".go": "go",
        ".java": "java",
        ".rs": "rust",
        ".md": "markdown",
        ".txt": "text",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".json": "json"
    }

    def extract_metadata(self, file_path: Path, base_dir: Path) -> FileMetadata:
        """
        Extracts metadata: language, file_size_kb, last_modified, relative_path.
        """
        suffix = file_path.suffix.lower()
        language = self.EXTENSION_MAP.get(suffix, "unknown")

        try:
            stat_info = file_path.stat()
            file_size_kb = stat_info.st_size / 1024.0
            last_modified = stat_info.st_mtime
        except OSError as e:
            logger.warning(f"Could not read stat for {file_path}: {e}")
            file_size_kb = 0.0
            last_modified = 0.0

        try:
            relative_path = str(file_path.relative_to(base_dir)).replace("\\", "/")
        except ValueError:
            relative_path = str(file_path).replace("\\", "/")

        return FileMetadata(
            language=language,
            file_size_kb=file_size_kb,
            last_modified=last_modified,
            relative_path=relative_path
        )

    def parse(self, file_path: Path, base_dir: Path) -> Optional[ParsedFile]:
        """
        Reads files and returns a ParsedFile.
        Handles text decoding errors by falling back gracefully.
        """
        if not file_path.exists() or not file_path.is_file():
            return None

        # Determine metadata first
        metadata = self.extract_metadata(file_path, base_dir)

        # Skip files with unknown extensions just to be safe (should already be filtered, but double guard)
        if metadata.language == "unknown":
            return None

        try:
            # Attempt decoding with utf-8, fallback to replacing bad characters to prevent crash
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            
            return ParsedFile(
                content=content,
                metadata=metadata,
                file_path=file_path
            )
        except Exception as e:
            logger.error(f"Failed to read file content for {file_path}: {e}")
            return None
