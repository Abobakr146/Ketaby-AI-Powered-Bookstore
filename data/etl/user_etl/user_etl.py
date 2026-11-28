import pandas as pd
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os
import json
from functools import lru_cache
import ast

# Load environment variables
load_dotenv('data/keys.env')

# Credentials
DATABASE_URL = os.getenv("DATABASE_URL")

engine = None  # Initialize the database engine variable

@lru_cache(maxsize = 4)
def get_model(model):
    """
    Returns a pre-trained sentence transformer model.
    
    Args:
        model (str): The name of the pre-trained model to load.
    
    Returns:
        SentenceTransformer: The loaded sentence transformer model.
    """
    return SentenceTransformer(model)

def initialize_database():
    """
    Initializes the database connection.
    """
    global engine
    if engine is None:
        # Connect to a supabase database (or any other database of your choice)
        engine = create_engine(
            DATABASE_URL,
            connect_args={"prepare_threshold": None},
            pool_pre_ping=True,
        )

def parse_embedding(value):
    """
    Parses a string representation of a list into an actual list.

    Args:
        value (str): The string representation of a list.

    Returns:
        list: The parsed list.
    """
    if isinstance(value, list):
        return value
    if pd.isna(value):
        return []
    if isinstance(value, str):
        try:
            result = ast.literal_eval(value.strip())
            return result if isinstance(result, list) else []
        except (SyntaxError, ValueError):
            return []
    return []

def extract_from_database(table_name):
    """
    Extracts data from the database.

    Args:
        table_name (str): The name of the table to extract data from.

    Returns:
        pd.DataFrame: A DataFrame containing the extracted data.
    """
    initialize_database()
    try:
        with engine.connect() as conn:
            return pd.read_sql(text(f"SELECT * FROM {table_name}"), conn)
    except Exception as e:
        print(f"Error extracting data from database => Exception: {e}")
        return None

user_df = extract_from_database("public.users")
topics_df = extract_from_database("public.topics")
authors_df = extract_from_database("public.authors")
user_favorite_authors_df = extract_from_database("public.user_favorite_authors")
user_preferred_topics_df = extract_from_database("public.user_preferred_topics")
user_goal_embedding_df = extract_from_database("vector_schema.user_goal_embedding")

result_df = user_df.merge(user_goal_embedding_df, on = "user_uuid", how = "left") \
    .merge(user_favorite_authors_df, on = "user_uuid", how = "left") \
    .merge(user_preferred_topics_df, on = "user_uuid", how = "left") \
    .merge(authors_df, on = "author_id", how = "left") \
    .merge(topics_df, on = "topic_id", how = "left") \
    .rename(columns = {"author": "favorite_authors", "topic": "preferred_topics"})

result_df["goal_embedding_minilm"] = result_df["goal_embedding_minilm"].apply(parse_embedding)
result_df["goal_embedding_mpnet"] = result_df["goal_embedding_mpnet"].apply(parse_embedding)
result_df = result_df.loc[:, [
    "user_uuid", 
    "user_goals", 
    "preferred_topics", 
    "favorite_authors", 
    "goal_embedding_minilm", 
    "goal_embedding_mpnet"
    ]]

result_df['user_uuid'] = result_df['user_uuid'].astype(str)

print(result_df.info())

nested = (
    result_df.groupby("user_uuid").agg(
        user_uuid=("user_uuid", "first"),
        goals=("user_goals", lambda s: list(s.dropna().drop_duplicates())),
        favorite_authors=("favorite_authors", lambda s: list(s.dropna().drop_duplicates())),
        preferred_topics=("preferred_topics", lambda s: list(s.dropna().drop_duplicates())),
        goal_embedding_minilm=("goal_embedding_minilm", lambda s: list(s.dropna())),
        goal_embedding_mpnet=("goal_embedding_mpnet", lambda s: list(s.dropna())),
    )
)

nested = json.dumps(
    nested.to_dict(orient = "records"),
    ensure_ascii = False,
    indent = 2
)

with open("data/etl/user_etl/synthetic_users_data.json", "w", encoding="utf-8") as file:
    file.write(nested)