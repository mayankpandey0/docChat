import time
import logging
from typing import List, Dict, Any, AsyncIterator
import openai
from app.core.config import limits
from app.guards.query_validator import query_validator
from app.guards.context_guard import context_guard, Message, Chunk
from app.retrieval.retriever import HybridRetriever
from app.retrieval.reranker import CrossEncoderReranker

logger = logging.getLogger(__name__)

class DocChatChain:
    """
    Main RAG chain: validation → retrieval → reranking → context trimming → LLM generation
    """

    def __init__(self, retriever: Optional[HybridRetriever] = None, reranker: Optional[CrossEncoderReranker] = None):
        self.retriever = retriever if retriever else HybridRetriever()
        self.reranker = reranker if reranker else CrossEncoderReranker()
        
        # Configure the client based on available API keys
        self.client = None
        self.model = "gpt-4o-mini"
        
        if limits.GROQ_API_KEY:
            # Groq uses OpenAI-compatible endpoint
            self.client = openai.OpenAI(
                api_key=limits.GROQ_API_KEY,
                base_url="https://api.groq.com/openai/v1"
            )
            self.model = "llama3-8b-8192" # Default fast Groq model
            logger.info("Using Groq API with Llama3 model.")
        elif limits.OPENAI_API_KEY:
            self.client = openai.OpenAI(
                api_key=limits.OPENAI_API_KEY
            )
            self.model = "gpt-4o-mini"
            logger.info("Using OpenAI API with gpt-4o-mini model.")
        else:
            logger.warning("No GROQ_API_KEY or OPENAI_API_KEY found in config. Using Mock LLM mode.")

    def invoke(self, repo_id: str, query: str, history: List[Message] = None) -> Dict[str, Any]:
        """
        Runs the full RAG pipeline and returns the answer, source citations, and latency.
        """
        start_time = time.time()
        
        # 1. Validate query
        sanitized_query = query_validator.validate(query)
        
        # 2. Retrieve chunks (Hybrid retrieval)
        retrieved = self.retriever.retrieve(repo_id, sanitized_query, top_k=10)
        
        # 3. Rerank chunks
        reranked = self.reranker.rerank(sanitized_query, retrieved, top_n=limits.MAX_CHUNKS_TO_LLM)
        
        # 4. Trim context & history to token budgets
        trimmed_chunks = context_guard.trim_chunks(reranked)
        trimmed_history = context_guard.trim_history(history or [])
        
        # 5. Build final LLM prompt
        prompt_bundle = context_guard.build_prompt(sanitized_query, trimmed_chunks, trimmed_history)
        
        # Assemble sources metadata for output
        sources = [
            {
                "file": chunk.file_path,
                "lines": [chunk.start_line, chunk.end_line],
                "snippet": chunk.content[:150] + "..." if len(chunk.content) > 150 else chunk.content
            }
            for chunk in trimmed_chunks
        ]

        if not self.client:
            # Mock mode: return detailed summary of what would have happened
            latency_ms = int((time.time() - start_time) * 1000)
            mock_answer = self._generate_mock_answer(sanitized_query, trimmed_chunks)
            return {
                "answer": mock_answer,
                "sources": sources,
                "tokens_used": prompt_bundle.token_metadata["total_tokens"],
                "latency_ms": latency_ms,
                "mock_mode": True
            }

        # 6. Call LLM
        try:
            # Convert messages structure for chat completions
            chat_messages = [{"role": "system", "content": prompt_bundle.system_prompt}]
            
            # Add conversation history
            for msg in trimmed_history:
                chat_messages.append({"role": msg.role, "content": msg.content})
                
            # Add current user request with context
            # We construct the message by passing the context-assembled prompt
            chat_messages.append({
                "role": "user",
                # Pass the exact prompt constructed by context guard containing the code context
                "content": f"Context files:\n{prompt_bundle.context_text}\n\nQuestion: {prompt_bundle.query_text}"
            })
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=chat_messages,
                max_tokens=limits.MAX_OUTPUT_TOKENS,
                temperature=0.1 # Low temperature for factual code answers
            )
            
            answer = response.choices[0].message.content
            latency_ms = int((time.time() - start_time) * 1000)
            
            return {
                "answer": answer,
                "sources": sources,
                "tokens_used": response.usage.total_tokens if response.usage else prompt_bundle.token_metadata["total_tokens"],
                "latency_ms": latency_ms
            }
        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            raise RuntimeError(f"Failed to query LLM API: {e}") from e

    def _generate_mock_answer(self, query: str, chunks: List[Chunk]) -> str:
        """
        Generates a informative response when API keys are missing.
        """
        lines = [
            "### ⚠️ No LLM API Key Configured",
            "DocChat is running in **Mock LLM Mode** because neither `GROQ_API_KEY` nor `OPENAI_API_KEY` was found in your `.env` file.",
            "",
            "If an API key had been configured, DocChat would have submitted the context below to the LLM.",
            "",
            f"**User Question:** *\"{query}\"*",
            "",
            "#### Retrieved Code Chunks:",
        ]
        
        if not chunks:
            lines.append("No matching code chunks were retrieved for this query.")
        else:
            for i, chunk in enumerate(chunks):
                lines.extend([
                    f"**Source {i+1}:** `{chunk.file_path}` (Lines {chunk.start_line}-{chunk.end_line})",
                    "```" + chunk.language,
                    chunk.content[:300] + ("\n... [remaining snippet truncated in preview]" if len(chunk.content) > 300 else ""),
                    "```",
                    ""
                ])
                
        lines.extend([
            "---",
            "**To activate live answers:**",
            "1. Create a `.env` file in the workspace root.",
            "2. Add your key: `OPENAI_API_KEY=your-key` or `GROQ_API_KEY=your-key`.",
            "3. Restart the application."
        ])
        
        return "\n".join(lines)
