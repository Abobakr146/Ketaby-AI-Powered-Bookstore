import os
from pathlib import Path

from dotenv import load_dotenv

# Locate the .env file inside the comments_moderation directory, with the
# repository-root .env as a fallback (does not override local values).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"
REPO_ROOT_ENV_FILE = PROJECT_ROOT.parent.parent / ".env"

load_dotenv(dotenv_path=ENV_FILE)
load_dotenv(dotenv_path=REPO_ROOT_ENV_FILE)

_client = None


def get_client():
    """Create the Gemini client lazily so missing keys do not break imports."""
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY was not found. "
                "Please create a .env file in the comments_moderation directory."
            )

        from google import genai

        _client = genai.Client(api_key=api_key)
    return _client
