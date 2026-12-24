# # Loads the four JSON exports (users, books, interactions,
# # user_book_states), builds the schemas the engine expects, and prints
# # the recommendations for one user.
# #
# # "Why Recommended" is disabled for now: the engine imports
# # get_recommendation_reasons into its own namespace, so replacing it
# # here skips the whole explanation step without editing any file.
# #
# # Run from the repository root:
# #     python recommendation_system/test_with_json.py u1
# #     python recommendation_system/test_with_json.py u1 20

# import argparse
# import json
# import csv
# import random
# import sys
# from datetime import datetime, timezone
# from pathlib import Path
# from typing import Any, Dict, List, Optional

# # ---------------------------------------------------------------------
# # Import paths
# # ---------------------------------------------------------------------
# # Engine modules import BOTH `config` / `scoring` / `ranking` (relative
# # to recommendation_system/) and `ai_features` / `recommendation_system`
# # (relative to the repository root), so both directories must be on
# # sys.path.
# REPO_ROOT = Path(__file__).resolve().parent.parent
# RECOMMENDATION_ROOT = Path(__file__).resolve().parent

# for _path in (str(REPO_ROOT), str(RECOMMENDATION_ROOT)):
#     if _path not in sys.path:
#         sys.path.insert(0, _path)

# from ai_features.schemas.book import Book
# from ai_features.schemas.enums import InteractionType
# from ai_features.schemas.interaction import Interaction
# from ai_features.schemas.user import User
# from ai_features.schemas.user_book_state import UserBookState

# import ranking.fallback as _fallback
# from recommendation_system.ranking.fallback import _fill_with_fallback
# import recommendation_engine
# import scoring.final_score as _final_score
# from config.recommendation_config import RecommendationConfig
# from recommendation_engine import generate_recommendations
# from scoring.final_score import calculate_score_breakdown
# from scoring.top_rated import calculate_top_rated_score as _real_top_rated
# from scoring.user_state import determine_user_state

# from ai_features.llm.client import get_llm_client
# from ai_features.cache.redis_cache import RedisCache
# from recommendation_system.why_recommended.service import WhyRecommendedService

# import numpy as np


# def pool_chunks(chunks) -> Optional[List[float]]:
#     """3-8 chunk vectors -> one vector (element-wise mean)."""
#     if not chunks:
#         return None
#     return np.asarray(chunks, dtype=np.float64).mean(axis=0).tolist()

# # ---------------------------------------------------------------------
# # Settings — change these to match your files
# # ---------------------------------------------------------------------
# DATA_DIR = REPO_ROOT / "data"

# FILE_NAMES = {
#     "books": "books.json",
#     "users": "users.json",
#     "interactions": "interactions.csv",
#     "states": "states.csv",
# }


# DEFAULT_LIMIT = 6
# SHOW_BREAKDOWNS = True


# # ---------------------------------------------------------------------
# # Temporary compatibility patch (remove once the call sites are fixed)
# # ---------------------------------------------------------------------
# # scoring/top_rated.py now takes (book), but scoring/final_score.py and
# # ranking/fallback.py still call it with (book, config). Wrapping it
# # here lets the script run today; the real fix is in those two files.
# def _compat_top_rated(
#     book: Book, config: Optional[RecommendationConfig] = None
# ):
#     return _real_top_rated(book)


# _final_score.calculate_top_rated_score = _compat_top_rated
# _fallback.calculate_top_rated_score = _compat_top_rated

# # Skip the explanation step entirely for now.
# #recommendation_engine.get_recommendation_reasons = lambda *args, **kwargs: []


# # ---------------------------------------------------------------------
# # Loading
# # ---------------------------------------------------------------------
# def load_json(path: Path) -> Any:
#     if not path.exists():
#         raise SystemExit(f"File not found: {path}")

#     with path.open(encoding="utf-8") as file:
#         return json.load(file)


# def load_rows(path: Path, key: str, id_field: str) -> List[dict]:
#     """
#     Accept the shapes a Django/DB export commonly produces:
#       - [ {...}, {...} ]
#       - {"books": [ ... ]}
#       - {"data": [ ... ]}
#       - {"<id>": {...}, "<id>": {...}}
#     """
#     data = load_json(path)

#     if isinstance(data, list):
#         return data

#     if isinstance(data, dict):
#         for candidate_key in (key, "data", "items", "results"):
#             value = data.get(candidate_key)
#             if isinstance(value, list):
#                 return value

