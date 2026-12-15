from sqlalchemy import create_engine, text, UUID
import pandas as pd
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv('data/keys.env')

# Credentials
OLTP_DATABASE_URL = os.getenv("OLTP_DATABASE_URL")
OLAP_DATABASE_URL = os.getenv("OLAP_DATABASE_URL")

oltp_engine = None  # Initialize the database engine variable
olap_engine = None  # Initialize the database engine variable

def initialize_databases():
    """
    Initializes the database connection.
    """
    global oltp_engine, olap_engine
    if oltp_engine is None:
        # Connect to a supabase database (or any other database of your choice)
        oltp_engine = create_engine(
            OLTP_DATABASE_URL,
            connect_args={"prepare_threshold": None},
            pool_pre_ping=True,
        )
    if olap_engine is None:
        # Connect to a supabase database (or any other database of your choice)
        olap_engine = create_engine(
            OLAP_DATABASE_URL,
            connect_args={"prepare_threshold": None},
            pool_pre_ping=True,
        )

def extract_from_database(table_name):
    """
    Extracts data from the database.

    Args:
        table_name (str): The name of the table to extract data from.

    Returns:
        pd.DataFrame: A DataFrame containing the extracted data.
    """
    initialize_databases()
    try:
        with oltp_engine.begin() as conn:
            df = pd.read_sql(text(f"SELECT * FROM {table_name}"), conn)
            return df
    except Exception as e:
        print(f"Error extracting data from database => Exception: {e}")
        return None

def extract_from_file(file_path):
    """
    Extracts data from a file with "csv" or "json" format.

    Args:
        file_path (str): The path to the file to extract data from.

    Returns:
        pd.DataFrame: A DataFrame containing the extracted data.
    """
    format = file_path.split('.')[-1].lower()  # Determine the format based on the file extension
    try:
        if format == "csv":
            df = pd.read_csv(file_path)
        elif format == "json":
            df = pd.read_json(file_path)
        else:
            raise ValueError(f"Unsupported file format: {format}. Use 'csv' or 'json'.")
        return df
    except Exception as e:
        print(f"Error extracting data from file => Exception: {e}")
        return None

def load_to_olap(df=None, table_name=None, custom_query=None, data=None, dtype=None, batch_size=500):
    """
    Loads a DataFrame or parameter records to the OLAP database, optionally in batches.
    """
    if df is None or df.empty:
        print(f"Skipping empty DataFrame for {table_name}.")
        return
    if table_name is None and custom_query is None:
        print("Either table_name or custom_query must be provided.")
        return

    schema_name, tbl_name = table_name.split(".", 1) if table_name else (None, None)
    initialize_databases()

    try:
        if custom_query:
            records = data if data is not None else df.to_dict(orient="records")
            total = len(records)
            with olap_engine.begin() as conn:
                for start in range(0, total, batch_size):
                    chunk = records[start:start + batch_size]
                    conn.execute(text(custom_query), chunk)
                    print(f"Loaded batch {start + 1}-{min(start + batch_size, total)} of {total} into {table_name or 'custom_query'}.")
        else:
            with olap_engine.begin() as conn:
                df.to_sql(
                    tbl_name,
                    conn,
                    schema=schema_name,
                    if_exists="append",
                    index=False,
                    chunksize=batch_size,
                    dtype=dtype if dtype else None,
                )
            print(f"Data loaded successfully into {table_name} in OLAP database.")
    except Exception as e:
        print(f"Error loading data to OLAP database => Exception: {e}")

##################################### Phase 1: Extract data from OLTP database and files

books = extract_from_database("public.books")
book_chapter_titles = extract_from_database("public.book_chapter_titles")
related_subjects = extract_from_database("public.related_subjects")
topics = extract_from_database("public.topics")
authors = extract_from_database("public.authors")
books_related_subjects = extract_from_database("public.books_related_subjects")
books_topics = extract_from_database("public.books_topics")
books_authors = extract_from_database("public.books_authors")
users = extract_from_database("public.users")
user_favorite_authors = extract_from_database("public.user_favorite_authors")
user_preferred_topics = extract_from_database("public.user_preferred_topics")
user_goal_embedding = extract_from_database("vector_schema.user_goal_embedding")
book_vectors = extract_from_database("vector_schema.book_vectors")
book_description_embedding = extract_from_database("vector_schema.book_description_embeddings")
interactions = extract_from_file("/kaggle/input/datasets/abobakrabdulrahman/sources/interactions.csv")
user_book_state = extract_from_file("/kaggle/input/datasets/abobakrabdulrahman/sources/user_book_state.csv")

##################################### Phase 2: Initial tables transformation and load into OLAP database first

# Phase 2.1: Transform data if necessary

books.drop(columns = ["book_average_rating", "num_ratings"], inplace = True)  # Drop unnecessary columns
books.rename(columns = {"book_name": "title", "stored_in": "file_url"}, inplace = True)
books.rename(columns = {f"{column}": f"book_{column}" for column in books.columns if "book_" not in column}, inplace = True)

users.rename(columns = {"user_name": "user_display_name", "user_goals": "user_goal"}, inplace = True)
users["user_display_name"] = users["user_display_name"].fillna("Unknown User")

authors.rename(columns = {"author": "author_name"}, inplace = True)

topics.rename(columns = {"topic_id": "genre_id", "topic": "genre_type"}, inplace = True)

books_topics.rename(columns = {"topic_id": "genre_id"}, inplace = True)

# Phase 2.2: Load data into OLAP database

