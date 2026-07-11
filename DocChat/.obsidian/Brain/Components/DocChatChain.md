# DocChatChain

`DocChatChain` is the central coordinator of the RAG pipeline, taking queries, calling retrieval/reranking routines, enforcing token safety, and invoking LLM APIs.

- **File Path**: [qa_chain.py](file:///c:/docChat/backend/app/retrieval/qa_chain.py)
- **Module**: [[RAG & Retrieval Engine]]

## Class Definition

```python
class DocChatChain:
    def __init__(self, retriever: Optional[HybridRetriever] = None, reranker: Optional[CrossEncoderReranker] = None)
    def invoke(self, repo_id: str, query: str, history: List[Message] = None) -> Dict[str, Any]
    def _generate_mock_answer(self, query: str, chunks: List[Chunk]) -> str
```

## How It Works

1. **Client Selection**: Attempts to initialize the LLM client by checking for API keys in the following priority:
   - **Groq API**: If `GROQ_API_KEY` is present, it uses `openai.OpenAI` pointing to the Groq endpoints, defaulting to `llama3-8b-8192`.
   - **OpenAI API**: If `OPENAI_API_KEY` is present, it uses standard OpenAI client calls, defaulting to `gpt-4o-mini`.
   - **Mock Mode**: If no keys exist, it switches to Mock Mode.
2. **Pipeline Execution Flow**:
   - **Step 1: Input Validation**: Validates the query via [[QueryValidator]].
   - **Step 2: Retrieval**: Invokes [[HybridRetriever]] to return the top 10 chunks.
   - **Step 3: Reranking**: Re-orders and filters retrieved chunks to the top $N$ via [[CrossEncoderReranker]].
   - **Step 4: Token Trimming**: Trims history and context chunks via [[ContextWindowGuard]].
   - **Step 5: Prompt Construction**: Builds the prompt bundle via [[ContextWindowGuard]].
   - **Step 6: LLM Completion**: Calls the LLM using a low temperature setting (0.1) for high factuality, returning the answer, source metadata list, token counts, and execution latency.
3. **Mock Mode Fallback**: Generates a detailed Markdown guide explaining that the system is running offline, outlining exactly what query was requested and listing the code blocks and file paths that would have been submitted to the LLM.

## Relational Links
- [[RAG & Retrieval Engine]]
- [[HybridRetriever]]
- [[CrossEncoderReranker]]
- [[ContextWindowGuard]]
- [[QueryValidator]]
