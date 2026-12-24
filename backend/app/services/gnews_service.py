
import logging
from typing import List, Dict, Any
from datetime import datetime, timezone

import httpx

from app.core.config import settings


logger = logging.getLogger(__name__)

GNEWS_BASE_URL = "https://gnews.io/api/v4"


class GNewsService:

    @staticmethod
    def is_configured() -> bool:
        """Check whether a real GNews API key is configured."""
        key = (settings.GNEWS_API_KEY or "").strip()

        placeholders = {
            "",
            "your_gnews_api_key_here",
            "your_actual_gnews_api_key",
            "your_actual_key_here",
            "your_api_key",
            "api_key"
        }

        return key.lower() not in placeholders

    @classmethod
    async def fetch_top_headlines(
        cls,
        category: str = "general",
        lang: str = "en",
        country: str = "in",
        max_results: int = 10,
        page: int = 1
    ) -> List[Dict[str, Any]]:

        if not cls.is_configured():
            logger.warning(
                "GNews API key is not configured. Using fallback articles."
            )
            return cls._get_mock_fallback_articles(category)

        category_map = {
            "all": "general",
            "technology": "technology",
            "business": "business",
            "sports": "sports",
            "science": "science",
            "health": "health",
            "entertainment": "entertainment",
            "politics": "nation"
        }

        mapped_category = category_map.get(
            category.lower(), "general"
        )

        params = {
            "category": mapped_category,
            "lang": lang,
            "country": country,
            "max": min(max_results, 50),
            "page": page,
            "apikey": settings.GNEWS_API_KEY
        }

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(
                    f"{GNEWS_BASE_URL}/top-headlines",
                    params=params
                )

                if response.status_code == 401:
                    logger.error("GNews API key is invalid or unauthorized.")
                    return cls._get_mock_fallback_articles(category)

                if response.status_code == 429:
                    logger.warning("GNews API rate limit reached.")
                    return cls._get_mock_fallback_articles(category)

                if response.status_code != 200:
                    logger.error(
                        "GNews headlines failed: status=%s response=%s",
                        response.status_code,
                        response.text
                    )
                    return cls._get_mock_fallback_articles(category)

                data = response.json()
                articles_raw = data.get("articles", [])

                logger.info(
                    "GNews returned %s headline articles.",
                    len(articles_raw)
                )

                return [
                    cls.normalize_article(item, category=category)
                    for item in articles_raw
                ]

        except httpx.TimeoutException:
            logger.exception("GNews headlines request timed out.")
            return cls._get_mock_fallback_articles(category)

        except Exception:
            logger.exception("Unexpected error fetching GNews headlines.")
            return cls._get_mock_fallback_articles(category)

    @classmethod
    async def search_articles(
        cls,
        query: str,
        lang: str = "en",
        country: str = "in",
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """Search articles using the GNews search endpoint."""

        if not cls.is_configured():
            logger.error(
                "GNews API key is not configured. "
                "Cannot perform external news search."
            )

            return [
                article
                for article in cls._get_mock_fallback_articles("all")
                if query.lower() in article["title"].lower()
                or query.lower() in article["description"].lower()
            ]

        params = {
            "q": query,
            "lang": lang,
            "country": country,
            "max": min(max_results, 50),
            "apikey": settings.GNEWS_API_KEY
        }

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(
                    f"{GNEWS_BASE_URL}/search",
                    params=params
                )

                if response.status_code != 200:
                    logger.error(
                        "GNews search failed: status=%s response=%s",
                        response.status_code,
                        response.text
                    )
                    return []

                data = response.json()
                articles_raw = data.get("articles", [])

                logger.info(
                    "GNews returned %s articles for query: %s",
                    len(articles_raw),
                    query
                )

                return [
                    cls.normalize_article(
                        item,
                        category="general"
                    )
                    for item in articles_raw
                ]

        except httpx.TimeoutException:
            logger.exception("GNews search request timed out.")
            return []

        except Exception:
            logger.exception("Error during GNews search.")
            return []

    @staticmethod
    def normalize_article(
        raw: Dict[str, Any],
        category: str = "General"
    ) -> Dict[str, Any]:

        published_raw = raw.get("publishedAt")

        try:
            if published_raw:
                published_at = datetime.fromisoformat(
                    published_raw.replace("Z", "+00:00")
                )
            else:
                published_at = datetime.now(timezone.utc)

        except Exception:
            published_at = datetime.now(timezone.utc)

        source = raw.get("source", {})

        source_name = (
            source.get("name", "Unknown Source")
            if isinstance(source, dict)
            else "Unknown Source"
        )

        source_url = (
            source.get("url")
            if isinstance(source, dict)
            else None
        )

        return {
            "title": raw.get("title", "Untitled Article"),
            "description": (
                raw.get("description")
                or "No description provided."
            ),
            "content": raw.get("content"),
            "source_name": source_name,
            "source_url": source_url,
            "article_url": raw.get("url", ""),
            "image_url": raw.get("image"),
            "published_at": published_at,
            "language": "en",
            "country": "in",
            "category_name": category.capitalize()
        }

    @staticmethod
    def _get_mock_fallback_articles(
        category: str
    ) -> List[Dict[str, Any]]:
        """Provides fallback articles when GNews is unavailable."""

        now = datetime.now(timezone.utc)

        all_samples = [
            {
                "title": "Quantum Computing Consortium Demonstrates Fault-Tolerant Logical Qubits",
                "description": "Engineers achieve 99.98% two-qubit gate fidelity across neutral-atom quantum processors, accelerating cryptographic and drug discovery research.",
                "content": "The breakthrough paves the way for commercial quantum error correction within standard server racks, eliminating cryogenic dilution requirements...",
                "source_name": "MIT Technology Review",
                "source_url": "https://technologyreview.com",
                "article_url": "https://example.com/quantum-logical-qubits-2026",
                "image_url": "https://images.unsplash.com/photo-1635070041078-e363dbe005cb?auto=format&fit=crop&w=800&q=80",
                "published_at": now,
                "language": "en",
                "country": "in",
                "category_name": "Technology"
            },
            {
                "title": "Global Green Hydrogen Pipeline Network Expands Across North Sea Terminals",
                "description": "Six European port authorities inaugurate bidirectional pure hydrogen transport infrastructure, reducing industrial ammonia carbon footprints by 65%.",
                "content": "Infrastructure investments total 8.4 billion euros, connecting renewable offshore wind generation directly to chemical processing clusters...",
                "source_name": "Reuters Clean Energy",
                "source_url": "https://reuters.com",
                "article_url": "https://example.com/green-hydrogen-grid-2026",
                "image_url": "https://images.unsplash.com/photo-1473341304170-971dccb5ac1e?auto=format&fit=crop&w=800&q=80",
                "published_at": now,
                "language": "en",
                "country": "in",
                "category_name": "Business"
            },
            {
                "title": "Deep Space Optical Communications Transmits 4K Video from Orbit of Mars",
                "description": "Near-infrared laser downlink tests achieve 267 Mbps throughput across 140 million miles, demonstrating next-gen interplanetary broadband.",
                "content": "Optical transceivers onboard the deep space probe established a stable link with the Palomar Observatory telescope array...",
                "source_name": "AeroSpace Gazette",
                "source_url": "https://aerospace.example.com",
                "article_url": "https://example.com/laser-comms-mars-2026",
                "image_url": "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=800&q=80",
                "published_at": now,
                "language": "en",
                "country": "in",
                "category_name": "Science"
            },
            {
                "title": "Clinical Trial Validates Targeted mRNA Therapy for Early-Stage Pancreatic Lesions",
                "description": "Phase II results demonstrate persistent T-cell response in 82% of patients receiving personalized neoantigen mRNA formulations.",
                "content": "Oncologists report minimal adverse events and robust circulating cytotoxic lymphocytes over a 36-month monitoring window...",
                "source_name": "The Lancet Oncology",
                "source_url": "https://thelancet.com",
                "article_url": "https://example.com/mrna-oncology-trial-2026",
                "image_url": "https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?auto=format&fit=crop&w=800&q=80",
                "published_at": now,
                "language": "en",
                "country": "in",
                "category_name": "Health"
            }
        ]

        if category.lower() in ("all", "general"):
            return all_samples

        return [
            article
            for article in all_samples
            if article["category_name"].lower() == category.lower()
        ] or all_samples
