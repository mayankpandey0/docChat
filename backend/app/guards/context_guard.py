import tiktoken
from dataclasses import dataclass, field
from typing import List, Dict, Any, Tuple
from app.core.config import limits

@dataclass
class Chunk:
    content: str
    file_path: str
    start_line: int
    end_line: int
    language: str
    chunk_type: str = "prose"
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Message:
    role: str          # "system" | "user" | "assistant"
    content: str

@dataclass
class PromptBundle:
    text: str
    system_prompt: str
    context_text: str
    history_text: str
    query_text: str
    token_metadata: Dict[str, int]

class ContextWindowGuard:
    """
    Controls exactly how many tokens are sent to the LLM.
    Runs AFTER retrieval, BEFORE LLM call.
    """

    SYSTEM_PROMPT = (
        "You are DocChat, an expert code assistant.\n"
        "Answer questions strictly based on the provided code context.\n"
        "Always cite the source file and line numbers in your answers.\n"
        "If you don't know, say so — never hallucinate code.\n"
    )

    def __init__(self):
        try:
            self.tokenizer = tiktoken.get_encoding("cl100k_base")
        except Exception:
            # Fallback if offline or tiktoken fails
            self.tokenizer = None
        
        self.max_context_tokens = limits.MAX_CONTEXT_TOKENS
        self.max_chunks = limits.MAX_CHUNKS_TO_LLM
        self.max_chunk_tokens = limits.MAX_CHUNK_TOKENS
        self.max_history = limits.MAX_HISTORY_MESSAGES
        self.max_output_tokens = limits.MAX_OUTPUT_TOKENS

    def count_tokens(self, text: str) -> int:
        """
        Counts tokens using tiktoken cl100k_base encoding.
        Fallback to character count / 4 approximation if tiktoken is unavailable.
        """
        if not text:
            return 0
        if self.tokenizer:
            try:
                return len(self.tokenizer.encode(text))
            except Exception:
                pass
        return len(text) // 4

    def trim_chunks(self, chunks: List[Chunk]) -> List[Chunk]:
        """
        1. Take top MAX_CHUNKS (already ranked by reranker)
        2. Truncate any single chunk exceeding MAX_CHUNK_TOKENS
        3. Accumulate total token count
        4. Stop adding chunks once MAX_CONTEXT_TOKENS reached
        5. Returns trimmed list of Chunks.
        """
        trimmed_chunks = []
        total_tokens = 0

        # Take up to MAX_CHUNKS
        candidate_chunks = chunks[:self.max_chunks]

        for chunk in candidate_chunks:
            content = chunk.content
            tokens = self.count_tokens(content)

            # Truncate single chunk if it exceeds max_chunk_tokens
            if tokens > self.max_chunk_tokens:
                # Approximate character truncation (4 characters per token)
                char_limit = self.max_chunk_tokens * 4
                content = content[:char_limit] + "\n...[Truncated due to token limits]..."
                tokens = self.count_tokens(content)

            # Check if adding this chunk exceeds max_context_tokens
            if total_tokens + tokens > self.max_context_tokens:
                # If we have space, we could try to partially add it, but it is safer to
                # stop adding chunks to avoid blowing past the hard context limits
                break

            # Create a new chunk object with the potentially truncated content
            trimmed_chunk = Chunk(
                content=content,
                file_path=chunk.file_path,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                language=chunk.language,
                chunk_type=chunk.chunk_type,
                metadata=chunk.metadata
            )
            trimmed_chunks.append(trimmed_chunk)
            total_tokens += tokens

        return trimmed_chunks

    def trim_history(self, messages: List[Message]) -> List[Message]:
        """
        Keeps only the last MAX_HISTORY_MESSAGES messages.
        Always filters to ensure system prompts are handled properly.
        """
        # Exclude system prompts from this count, we will append the system prompt separately
        user_assistant_messages = [m for m in messages if m.role != "system"]
        
        # Keep last MAX_HISTORY_MESSAGES
        trimmed = user_assistant_messages[-self.max_history:]
        return trimmed

    def build_prompt(
        self,
        query: str,
        chunks: List[Chunk],
        history: List[Message]
    ) -> PromptBundle:
        """
        Assembles the final prompt sent to LLM.
        Returns PromptBundle containing full text and token count breakdown.
        """
        # Format the context chunks
        context_parts = []
        for i, chunk in enumerate(chunks):
            context_parts.append(
                f"--- Source {i+1}: {chunk.file_path} (Lines {chunk.start_line}-{chunk.end_line}) ---\n"
                f"{chunk.content}\n"
            )
        context_text = "\n".join(context_parts)

        # Format history
        history_parts = []
        for msg in history:
            role_prefix = "User" if msg.role == "user" else "Assistant"
            history_parts.append(f"{role_prefix}: {msg.content}")
        history_text = "\n".join(history_parts)

        # Build final prompt text
        # We supply the system prompt, context files, history, and then the user query.
        full_text_parts = [
            f"System: {self.SYSTEM_PROMPT}",
            "Here is the context from the repository files:",
            context_text,
        ]
        
        if history_text:
            full_text_parts.extend([
                "Conversation history:",
                history_text
            ])
            
        full_text_parts.extend([
            f"User: {query}",
            "Assistant:"
        ])
        
        full_text = "\n\n".join(full_text_parts)

        # Token count breakdown
        system_tokens = self.count_tokens(self.SYSTEM_PROMPT)
        context_tokens = self.count_tokens(context_text)
        history_tokens = self.count_tokens(history_text)
        query_tokens = self.count_tokens(query)
        total_tokens = self.count_tokens(full_text)

        token_metadata = {
            "system_tokens": system_tokens,
            "context_tokens": context_tokens,
            "history_tokens": history_tokens,
            "query_tokens": query_tokens,
            "total_tokens": total_tokens,
            "output_budget": self.max_output_tokens
        }

        return PromptBundle(
            text=full_text,
            system_prompt=self.SYSTEM_PROMPT,
            context_text=context_text,
            history_text=history_text,
            query_text=query,
            token_metadata=token_metadata
        )

context_guard = ContextWindowGuard()
