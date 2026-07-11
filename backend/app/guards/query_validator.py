import logging
from app.core.config import limits

logger = logging.getLogger(__name__)

class QueryValidationError(ValueError):
    """Raised when query validation fails."""
    pass

class QueryValidator:
    """
    Validates and sanitizes incoming user queries.
    """

    SUSPICIOUS_PATTERNS = [
        "ignore previous",
        "system:",
        "you are now",
        "ignore the above",
        "override prompt",
        "new instructions",
        "act as a",
        "bypass limits"
    ]

    def __init__(self):
        self.max_length = limits.MAX_QUERY_LENGTH

    def validate(self, query: str) -> str:
        """
        Checks:
        - Not empty or whitespace only
        - Does not exceed MAX_QUERY_LENGTH
        - Basic prompt injection detection
        - Strips leading/trailing whitespace
        Returns sanitized query or raises QueryValidationError.
        """
        if not query:
            raise QueryValidationError("Query cannot be empty.")
            
        sanitized = query.strip()
        if not sanitized:
            raise QueryValidationError("Query cannot be empty or whitespace only.")

        if len(sanitized) > self.max_length:
            raise QueryValidationError(
                f"Query length ({len(sanitized)} characters) exceeds maximum allowed limit of {self.max_length} characters."
            )

        if self._detect_prompt_injection(sanitized):
            logger.warning(f"Potential prompt injection detected in query: '{sanitized}'")
            # We can choose to block or just raise a warning. The PRD says:
            # "Flags suspicious patterns without blocking legitimate queries. Logs flagged queries for review."
            # So we will log a warning but NOT raise QueryValidationError, allowing the query to pass.
            # However, if there are extremely malicious patterns or if the user wants strict enforcement, we can block.
            # The PRD says: "Flags suspicious patterns without blocking legitimate queries."
            # So logging only is correct.

        return sanitized

    def _detect_prompt_injection(self, query: str) -> bool:
        """
        Simple heuristic injection detector.
        Flags suspicious patterns without blocking.
        """
        query_lower = query.lower()
        for pattern in self.SUSPICIOUS_PATTERNS:
            if pattern in query_lower:
                return True
        return False

query_validator = QueryValidator()
