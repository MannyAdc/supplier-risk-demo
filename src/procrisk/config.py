"""Settings read from the environment and the local .env file.

Rule: nothing here ever prints or logs a setting value. Error messages name
the setting, never its content.
"""
import os

from dotenv import load_dotenv

_PLACEHOLDER_MARKERS = ("your-email@example.com", "choose-a-local-password")


def load_env() -> None:
    """Load .env from the current folder (if present) without overriding the real environment.

    LangSmith tracing (pulled in with LangGraph) is off unless a tracing variable turns it
    on (LangSmith docs, "Trace LangGraph agents", read 25 Nov 2026). Nothing here sets
    those variables: forcing one to "false" would silently override an owner who turns
    tracing on with another (review of PR #7). tests/test_tracing_off.py checks
    langsmith's real decision.
    """
    load_dotenv(override=False)


def require(name: str) -> str:
    """Return a required setting. Raise a clear error that names the setting, not its value."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Setting {name} is missing. Copy .env.example to .env and fill it in.")
    if any(marker in value for marker in _PLACEHOLDER_MARKERS):
        raise RuntimeError(f"Setting {name} still has the placeholder value from .env.example.")
    return value


def sec_user_agent() -> str:
    return require("SEC_USER_AGENT")


def db_conninfo() -> dict:
    """Connection settings for the local Docker Postgres (host port, not 5432)."""
    return {
        "host": os.environ.get("POSTGRES_HOST", "127.0.0.1"),   # "db" inside Docker Compose
        "port": int(os.environ.get("POSTGRES_PORT", "5433")),
        "user": os.environ.get("POSTGRES_USER", "filings"),
        "dbname": os.environ.get("POSTGRES_DB", "filings"),
        "password": require("POSTGRES_PASSWORD"),
    }


def model(name: str) -> str:
    """A model setting: ANSWER_MODEL, SECOND_MODEL or EMBED_MODEL. Never hard-coded."""
    if name not in ("ANSWER_MODEL", "SECOND_MODEL", "EMBED_MODEL"):
        raise ValueError(f"Unknown model setting {name}")
    return require(name)
