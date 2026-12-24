
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User
from app.models.user_interest import UserInterest
from app.services.news_service import NewsService
from app.services.history_service import HistoryService
from app.services.bookmark_service import BookmarkService
from app.ml.recommendation import RecommendationEngine
from app.schemas.news import NewsArticleResponse


class RecommendationService:

    @classmethod
    async def get_personalized_recommendations(
        cls,
        db: AsyncSession,
        user: User,
        limit: int = 10
    ) -> List[NewsArticleResponse]:

        # 1. Gather candidate articles
        candidates, _ = await NewsService.get_news_feed(
            db,
            page=1,
            size=40
        )

        # 2. Explicitly load user interests and their categories
        result = await db.execute(
            select(User)
            .options(
                selectinload(User.interests)
                .selectinload(UserInterest.category)
            )
            .where(User.id == user.id)
        )

        loaded_user = result.scalars().first()

        # 3. Gather user history and bookmarks
        history = await HistoryService.get_user_history(
            db,
            user_id=user.id,
            limit=20
        )

        bookmarks = await BookmarkService.get_user_bookmarks(
            db,
            user_id=user.id
        )

        # 4. Extract history IDs
        history_ids = [str(h.id) for h in history]

        # 5. Extract bookmark information
        bookmark_texts = [
            f"{b.article.title} {b.article.category_name}"
            for b in bookmarks
            if b.article is not None
        ]

        # 6. Extract reading history information
        history_texts = [
            f"{h.title} {h.category_name}"
            for h in history
        ]

        # 7. Extract user interests
        interest_texts = []

        if loaded_user is not None:
            interest_texts = [
                interest.category.name
                for interest in loaded_user.interests
                if interest.category is not None
            ]

        # 8. Build user preference profile
        user_profile_text = " ".join(
            interest_texts + bookmark_texts + history_texts
        )

        if not user_profile_text.strip():
            user_profile_text = (
                "Technology Science Business World Innovation"
            )

        # 9. Convert candidate articles into dictionaries
        candidate_dicts = [
            article.model_dump()
            for article in candidates
        ]

        # 10. Generate personalized recommendations
        recommended = RecommendationEngine.recommend_articles(
            user_preference_text=user_profile_text,
            candidate_articles=candidate_dicts,
            exclude_article_ids=history_ids,
            top_n=limit
        )

        # 11. Return recommendation response
        return [
            NewsArticleResponse(**article)
            for article in recommended
        ]
