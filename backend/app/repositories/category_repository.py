import uuid
from typing import Optional, List

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import NewsCategory


class CategoryRepository:

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        category_id: uuid.UUID
    ) -> Optional[NewsCategory]:
        result = await db.execute(
            select(NewsCategory).where(NewsCategory.id == category_id)
        )
        return result.scalars().first()

    @staticmethod
    async def get_by_slug(
        db: AsyncSession,
        slug: str
    ) -> Optional[NewsCategory]:
        result = await db.execute(
            select(NewsCategory).where(
                NewsCategory.slug == slug.lower()
            )
        )
        return result.scalars().first()

    @staticmethod
    async def get_all(db: AsyncSession) -> List[NewsCategory]:
        result = await db.execute(
            select(NewsCategory).order_by(NewsCategory.name)
        )
        return list(result.scalars().all())

    @classmethod
    async def get_or_create(
        cls,
        db: AsyncSession,
        name: str,
        slug: str
    ) -> NewsCategory:

        normalized_slug = slug.lower()

        stmt = (
            insert(NewsCategory)
            .values(name=name, slug=normalized_slug)
            .on_conflict_do_nothing(
                index_elements=[NewsCategory.slug]
            )
            .returning(NewsCategory)
        )

        result = await db.execute(stmt)
        category = result.scalars().first()

        await db.commit()

        if category:
            await db.refresh(category)
            return category

        existing = await cls.get_by_slug(db, normalized_slug)

        if existing:
            return existing

        raise RuntimeError(
            f"Could not create or retrieve category: {normalized_slug}"
        )