#         if data and all(isinstance(value, dict) for value in data.values()):
#             rows = []
#             for row_id, row in data.items():
#                 row = dict(row)
#                 row.setdefault(id_field, row_id)
#                 rows.append(row)
#             return rows

#     raise SystemExit(f"Could not find a list of {key} in {path}")


# def load_table(path: Path, key: str, id_field: str) -> List[dict]:
#     """
#     Read a JSON or CSV table and return a list of row dicts.

#     JSON keeps the shapes load_rows() already supports. CSV is read
#     with the stdlib csv module, so there is no pandas dependency.
#     """
#     if path.suffix.lower() != ".csv":
#         return load_rows(path, key, id_field)

#     if not path.exists():
#         raise SystemExit(f"File not found: {path}")

#     with path.open(encoding="utf-8-sig", newline="") as file:
#         # Excel often writes ";" instead of "," (especially with an
#         # Arabic locale). Sniff it, and fall back to "," if the sample
#         # is too small to guess.
#         sample = file.read(2048)
#         file.seek(0)

#         try:
#             dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
#         except csv.Error:
#             dialect = csv.excel

#         return list(csv.DictReader(file, dialect=dialect))
    
# def clean_row(row: dict) -> dict:
#     """Strip keys/values and turn empty strings into None."""
#     cleaned = {}

#     for key, value in row.items():
#         if key is None:  # extra cells with no header
#             continue

#         key = key.strip()

#         if isinstance(value, str):
#             value = value.strip()
#             if value == "":
#                 value = None

#         cleaned[key] = value

#     return cleaned


# def to_int_or_none(value) -> Optional[int]:
#     if value is None:
#         return None
#     text = str(value).strip()
#     if text == "" or text.lower() in {"none", "null", "nan"}:
#         return None
#     return int(float(text))



# def to_bool(value) -> bool:
#     if isinstance(value, bool):
#         return value
#     if value is None or value == "":
#         return False
#     return str(value).strip().lower() in {"1", "true", "yes", "y", "t"}    

# def coerce_embedding(value: Any) -> Optional[List[float]]:
#     """Accept a list or a JSON-encoded string (some exports store JSON)."""
#     if value is None:
#         return None
#     if isinstance(value, str):
#         value = json.loads(value)
#     return [float(item) for item in value]


# def coerce_interaction_type(value: Any) -> InteractionType:
#     """Accept "rating", "RATING", or an InteractionType."""
#     if isinstance(value, InteractionType):
#         return value

#     text = str(value).strip()
#     try:
#         return InteractionType(text.lower())
#     except ValueError:
#         return InteractionType[text.upper()]


# def load_books() -> List[Book]:
#     books = []
#     for row in load_rows(DATA_DIR / FILE_NAMES["books"], "books", "book_id"):
#         row = dict(row)
#         row["book_id"] = str(row["book_id"])
#         row["embedding_representation"] = pool_chunks(
#             row.get("embedding_representation_mpnet")
#         )
#         books.append(Book.model_validate(row))
#     return books


# def load_users() -> List[User]:
#     users = []
#     for row in load_rows(DATA_DIR / FILE_NAMES["users"], "users", "user_uuid"):
#         row = dict(row)
#         goal = row.get("goals_embeddings_mpnet") or row.get("goal_embedding_mpnet")
#         if goal:
#             row["goals_embeddings"] = [coerce_embedding(goal[0])]
#         users.append(User.model_validate(row))
#     return users


# def parse_timestamp(value) -> datetime:
#     text = str(value).strip()
#     if text.endswith("+00"):
#         text += ":00"
#     dt = datetime.fromisoformat(text)
#     return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

# def load_interactions() -> List[Interaction]:
#     interactions = []

#     for row in load_table(
#         DATA_DIR / FILE_NAMES["interactions"], "interactions", "book_id"
#     ):
#         row = clean_row(row)

#         # CSV/Excel turns numeric IDs into numbers; the schemas need str.
#         row["user_uuid"] = str(row.get("user_uuid") or row["user_id"])
#         row["book_id"] = str(row["book_id"])

#         row["interaction_type"] = coerce_interaction_type(
#             row["interaction_type"]
#         )

#         # "" must become None: the validator forbids rating_value on
#         # non-RATING interactions, and requires it on RATING.
#         row["rating_value"] = to_int_or_none(row.get("rating_value"))

