import asyncio
import json
import os
from typing import Dict

from crawl4ai import (
    AdaptiveCrawler,
    AsyncWebCrawler,
    BrowserConfig,
    CacheMode,
    CrawlerRunConfig,
    DefaultMarkdownGenerator,
    LLMConfig,
    LLMExtractionStrategy,
)
from dotenv import load_dotenv
from models.conferences import ConferenceProceeding, ConferenceProceedingInitial
from utils.json_files import dump_json_file, read_json_file
from utils.prompt import EXTRACTION_PROMPT, EXTRACTION_PROMPT_INITIAL


async def extract_structured_data_using_llm(
    url: str,
    provider: str,
    api_token: str = None,
    extra_headers: Dict[str, str] = None,
):
    print(f"\n--- Extracting Structured Data with {provider} ---")

    if api_token is None and provider != "ollama":
        print(f"API token is required for {provider}. Skipping this example.")
        return

    browser_config = BrowserConfig(headless=True)

    extra_args: Dict[str, int | float | Dict] = {
        "temperature": 0,
        "top_p": 0.9,
        "max_tokens": 2000,
    }
    if extra_headers:
        extra_args["extra_headers"] = extra_headers

    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=1,
        page_timeout=80000,
        extraction_strategy=LLMExtractionStrategy(
            llm_config=LLMConfig(provider=provider, api_token=api_token),
            schema=ConferenceProceedingInitial.model_json_schema(),
            extra_headers="schema",
            instruction=EXTRACTION_PROMPT_INITIAL,
            extra_args=extra_args,
        ),
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url, config=run_config)

        result_json = json.loads(result.extracted_content)

        dump_json_file("raw", "ieee_cas_conferences.json", result_json)


async def extract_conference_metadata(conference_url: str):
    config = CrawlerRunConfig(markdown_generator=DefaultMarkdownGenerator())

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(conference_url, config=config)

        if not result.success:
            return f"Crawl failed: {result.error_message}"

        return result.markdown


def process_conference_metadata(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference name along with its location, start date, end date, topics, official URL, year, publisher, submission deadline, acceptance rate, and contact email."
        "Do not miss any metadata in the entire content. Return only one object."
        "Fields: 'title' (str), 'location' (str), 'start_date' (str), 'end_date' (str), 'topics' (list of str), 'url' (str), 'year' (int), 'publisher' (str), 'submission_date' (str), 'organizers' (list of str)."
        "Content:"
    )

    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt + content,
    )

    return response.output_text


def extract_committee(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference organization committee and their roles."
        "Do not miss any metadata in the entire content. If there are none, return empty array []."
        "Fields: 'name' (str), 'role' (str)."
        "Content:"
    )

    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt + content,
    )

    return response.output_text


async def extract_from_conference_website(url: str):
    async with AsyncWebCrawler() as crawler:
        adaptive = AdaptiveCrawler(crawler)

        await adaptive.digest(
            start_url=url, query="organization committee and their roles"
        )

        content = adaptive.get_relevant_content(top_k=1)

        committees = extract_committee(content[0]["content"]) if content else "[]"
        committees = json.loads(committees)

        return committees


if __name__ == "__main__":
    load_dotenv()

    # step 1
    asyncio.run(
        extract_structured_data_using_llm(
            url="https://ieee-cas.org/conference-events/full-conference-list",
            provider="openai/gpt-4o",
            api_token=os.getenv("OPENAI_API_KEY"),
        )
    )

    # # step 2
    # conferences = read_json_file("raw", "ieee_cas_conferences.json")
    #
    # for conference in conferences:
    #     content = asyncio.run(extract_conference_metadata(conference_url=conference["url"]))
    #     conference["content"] = content
    #
    # dump_json_file("interim", "ieee_cas_conferences.json", conferences)
    #
    # # step 3
    # conferences = read_json_file("interim", "ieee_cas_conferences.json")
    # conferences_result = []
    #
    # for conference in conferences:
    #     json_data = json.loads(process_conference_metadata(conference["content"]))
    #     conferences_result.append(json_data)
    #
    # dump_json_file("interim", "ieee_cas_conferences.json", conferences_result)

    # step 4
    # conferences = read_json_file("interim", "ieee_cas_conferences.json")
    #
    # print(asyncio.run(extract_conference_metadata(conferences[0]["url"])))

    # for conference in conferences:
    #     content = asyncio.run(extract_conference_metadata(conference["url"]))
    #     conference["content"] = content
    #
    # dump_json_file("interim", "ieee_cas_conferences.json", conferences)

    # step 5
    # conferences = read_json_file("interim", "ieee_cas_conferences.json")

    # for conference in conferences:
    #     committees = asyncio.run(extract_from_conference_website(conference["url"]))
    #     conference["committees"] = committees

    #     print(committees[:20])

    # dump_json_file("processed", "ieee_cas_conferences.json", conferences)
