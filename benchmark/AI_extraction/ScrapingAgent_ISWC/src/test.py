import asyncio
import json

from crawl4ai import (
    AsyncWebCrawler,
    BFSDeepCrawlStrategy,
    CrawlerRunConfig,
    KeywordRelevanceScorer,
    LLMConfig,
    LLMExtractionStrategy,
)
from crawl4ai.content_scraping_strategy import LXMLWebScrapingStrategy

from models.conferences import ConferenceImportantDate


async def main():
    async with AsyncWebCrawler() as crawler:
        config = CrawlerRunConfig(
            deep_crawl_strategy=BFSDeepCrawlStrategy(
                max_depth=2,
                include_external=False,
                url_scorer=KeywordRelevanceScorer(
                    keywords=["important dates"],
                    weight=0.8,
                ),
                max_pages=25,
            ),
            scraping_strategy=LXMLWebScrapingStrategy(),
            # extraction_strategy=JsonCssExtractionStrategy(
            #     ConferenceImportantDate.model_json_schema()
            # ),
            extraction_strategy=LLMExtractionStrategy(
                llm_config=LLMConfig(provider="openai/gpt-4o"),
                schema=ConferenceImportantDate.model_json_schema(),
                instruction="Extract conference dates",
            ),
            verbose=True,
        )

        results = await crawler.arun("https://www.eswc2025.org/", config)

        print(f"Crawled {len(results)} pages in total")

        # Access individual results
        for result in results[:3]:  # Show first 3 results
            print(f"URL: {result.url}")
            print(f"Depth: {result.metadata.get('depth', 0)}")

        print(json.loads(results[0].extracted_content))


if __name__ == "__main__":
    asyncio.run(main())
