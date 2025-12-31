import asyncio
import json
import os
from typing import Dict, List

from agents import (
    Agent,
    GuardrailFunctionOutput,
    InputGuardrail,
    InputGuardrailTripwireTriggered,
    Runner,
    function_tool,
)
from agents.extensions.visualization import draw_graph
from crawl4ai import (
    AdaptiveConfig,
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
from pydantic import BaseModel, Field
from src.utils import dump_json_file

load_dotenv()


class ConferenceCommittee(BaseModel):
    name: str = Field(..., description="The name of the committee")
    role: str = Field(..., description="The role of the committee")


class ConferenceImportantDate(BaseModel):
    name: str = Field(..., description="The name of the important date")
    date: str = Field(..., description="The date of the important date")


class ConferenceProceeding(BaseModel):
    title: str = Field(..., description="The title of the conference")
    location: str = Field(..., description="The location of the conference")
    start_date: str = Field(..., description="The start date of the conference")
    end_date: str = Field(..., description="The end date of the conference")
    topics: List[str] = Field(..., description="The topics of the conference")
    url: str = Field(..., description="The url of the conference")
    year: int = Field(..., description="The year of the conference")
    publisher: str = Field(..., description="The publisher of the conference")
    important_dates: List[ConferenceImportantDate] = Field(
        ..., description="The important dates of the conference"
    )
    committees: List[ConferenceCommittee] = Field(..., description="List of committees")
    accepted_papers: List[str] = Field(..., description="List of accepted papers")


# Guardrails
class ConferenceWebsiteGuardrailOutput(BaseModel):
    is_conference_website: bool
    reasoning: str


guardrail_agent = Agent(
    name="Guardrail check",
    instructions="Check if the user is providing the website content of conference(s) or not.",
    output_type=ConferenceWebsiteGuardrailOutput,
)


async def conference_website_guardrail(ctx, agent, input_data):
    result = await Runner.run(guardrail_agent, input_data, context=ctx.context)
    final_output = result.final_output_as(ConferenceWebsiteGuardrailOutput)
    return GuardrailFunctionOutput(
        output_info=final_output,
        tripwire_triggered=not final_output.is_conference_website,
    )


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


def process_committees(content: str):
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


def process_important_dates(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference important dates."
        "Do not miss any metadata in the entire content. If there are none, return empty array []."
        "Fields: 'name' (str), 'date' (str)."
        "Content:"
    )

    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt + content,
    )

    return response.output_text


@function_tool
async def extract_conference_metadata(conference_url: str):
    """Extract conference's website metadata.

    :param conference_url: URL of the conference.
    :return: Conference website metadata in JSON format.
    """
    config = CrawlerRunConfig(markdown_generator=DefaultMarkdownGenerator())

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(conference_url, config=config)

        if not result.success:
            return f"Crawl failed: {result.error_message}"

        return process_conference_metadata(result.markdown)


@function_tool
async def extract_committees(conference_url: str):
    """Extract conference's committees from the website.

    :param conference_url: URL of the conference.
    :return: Conference committees in list.
    """
    async with AsyncWebCrawler() as crawler:
        config = AdaptiveConfig(
            strategy="statistical",
            confidence_threshold=0.8,
        )
        adaptive = AdaptiveCrawler(crawler, config)

        await adaptive.digest(
            start_url=conference_url, query="organization committee and their roles"
        )

        content = adaptive.get_relevant_content(top_k=1)

        committees = process_committees(content[0]["content"]) if content else "[]"
        committees = json.loads(committees)

        return committees


@function_tool
async def extract_important_dates(conference_url: str):
    """Extract conference's important dates from the website.

    :param conference_url: URL of the conference.
    :return: Conference important dates in list.
    """
    async with AsyncWebCrawler() as crawler:
        config = AdaptiveConfig(
            strategy="embedding",
            n_query_variations=10,  # Generate 10 query variations
            embedding_min_confidence_threshold=0.1,  # Stop if completely irrelevant
            embedding_llm_config={
                "provider": "openai/text-embedding-3-small",
                "api_token": os.getenv("OPENAI_API_KEY"),
            },
        )
        adaptive = AdaptiveCrawler(crawler, config)

        queries = [
            "important date",
            "submission deadline",
            "registration deadline",
            "notification of acceptance",
        ]

        for query in queries:
            await adaptive.digest(
                start_url=conference_url,
                query=query,
            )

        content = adaptive.get_relevant_content(top_k=1)

        committees = process_important_dates(content[0]["content"]) if content else "[]"
        committees = json.loads(committees)

        return committees


@function_tool
async def extract_papers_accepted(conference_url: str):
    """Extract conference's papers accepted from the website.

    :param conference_url: URL of the conference.
    :return: Conference accepted papers in list.
    """
    async with AsyncWebCrawler() as crawler:
        config = AdaptiveConfig(
            strategy="embedding",
            n_query_variations=10,  # Generate 10 query variations
            embedding_min_confidence_threshold=0.1,  # Stop if completely irrelevant
            embedding_llm_config={
                "provider": "openai/text-embedding-3-small",
                "api_token": os.getenv("OPENAI_API_KEY"),
            },
        )
        adaptive = AdaptiveCrawler(crawler, config)

        await adaptive.digest(
            start_url=conference_url,
            query="list how many papers are accepted",
        )

        content = adaptive.get_relevant_content(top_k=1)

        committees = process_important_dates(content[0]["content"]) if content else "[]"
        committees = json.loads(committees)

        return committees


manager_agent = Agent(
    name="Manager Agent",
    instructions=(
        "From the given conference website url, extract the conference name along with its location, start date, end date, topics, official URL, year, publisher, submission deadline, acceptance rate, contact email, etc."
        "Do not miss any metadata in the entire content. Return only one object in json format."
        "Use as many tools as you needed."
    ),
    tools=[
        extract_conference_metadata,
        extract_committees,
        extract_important_dates,
        extract_papers_accepted,
    ],
    output_type=ConferenceProceeding,
)


async def main():
    try:
        url = "https://iswc2025.semanticweb.org/"
        result = await Runner.run(manager_agent, url)

        with open(os.path.join("../data/processed", "iswc_2025.json"), "w") as f:
            json.dump(json.loads(result.final_output.model_dump_json()), f)

        print(result.final_output)
    except InputGuardrailTripwireTriggered as e:
        print("Guardrail blocked this input:", e)


if __name__ == "__main__":
    asyncio.run(main())
    # draw_graph(manager_agent, filename="agent_graph")

# skala yang lebih besar websitenya
