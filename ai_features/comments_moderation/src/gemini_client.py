import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Locate the .env file inside the comments_moderation directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(dotenv_path=ENV_FILE)

# Get API key
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(
        "GEMINI_API_KEY was not found. "
        "Please create a .env file in the comments_moderation directory."
    )

# Initialize Gemini client
client = genai.Client(api_key=api_key)
