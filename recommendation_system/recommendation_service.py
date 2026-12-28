# #   check cache -> generate -> store -> return
# #
# # It is deliberately OUTSIDE recommendation_engine.generate_recommendations,
# # which stays a pure function. Django calls this instead of calling the
# # engine directly.

# import random
# from typing import Dict, List, Optional

# from ai_features.cache.redis_cache import RedisCache
# from ai_features.schemas.book import Book
# from ai_features.schemas.interaction import Interaction
# from ai_features.schemas.recommendation import RecommendationResult
# from ai_features.schemas.user import User
# from ai_features.schemas.user_book_state import UserBookState

# from .config.recommendation_config import RecommendationConfig
# from .recommendation_cache import RecommendationCacheService
# from .recommendation_engine import generate_recommendations


# class RecommendationService:

#     def __init__(self, cache: RedisCache, config: RecommendationConfig):
#         self.config = config
#         self.cache_service = RecommendationCacheService(cache, config)

#     def get_recommendations(
#         self,
#         user: User,
#         user_interactions: List[Interaction],
#         interacted_books: Dict[str, Book],
#         catalog_books: List[Book],
#         user_book_states: Dict[str, UserBookState],
#         *,
#         limit: Optional[int] = None,
#         rng: Optional[random.Random] = None,
#         catalog_version: Optional[str] = None,
#     ) -> RecommendationResult:

#         # Use the EFFECTIVE limit in the key, so limit=10 and
#         # limit=1000 (capped to the same value) share one entry.
#         requested_limit = (
#             limit if limit is not None else self.config.default_recommendation_limit
#         )
#         effective_limit = min(
#             requested_limit,
#             self.config.max_recommendation_limit,
#         )

#         cached_result = self.cache_service.get(
#             user_uuid=user.user_uuid,
#             limit=effective_limit,
#             catalog_version=catalog_version,
#         )

#         if cached_result is not None:
#             return cached_result

#         result = generate_recommendations(
#             user=user,
#             user_interactions=user_interactions,
#             interacted_books=interacted_books,
#             catalog_books=catalog_books,
#             user_book_states=user_book_states,
#             config=self.config,
#             limit=effective_limit,
#             rng=rng,
#         )

#         self.cache_service.set(
#             user_id=user.user_uuid,
#             limit=effective_limit,
#             result=result,
#             catalog_version=catalog_version,
#         )

#         return result







#new
#   check cache -> generate -> store -> return
#
# It is deliberately OUTSIDE recommendation_engine.generate_recommendations,
# which stays a pure function. Django calls this instead of calling the
# engine directly.
#
# Two kwarg names were wrong before this pass and raised TypeError on
# every cached call: RecommendationCacheService expects `user_id=`, not
# `user_uuid=`.

import random
from typing import Dict, List, Optional

from ai_features.cache.redis_cache import RedisCache
from recommendation_system.retrieval.retriever import CandidateRetriever
from ai_features.schemas.book import Book
from ai_features.schemas.interaction import Interaction
from ai_features.schemas.recommendation import RecommendationResult
from ai_features.schemas.user import User
from ai_features.schemas.user_book_state import UserBookState

from .config.recommendation_config import RecommendationConfig
from .recommendation_cache import RecommendationCacheService
from .recommendation_engine import generate_recommendations


class RecommendationService:

    def __init__(
        self,
        cache: RedisCache,
        config: RecommendationConfig,
        retriever: Optional[CandidateRetriever] = None,
    ):
        self.config = config
        self.retriever = retriever
        self.cache_service = RecommendationCacheService(cache, config)

    def get_recommendations(
        self,
        user: User,
        user_interactions: List[Interaction],
        interacted_books: Dict[str, Book],
        catalog_books: List[Book],
        user_book_states: Dict[str, UserBookState],
        *,
        limit: Optional[int] = None,
        rng: Optional[random.Random] = None,
        catalog_version: Optional[str] = None,
    ) -> RecommendationResult:

        # Use the EFFECTIVE limit in the key, so limit=10 and
        # limit=1000 (capped to the same value) share one entry.
        requested_limit = (
            limit if limit is not None else self.config.default_recommendation_limit
        )
        effective_limit = min(
            requested_limit,
            self.config.max_recommendation_limit,
        )

        cached_result = self.cache_service.get(
            user_id=user.user_uuid,
            limit=effective_limit,
            catalog_version=catalog_version,
        )

        if cached_result is not None:
            return cached_result

        result = generate_recommendations(
            user=user,
            user_interactions=user_interactions,
            interacted_books=interacted_books,
            catalog_books=catalog_books,
            user_book_states=user_book_states,
            config=self.config,
            limit=effective_limit,
            rng=rng,
            retriever=self.retriever,
        )

        self.cache_service.set(
            user_id=user.user_uuid,
            limit=effective_limit,
            result=result,
            catalog_version=catalog_version,
        )

        return result