import logging
from pathlib import Path
from typing import List, Tuple
from langchain_text_splitters import RecursiveCharacterTextSplitter, Language
from app.guards.context_guard import Chunk
from app.ingestion.file_parser import ParsedFile

logger = logging.getLogger(__name__)

class CodeAwareChunker:
    """
    Intelligent chunking that respects code boundaries.
    """

    LANGUAGE_MAP = {
        "python": Language.PYTHON,
        "javascript": Language.JS,
        "typescript": Language.TS,
        "go": Language.GO,
        "java": Language.JAVA,
        "rust": Language.RUST,
    }

    def __init__(self, chunk_size: int = 1200, chunk_overlap: int = 200):
        # We target a size below limits.MAX_CHUNK_TOKENS (400 tokens, approx 1600 chars).
        # Chunks size of 1200 characters with 200 characters overlap fits well.
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        # Generic text splitter fallback
        self.generic_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap
        )

    def _get_splitter_for_language(self, language: str) -> RecursiveCharacterTextSplitter:
        """
        Returns a splitter customized for the code language syntax.
        """
        lang = self.LANGUAGE_MAP.get(language)
        if lang:
            try:
                return RecursiveCharacterTextSplitter.from_language(
                    language=lang,
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap
                )
            except Exception as e:
                logger.warning(f"Could not load language splitter for {language}: {e}")
        
        return self.generic_splitter

    def chunk(self, parsed_file: ParsedFile) -> List[Chunk]:
        """
        Chunks a parsed file and returns a list of Chunk objects.
        """
        content = parsed_file.content
        if not content.strip():
            return []

        language = parsed_file.metadata.language
        splitter = self._get_splitter_for_language(language)

        try:
            texts = splitter.split_text(content)
        except Exception as e:
            logger.error(f"Error splitting text for {parsed_file.metadata.relative_path}: {e}")
            # Fallback to generic splitter if language-specific splitter failed
            texts = self.generic_splitter.split_text(content)

        chunks = []
        for i, text in enumerate(texts):
            start_line, end_line = self._find_lines(content, text)
            
            chunk = Chunk(
                content=text,
                file_path=parsed_file.metadata.relative_path,
                start_line=start_line,
                end_line=end_line,
                language=language,
                chunk_type="function" if language in self.LANGUAGE_MAP else "prose",
                metadata={
                    "chunk_index": i,
                    "file_size_kb": parsed_file.metadata.file_size_kb,
                    "last_modified": parsed_file.metadata.last_modified
                }
            )
            chunks.append(chunk)

        return chunks

    def _find_lines(self, original_content: str, chunk_content: str) -> Tuple[int, int]:
        """
        Finds the start and end line numbers of a chunk in the original file.
        Returns a 1-indexed (start_line, end_line) tuple.
        """
        # Attempt to locate the exact substring
        idx = original_content.find(chunk_content)
        if idx != -1:
            start_line = original_content[:idx].count("\n") + 1
            end_line = start_line + chunk_content.count("\n")
            return start_line, end_line

        # Fallback: look for the first non-empty line of the chunk
        chunk_lines = [line.strip() for line in chunk_content.split("\n") if line.strip()]
        if not chunk_lines:
            return 1, 1

        first_line = chunk_lines[0]
        # Search for this line in the original file
        idx = original_content.find(first_line)
        if idx != -1:
            start_line = original_content[:idx].count("\n") + 1
            end_line = start_line + chunk_content.count("\n")
            return start_line, end_line

        return 1, 1
