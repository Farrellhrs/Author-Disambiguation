import json
import os
from typing import Dict

from crawl4ai import (
    AsyncWebCrawler,
    CacheMode,
    LLMConfig,
    LLMExtractionStrategy,
)
from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig

from models.conferences import ConferenceMetadata, ConferenceProceedingInitial


async def extract_conference_list(url: str, extra_instruction: str = ""):
    """
    Extract a list of conferences from a conference listing page.

    Args:
        url (str): The URL of the conference listing page.
    Returns:
        List[ConferenceProceedingInitial]: A list of conferences with their titles and URLs.
    """
    browser_config = BrowserConfig(headless=True)

    extra_args: Dict[str, int | float] = {
        "temperature": 0,
        "top_p": 0.9,
        "max_tokens": 2000,
    }

    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=1,
        page_timeout=80000,
        extraction_strategy=LLMExtractionStrategy(
            llm_config=LLMConfig(
                provider="openai/gpt-4o",
                api_token=os.getenv("OPENAI_API_KEY"),
            ),
            schema=ConferenceProceedingInitial.model_json_schema(),
            extra_headers="schema",
            instruction=(
                "From the crawled content, extract all mentioned conference names along with their URL."
                "Do not miss any conferences in the entire content."
                f"{extra_instruction}"
            ),
            extra_args=extra_args,
        ),
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url, config=run_config)

        result_json = json.loads(result.extracted_content)

        return result_json


async def extract_conference_metadata(url: str):
    browser_config = BrowserConfig(headless=True)
    config = CrawlerRunConfig()

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url, config=config)

        if not result.success:
            return f"Crawl failed: {result.error_message}"

        return result.markdown


def process_conference_metadata(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference name along with its location, start date, end date, topics, official URL, year, and publisher."
        "Do not miss any metadata in the entire content. Return only one object."
        "Fields: 'title' (str), 'location' (str), 'start_date' (str), 'end_date' (str), 'topics' (list of str), 'url' (str), 'year' (int), and 'publisher' (str)."
        "Content:"
    )

    response = client.responses.parse(
        model="gpt-5-mini",
        input=prompt + content,
        text_format=ConferenceMetadata,
    )

    return response.output_text


# mihindu
# link2