#         if not row.get("timestamp"):
#             row["timestamp"] = datetime.now(timezone.utc)
#         else:    
#             row["timestamp"] = parse_timestamp(row["timestamp"])

#         interactions.append(Interaction.model_validate(row))

#     return interactions


# STATE_BOOL_FIELDS = [
#     "in_cart",
#     "purchased",
#     "currently_reading",
#     "completed",
#     "wishlist_added",
# ]


# def load_states() -> List[UserBookState]:
#     states = []

#     for row in load_table(
#         DATA_DIR / FILE_NAMES["states"], "user_book_states", "book_id"
#     ):
#         row = clean_row(row)

#         row["user_uuid"] = str(row.get("user_uuid") or row["user_id"])
#         row["book_id"] = str(row["book_id"])

#         for field in STATE_BOOL_FIELDS:
#             row[field] = to_bool(row.get(field))

#         row["rating"] = to_int_or_none(row.get("rating"))

#         states.append(UserBookState.model_validate(row))

#     return states


# # ---------------------------------------------------------------------
# # Data checks
# # ---------------------------------------------------------------------
# def check_data(books, interactions, states, user_uuid) -> List[str]:
#     problems: List[str] = []
#     book_ids = {book.book_id for book in books}

#     for interaction in interactions:
#         if interaction.user_uuid == user_uuid and interaction.book_id not in book_ids:
#             problems.append(
#                 f"interaction references unknown book_id={interaction.book_id!r}"
#             )

#     for state in states:
#         if state.user_uuid == user_uuid and state.book_id not in book_ids:
#             problems.append(f"state references unknown book_id={state.book_id!r}")

#     dims = {
#         len(book.embedding_representation)
#         for book in books
#         if book.embedding_representation
#     }
#     if len(dims) > 1:
#         problems.append(f"books have mixed embedding dimensions: {sorted(dims)}")

#     without_embedding = sum(
#         1 for book in books if not book.embedding_representation
#     )
#     if without_embedding:
#         problems.append(
#             f"{without_embedding} book(s) have no embedding; "
#             "semantic similarity will be skipped for them"
#         )

#     return problems


# # ---------------------------------------------------------------------
# # Output
# # ---------------------------------------------------------------------
# def print_data_summary(books, users, interactions, states):
#     print("Data loaded:")
#     print(f"  books:        {len(books)}")
#     print(f"  users:        {len(users)}")
#     print(f"  interactions: {len(interactions)}")
#     print(f"  states:       {len(states)}")

#     dims = sorted(
#         {
#             len(book.embedding_representation)
#             for book in books
#             if book.embedding_representation
#         }
#     )
#     print(f"  book embedding dims: {dims or 'none'}")


# def print_result(result, books_by_id):
#     print(
#         f"\nRecommendations (state={result.user_state}, "
#         f"algorithm={result.algorithm_version}, items={len(result.items)}):"
#     )
#     print(f"  {'rank':>4}  {'book_id':<14} {'source':<13} {'score':>8}  title")
#     print("  " + "-" * 72)

#     for item in result.items:
#         book = books_by_id.get(item.book_id)
#         title = (book.title if book and book.title else "")[:40]
#         score = "-" if item.score is None else f"{item.score:.4f}"
#         print(
#             f"  {item.rank:>4}  {item.book_id:<14} {item.source:<13} "
#             f"{score:>8}  {title}"
#         )

#     unique_ids = {item.book_id for item in result.items}
#     personalized = sum(
#         1 for item in result.items if item.source == "personalized"
#     )
#     with_reasons = sum(1 for item in result.items if item.reasons)

#     print("\nChecks:")
#     print(f"  unique books: {len(unique_ids)} / {len(result.items)}")
#     print(f"  personalized: {personalized}")
#     print(f"  with reasons: {with_reasons}")


# def print_breakdowns(
#     result, books_by_id, user, user_interactions, interacted_books, config, user_state
# ):
#     personalized = [
#         item for item in result.items if item.source == "personalized"
#     ]
#     if not personalized:
#         print("\nNo personalized items, so there is no breakdown to show.")
#         return

#     print("\nScore breakdown (top 3 personalized):")

#     for item in personalized[:3]:
#         book = books_by_id[item.book_id]
#         breakdown = calculate_score_breakdown(
#             book,
#             user,
#             user_interactions,
#             interacted_books,
#             config,
#             user_state,
#         )

#         score = "-" if item.score is None else f"{item.score:.4f}"
#         print(f"\n  book {item.book_id} (score={score})")

