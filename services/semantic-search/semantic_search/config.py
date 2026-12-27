"""
Configuration for the Ketaby Semantic Search module.

Loads the local .env file and exposes the settings used by the other files.
The values come from the Colab notebook (Cells 0, 1 and 38).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# The project root is the folder that contains the "semantic_search" package.
# Loading .env from this fixed location means it works no matter which folder
# the script is started from.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Database connection string (same variable name as the Colab secret).
# It is None if the variable is missing; database.py reports that clearly.
DATABASE_URL = os.getenv("DATABASE_URL")

# Embedding model used for the query (same model as the stored embeddings).
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"