import pytest
from pathlib import Path
from backend.app.ingestion.file_parser import FileParser, ParsedFile
from backend.app.ingestion.chunker import CodeAwareChunker

def test_file_parser_metadata(tmp_path):
    base_dir = tmp_path / "repo"
    base_dir.mkdir()
    
    python_file = base_dir / "main.py"
    python_file.write_text("def hello():\n    print('world')")
    
    parser = FileParser()
    parsed = parser.parse(python_file, base_dir)
    
    assert parsed is not None
    assert parsed.metadata.language == "python"
    assert parsed.metadata.relative_path == "main.py"
    assert parsed.metadata.file_size_kb > 0
    assert parsed.content == "def hello():\n    print('world')"


def test_file_parser_unsupported_extension(tmp_path):
    base_dir = tmp_path / "repo"
    base_dir.mkdir()
    
    img_file = base_dir / "logo.png"
    img_file.write_text("some-binary")
    
    parser = FileParser()
    parsed = parser.parse(img_file, base_dir)
    assert parsed is None


def test_code_aware_chunker_splitting(tmp_path):
    base_dir = tmp_path / "repo"
    base_dir.mkdir()
    
    python_code = (
        "class CodeRunner:\n"
        "    def run(self):\n"
        "        pass\n\n"
        "def main():\n"
        "    runner = CodeRunner()\n"
        "    runner.run()\n"
    )
    
    python_file = base_dir / "main.py"
    python_file.write_text(python_code)
    
    parser = FileParser()
    parsed = parser.parse(python_file, base_dir)
    
    # We configure a small chunk_size to force a split
    chunker = CodeAwareChunker(chunk_size=60, chunk_overlap=10)
    chunks = chunker.chunk(parsed)
    
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.language == "python"
        assert chunk.file_path == "main.py"
        # Start and end lines should be resolved
        assert chunk.start_line >= 1
        assert chunk.end_line >= chunk.start_line


def test_line_number_resolution():
    content = (
        "line 1\n"
        "line 2\n"
        "line 3\n"
        "line 4\n"
        "line 5\n"
    )
    
    chunker = CodeAwareChunker()
    
    # Substring found exactly
    start, end = chunker._find_lines(content, "line 3\nline 4")
    assert start == 3
    assert end == 4
    
    # Substring not found exactly, matching first line
    start, end = chunker._find_lines(content, "line 2\nother altered text")
    assert start == 2
    assert end == 3
