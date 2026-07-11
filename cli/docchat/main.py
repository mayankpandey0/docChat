import os
import sys
import asyncio
import logging
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console
from rich.status import Status
from rich.table import Table

# Add backend path to sys.path to allow imports from app
backend_dir = str(Path(__file__).resolve().parents[2] / "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.core.config import limits
from app.guards.repo_guard import repo_guard, RepoValidationError
from app.guards.query_validator import query_validator, QueryValidationError
from app.ingestion.git_loader import GitRepoLoader
from app.ingestion.file_parser import FileParser
from app.ingestion.chunker import CodeAwareChunker
from app.ingestion.embedder import Embedder
from app.retrieval.retriever import HybridRetriever
from app.retrieval.qa_chain import DocChatChain

app = typer.Typer(help="DocChat CLI — Chat with any GitHub repository locally.")
console = Console()

# Configure logging to a file so it doesn't clutter CLI stdout
log_file = Path("docchat_cli.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.FileHandler(log_file, encoding="utf-8")]
)

def normalize_repo_id(repo_name_or_url: str) -> str:
    """
    Normalizes a GitHub URL or a username/repo string into a clean database identifier.
    """
    repo_str = repo_name_or_url.strip()
    if repo_str.startswith("http://") or repo_str.startswith("https://"):
        try:
            owner, repo = repo_guard.parse_github_url(repo_str)
            return f"{owner}_{repo}".lower()
        except Exception:
            pass
            
    # Remove git prefix/suffix
    repo_str = repo_str.replace("git@github.com:", "").replace(".git", "")
    return repo_str.replace("/", "_").replace(".", "_").lower()


async def async_index(repo_url: str):
    """
    Asynchronous indexing worker.
    """
    # 1. Validate
    try:
        repo_guard.validate_repo_url(repo_url)
    except RepoValidationError as e:
        console.print(f"[bold red]Validation Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    owner, repo_name = repo_guard.parse_github_url(repo_url)
    repo_id = f"{owner}_{repo_name}".lower()

    # 2. Check Size API
    with console.status("[bold blue]Querying GitHub API for repository metadata...[/bold blue]") as status:
        size_info = repo_guard.check_repo_size(repo_url)
        if "warning" in size_info:
            console.print(f"[yellow]Warning: {size_info['warning']}[/yellow]")
        else:
            console.print(f"✓ Repository size checked: {size_info.get('size_mb', 0):.2f} MB")

    # 3. Clone
    loader = GitRepoLoader(repo_url)
    clone_path = None
    try:
        with console.status("[bold blue]Cloning repository (shallow)...[/bold blue]") as status:
            clone_path = loader.clone()
        console.print("✓ Cloned repository successfully.")
    except Exception as e:
        console.print(f"[bold red]Cloning Failed:[/bold red] {e}")
        raise typer.Exit(code=1)

    try:
        # 4. Parse
        with console.status("[bold blue]Parsing repository files...[/bold blue]") as status:
            parser = FileParser()
            all_files = loader.get_files()
            
            # Filter files using repo_guard
            filtered_paths = repo_guard.filter_files(all_files, clone_path)
            
            parsed_files = []
            for path in filtered_paths:
                parsed = parser.parse(path, clone_path)
                if parsed:
                    parsed_files.append(parsed)
                    
        console.print(f"✓ Parsed {len(parsed_files)} matching files (skipped {len(all_files) - len(parsed_files)} files).")

        # 5. Chunk
        with console.status("[bold blue]Segmenting code into chunks...[/bold blue]") as status:
            chunker = CodeAwareChunker()
            all_chunks = []
            for pf in parsed_files:
                all_chunks.extend(chunker.chunk(pf))
                
        console.print(f"✓ Chunked into {len(all_chunks)} code/prose segments.")

        # 6. Check budget limits
        # Retrieve current count from ChromaDB
        retriever = HybridRetriever()
        current_chunk_data = retriever.collection.get(
            where={"repo_id": repo_id},
            include=[]
        )
        current_count = len(current_chunk_data.get("ids", []))
        
        try:
            repo_guard.check_chunk_budget(current_count, len(all_chunks))
        except RepoValidationError as e:
            console.print(f"[bold red]Budget Exceeded:[/bold red] {e}")
            raise typer.Exit(code=1)

        # 7. Embed
        with console.status("[bold blue]Generating embeddings (this may take a few seconds)...[/bold blue]") as status:
            embedder = Embedder()
            embeddings = await embedder.embed_chunks(all_chunks)
            
        console.print(f"✓ Generated {len(embeddings)} vector embeddings.")

        # 8. Store in ChromaDB
        with console.status("[bold blue]Writing to local ChromaDB index...[/bold blue]") as status:
            # Delete existing index for this repo first to prevent duplicate entries
            retriever.collection.delete(where={"repo_id": repo_id})
            
            ids = [f"{repo_id}_chunk_{i:04d}" for i in range(len(all_chunks))]
            documents = [chunk.content for chunk in all_chunks]
            metadatas = [
                {
                    "repo_id": repo_id,
                    "file_path": chunk.file_path,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "language": chunk.language,
                    "chunk_type": chunk.chunk_type,
                    "repo_url": repo_url
                }
                for chunk in all_chunks
            ]
            
            retriever.collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
            
        console.print(f"[bold green]✓ Ready![/bold green] Repository indexed. Run: [cyan]docchat ask \"question\" --repo {repo_url}[/cyan]")

    finally:
        # Clean up temporary folders
        loader.cleanup()


@app.command()
def index(repo_url: str = typer.Argument(..., help="GitHub repository URL (e.g. https://github.com/fastapi/fastapi)")):
    """
    Clones and indexes a GitHub repository.
    """
    asyncio.run(async_index(repo_url))


@app.command()
def ask(
    question: str = typer.Argument(..., help="The question you want to ask about the repository"),
    repo: str = typer.Option(..., "--repo", "-r", help="Repository URL, name (owner/repo), or local index key")
):
    """
    Ask a question about an indexed repository.
    """
    repo_id = normalize_repo_id(repo)
    
    # Check if repo is indexed
    retriever = HybridRetriever()
    existing = retriever.collection.get(
        where={"repo_id": repo_id},
        limit=1,
        include=[]
    )
    
    if not existing or not existing.get("ids"):
        console.print(f"[bold red]Error:[/bold red] Repository '{repo}' is not indexed yet. Run: [cyan]docchat index <url>[/cyan]")
        raise typer.Exit(code=1)

    try:
        query_validator.validate(question)
    except QueryValidationError as e:
        console.print(f"[bold red]Query Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    with console.status("[bold blue]Searching repository & invoking LLM...[/bold blue]"):
        try:
            chain = DocChatChain(retriever=retriever)
            result = chain.invoke(repo_id, question)
        except Exception as e:
            console.print(f"[bold red]RAG Execution Failed:[/bold red] {e}")
            raise typer.Exit(code=1)

    console.print("\n[bold purple]◆ DocChat[/bold purple]")
    console.print(result["answer"])
    console.print()
    
    if result.get("sources"):
        console.print("[bold]Sources:[/bold]")
        for src in result["sources"]:
            console.print(f" → [cyan]{src['file']}[/cyan] (lines {src['lines'][0]}–{src['lines'][1]})")
        console.print()
        
    console.print(f"[dim]Latency: {result['latency_ms']}ms | Estimated Prompt Tokens: {result['tokens_used']}[/dim]")


@app.command()
def list_repos():
    """
    Lists all locally indexed repositories.
    """
    retriever = HybridRetriever()
    # Fetch all metadatas to collect unique repos
    all_data = retriever.collection.get(include=["metadatas"])
    
    if not all_data or not all_data.get("metadatas"):
        console.print("No repositories have been indexed yet. Run: [cyan]docchat index <url>[/cyan]")
        return

    # Count chunks per repo
    repo_counts = {}
    repo_urls = {}
    for meta in all_data["metadatas"]:
        repo_id = meta.get("repo_id")
        repo_url = meta.get("repo_url", "N/A")
        if repo_id:
            repo_counts[repo_id] = repo_counts.get(repo_id, 0) + 1
            repo_urls[repo_id] = repo_url

    table = Table(title="Indexed Repositories")
    table.add_column("Index Key", style="cyan")
    table.add_column("GitHub URL", style="green")
    table.add_column("Segments Indexed", justify="right", style="magenta")

    for r_id, count in repo_counts.items():
        table.add_row(r_id, repo_urls.get(r_id, "N/A"), str(count))

    console.print(table)


@app.command()
def clear(repo: str = typer.Argument(..., help="Repository name, URL, or local index key to delete")):
    """
    Deletes the local index for a specific repository.
    """
    repo_id = normalize_repo_id(repo)
    retriever = HybridRetriever()
    
    existing = retriever.collection.get(
        where={"repo_id": repo_id},
        limit=1,
        include=[]
    )
    
    if not existing or not existing.get("ids"):
        console.print(f"[bold yellow]Warning:[/bold yellow] No index found for '{repo}'.")
        return
        
    retriever.collection.delete(where={"repo_id": repo_id})
    console.print(f"✓ Deleted index for repository '{repo_id}' from ChromaDB.")


if __name__ == "__main__":
    app()
