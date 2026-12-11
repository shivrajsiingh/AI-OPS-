"""Structured logging with automatic secret redaction."""

import logging
import re
import structlog

SECRET_PATTERNS = [
    re.compile(r"(ghp_[A-Za-z0-9_]{20,})"),
    re.compile(r"(github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"(sk-[A-Za-z0-9_-]{20,})"),
    re.compile(r"(AIza[0-9A-Za-z\-_]{30,})"),
    re.compile(r"(?i)(password|secret|token|api_key)\s*[=:]\s*['\"]?([^\s'\"]{6,})['\"]?"),
]


def redact_secrets(text: str) -> str:
    """Redact potential secrets/credentials from logs, UI, and AI context."""
    if not text:
        return text
    redacted = text
    for idx, pattern in enumerate(SECRET_PATTERNS):
        if idx < 4:
            redacted = pattern.sub("[REDACTED_SECRET]", redacted)
        else:
            redacted = pattern.sub(r"\1=[REDACTED]", redacted)
    return redacted


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


logger = structlog.get_logger("ai_ops")