#         if breakdown is None:
#             print("    breakdown: None")
#             continue

#         for signal, contribution in breakdown.contributions.items():
#             print(f"    {signal:<12} contribution={contribution:.4f}")

#         if breakdown.preference_breakdown is not None:
#             print(
#                 "    preference parts: "
#                 f"{breakdown.preference_breakdown.contributions}"
#             )

#         for evidence in breakdown.behavioral_evidence[:3]:
#             print(
#                 f"    behavioral from {evidence.interacted_book.book_id}: "
#                 f"metadata={evidence.metadata_similarity:.3f} "
#                 f"semantic={evidence.semantic_similarity} "
#                 f"contribution={evidence.contribution:.3f}"
#             )


# # ---------------------------------------------------------------------
# # Main
# # ---------------------------------------------------------------------
# def resolve_user(users: List[User], key: str) -> str:
#     if any(user.user_uuid == key for user in users):
#         return key

#     matches = [user.user_uuid for user in users if user.user_uuid.startswith(key)]
#     if len(matches) == 1:
#         return matches[0]

#     raise SystemExit(
#         f"Unknown or ambiguous user {key!r}.\nAvailable:\n  "
#         + "\n  ".join(sorted(user.user_uuid for user in users))
#     )


# def main() -> None:
#     parser = argparse.ArgumentParser()
#     parser.add_argument("--user", required=True, help="user uuid or unique prefix")
#     parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
#     args = parser.parse_args()

#     books = load_books()
#     users = load_users()
#     interactions = load_interactions()
#     states = load_states()

#     print_data_summary(books, users, interactions, states)

#     user_uuid = resolve_user(users, args.user)
#     limit = args.limit

#     user = next(item for item in users if item.user_uuid == user_uuid)
    
#     books_by_id: Dict[str, Book] = {book.book_id: book for book in books}

#     user_interactions = [
#         interaction
#         for interaction in interactions
#         if interaction.user_uuid == user_uuid
#     ]
#     user_states = {
#         state.book_id: state
#         for state in states
#         if state.user_uuid == user_uuid
#     }

#     interacted_ids = {
#         interaction.book_id for interaction in user_interactions
#     }
#     interacted_books = {
#         book_id: books_by_id[book_id]
#         for book_id in interacted_ids
#         if book_id in books_by_id
#     }

#     problems = check_data(books, interactions, states, user_uuid)
#     if problems:
#         print("\nData warnings:")
#         for problem in problems:
#             print(f"  - {problem}")

#     print(f"\nUser {user_uuid}:")
#     print(f"  preferred_topics: {user.preferred_topics}")
#     print(f"  favorite_authors: {user.favorite_authors}")
#     print(f"  goals:            {user.goals}")
#     print(f"  goal embeddings:  {len(user.goals_embeddings or [])}")
#     print(f"  interactions:     {len(user_interactions)}")
#     print(f"  states:           {len(user_states)}")

#     config = RecommendationConfig()
#     user_state = determine_user_state(user_interactions, config)
#     print(f"  user_state:       {user_state}")

#     result = generate_recommendations(
#         user=user,
#         user_interactions=user_interactions,
#         interacted_books=interacted_books,
#         catalog_books=books,
#         user_book_states=user_states,
#         config=config,
#         limit=limit,
#         rng=random.Random(42),
#     )

#     print_result(result, books_by_id)
    
#     # Initialize the Why Recommended service
#     why_service = WhyRecommendedService(
#         client=get_llm_client(),
#         #cache=RedisCache(),
#     )

#     print("\nWhy Recommended explanations:")

#     for item in result.items:
#         if not item.reasons:
#             continue

#         explanation = why_service.explain(
#             user_id=user_uuid,
#             book_id=item.book_id,
#             reasons=item.reasons,
#         )

#         print(f"\n{books_by_id[item.book_id].title}")
#         print(explanation)

#     if SHOW_BREAKDOWNS:
#         print_breakdowns(
#             result,
#             books_by_id,
#             user,
#             user_interactions,
#             interacted_books,
#             config,
#             user_state,
#         )
    
# if __name__ == "__main__":
#     main()    
    
# # python recommendation_system\test_with_json.py --user 7e789f40  
# # python recommendation_system\test_with_json.py --user 00000000-0000-4000-8000-000000000001  
# # python recommendation_system\test_with_json.py --user 02f6310a-bc18-49d2-b29e-89da0fa1a6f4