load_to_olap(books, "analytics.dim_books")
load_to_olap(users, "analytics.dim_users", dtype = {"user_uuid": UUID(as_uuid = True)})
load_to_olap(authors, "analytics.dim_authors")
load_to_olap(topics, "analytics.dim_genre")
load_to_olap(books_topics, "analytics.bridge_book_genre")
load_to_olap(books_authors, "analytics.bridge_book_author")
load_to_olap(book_chapter_titles, "raw_data.book_chapter_titles")
load_to_olap(related_subjects, "raw_data.related_subjects")
load_to_olap(books_related_subjects, "raw_data.books_related_subjects")

##################################### Phase 3: Relation and bridge tables transformation and load into OLAP database

# Phase 3.1: Transform data if necessary

initialize_databases()

with olap_engine.begin() as conn:
    user_id_uuid = pd.read_sql(text("SELECT user_id, user_uuid FROM analytics.dim_users"), conn)

user_favorite_authors = pd.merge(user_favorite_authors, user_id_uuid, on = "user_uuid", how = "left")
user_preferred_topics = pd.merge(user_preferred_topics, user_id_uuid, on = "user_uuid", how = "left")
user_favorite_authors.drop(columns = ["user_uuid"], inplace = True)
user_preferred_topics.drop(columns = ["user_uuid"], inplace = True)
user_preferred_topics.rename(columns = {"topic_id": "genre_id"}, inplace = True)

# Phase 3.2: Load data into OLAP database
load_to_olap(user_favorite_authors, "analytics.bridge_user_favorite_author")
load_to_olap(user_preferred_topics, "analytics.bridge_user_genre")

##################################### Phase 4: Vector and embedding tables transformation and load into OLAP database

# Phase 4.1: Transform data if necessary

user_goal_embedding = pd.merge(user_goal_embedding, user_id_uuid, on = "user_uuid", how = "left")
user_goal_embedding.drop(columns = ["user_uuid"], inplace = True)

# Phase 4.2: Load data into OLAP database

user_goal_query = """
        INSERT INTO vector_schema.user_goal_embedding (vector_id, user_id, goal_embedding_minilm, goal_embedding_mpnet)
        VALUES (
            :vector_id, 
            :user_id, 
            CAST (:goal_embedding_minilm AS VECTOR),
            CAST (:goal_embedding_mpnet AS VECTOR)
        )
        ON CONFLICT (vector_id) DO UPDATE SET
            goal_embedding_minilm = EXCLUDED.goal_embedding_minilm,
            goal_embedding_mpnet = EXCLUDED.goal_embedding_mpnet;
    """

book_vectors_query = """
        INSERT INTO vector_schema.book_vectors (vector_id, book_id, chunk_title, chunk_text, embedding_minilm, embedding_mpnet)
        VALUES (
            :vector_id, 
            :book_id, 
            :chunk_title, 
            :chunk_text, 
            CAST (:embedding_minilm AS VECTOR),
            CAST (:embedding_mpnet AS VECTOR)
        )
        ON CONFLICT (vector_id) DO UPDATE SET
            chunk_title = EXCLUDED.chunk_title,
            chunk_text = EXCLUDED.chunk_text,
            embedding_minilm = EXCLUDED.embedding_minilm,
            embedding_mpnet = EXCLUDED.embedding_mpnet;
    """

book_description_embedding_query = """
        INSERT INTO vector_schema.book_description_embedding (vector_id, book_id, embedding_minilm, embedding_mpnet)
        VALUES (
            :vector_id, 
            :book_id, 
            CAST(:embedding_minilm AS VECTOR), 
            CAST(:embedding_mpnet AS VECTOR)
        )
        ON CONFLICT (vector_id) DO UPDATE SET
            embedding_minilm = EXCLUDED.embedding_minilm,
            embedding_mpnet = EXCLUDED.embedding_mpnet;
    """

load_to_olap(user_goal_embedding, "vector_schema.user_goal_embedding", custom_query = user_goal_query, data = user_goal_embedding.to_dict(orient = "records"))
load_to_olap(book_vectors, "vector_schema.book_vectors", custom_query = book_vectors_query, data = book_vectors.to_dict(orient = "records"))
load_to_olap(book_description_embedding, "vector_schema.book_description_embedding", custom_query = book_description_embedding_query, data = book_description_embedding.to_dict(orient = "records"))

##################################### Phase 5: Interaction and user book state tables transformation and load into OLAP database

# Phase 5.1: Transform data if necessary

with olap_engine.begin() as conn:
    dates = pd.read_sql(text("SELECT * FROM analytics.dim_date"), conn)

user_id_uuid["user_uuid"] = user_id_uuid["user_uuid"].astype(str).str.strip().str.lower()

interactions.rename(columns = {"rating_value": "rating_score", "timestamp": "occurred_at", "user_id": "user_uuid"}, inplace = True)
interactions["user_uuid"] = interactions["user_uuid"].astype(str)
interactions = pd.merge(interactions, user_id_uuid, on = "user_uuid", how = "left")
interactions.drop(columns = ["user_uuid"], inplace = True)
interactions['occurred_at'] = pd.to_datetime(interactions['occurred_at'])

date_map = dict(zip(pd.to_datetime(dates["full_date"]).dt.date, dates["date_id"]))
interactions["date_id"] = interactions["occurred_at"].dt.date.map(date_map)
interactions = interactions.loc[interactions['interaction_type'] != 'wishlist_removed', :]

user_book_state.rename(columns = {"user_id": "user_uuid"}, inplace = True)
user_book_state["user_uuid"] = user_book_state["user_uuid"].astype(str)
user_book_state = pd.merge(user_book_state, user_id_uuid, on = "user_uuid", how = "left")
user_book_state.drop(columns = ["user_uuid", "wishlist_removed"], inplace = True)
user_book_state["rating"] = user_book_state["rating"].astype("Int64")

# Phase 5.2: Load data into OLAP database

load_to_olap(interactions, "analytics.fact_book_interactions")
load_to_olap(user_book_state, "raw_data.user_book_state")