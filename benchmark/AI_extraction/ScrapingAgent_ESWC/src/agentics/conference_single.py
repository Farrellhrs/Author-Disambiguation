import json
import os

# from agents import Agent  # Not used in current implementation
from crawl4ai import (
    AdaptiveConfig,
    AdaptiveCrawler,
    AsyncWebCrawler,
    CrawlerRunConfig,
)
from dotenv import load_dotenv

from models.articles import Article
from models.conferences import ConferenceMetadata, ConferenceProceeding

load_dotenv()


#
# Utils
#
def process_conference_metadata(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference name along with its location, start date, end date, topics, official URL, year, and publisher."
        "Do not miss any metadata in the entire content. Return only one JSON object."
        "Fields: 'title' (str), 'location' (str), 'start_date' (str), 'end_date' (str), 'topics' (list of str), 'url' (str), 'year' (int), and 'publisher' (str).\n\nContent:\n\n"
    )

    response = client.chat.completions.create(
        model="gpt-5",
        messages=[{"role": "user", "content": prompt + content}],
        temperature=0.0
    )

    return response.choices[0].message.content


def process_committees(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference organization committee and their roles.\n"
        "You must return a JSON object with a 'committees' key containing an array.\n"
        "Each committee member should have 'name' and 'role' fields.\n"
        "If there are no committees, return {\"committees\": []}.\n\n"
        "Example format:\n"
        '{"committees": [{"name": "John Doe", "role": "General Chair"}, {"name": "Jane Smith", "role": "Program Chair"}]}\n\n'
        "Content:\n\n"
    )

    print(f"[OpenAI API] Calling process_committees with {len(content)} chars")
    response = client.chat.completions.create(
        model="gpt-5",
        messages=[{"role": "user", "content": prompt + content}],
        temperature=0.0,
        response_format={"type": "json_object"}
    )
    print(f"[OpenAI API] Tokens used - Prompt: {response.usage.prompt_tokens}, Completion: {response.usage.completion_tokens}, Total: {response.usage.total_tokens}")
    print(f"[OpenAI API] Model: {response.model}, ID: {response.id}")

    result = response.choices[0].message.content
    parsed = json.loads(result)
    
    # Extract the committees array from the response
    if isinstance(parsed, dict) and "committees" in parsed:
        return json.dumps(parsed["committees"])
    elif isinstance(parsed, list):
        return json.dumps(parsed)
    else:
        # Try to find any array in the response
        for value in parsed.values():
            if isinstance(value, list):
                return json.dumps(value)
    
    return "[]"


def process_important_dates(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the conference important dates.\n"
        "You must return a JSON object with a 'dates' key containing an array.\n"
        "Each date should have 'name' and 'date' fields.\n"
        "If there are no dates, return {\"dates\": []}.\n\n"
        "Example: {\"dates\": [{\"name\": \"Paper Submission\", \"date\": \"2025-01-15\"}]}\n\n"
        "Content:\n\n"
    )

    response = client.chat.completions.create(
        model="gpt-5",
        messages=[{"role": "user", "content": prompt + content}],
        temperature=0.0,
        response_format={"type": "json_object"}
    )

    result = response.choices[0].message.content
    parsed = json.loads(result)
    
    if isinstance(parsed, dict) and "dates" in parsed:
        return json.dumps(parsed["dates"])
    elif isinstance(parsed, list):
        return json.dumps(parsed)
    else:
        for value in parsed.values():
            if isinstance(value, list):
                return json.dumps(value)
    
    return "[]"


def process_paper_metadata(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = (
        "From the crawled content, extract the scholarly article papers that are in this conference."
        "Do not miss any metadata in the entire content. If there are none, return empty array []."
        "Return a JSON array with objects containing 'name' (str), 'abstract' (str), and 'authors' (list of str) fields.\n\nContent:\n\n"
    )

    response = client.chat.completions.create(
        model="gpt-5",
        messages=[{"role": "user", "content": prompt + content}],
        temperature=0.0
    )

    return response.choices[0].message.content


#
# Tools
#
# @function_tool
async def extract_conference_metadata(conference_url: str):
    """Extract conference's website metadata.

    :param conference_url: URL of the conference.
    :return: Conference website metadata in JSON format.
    """
    config = CrawlerRunConfig()

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(conference_url, config=config)

        if not result.success:
            return f"Crawl failed: {result.error_message}"

        return json.loads(process_conference_metadata(result.markdown))


# @function_tool
async def extract_committees(conference_url: str):
    """Extract conference's committees from the website.

    :param conference_url: URL of the conference.
    :return: Conference committees in list.
    """
    print("DEBUG: extract_committees", conference_url)

    async with AsyncWebCrawler() as crawler:
        config = AdaptiveConfig(
            strategy="embedding",
            embedding_llm_config={
                "provider": "openai/text-embedding-3-small",
                "api_token": os.getenv("OPENAI_API_KEY"),
            },
        )
        adaptive = AdaptiveCrawler(crawler)

        await adaptive.digest(
            start_url=conference_url,
            query="organizing committee",
        )

        content = adaptive.get_relevant_content(top_k=1)

        if not content:
            return []
        
        committees_text = process_committees(content[0]["content"])
        
        # Try to extract JSON from the response (handle markdown code blocks)
        try:
            if "```json" in committees_text:
                committees_text = committees_text.split("```json")[1].split("```")[0].strip()
            elif "```" in committees_text:
                committees_text = committees_text.split("```")[1].split("```")[0].strip()
            
            committees = json.loads(committees_text)
        except (json.JSONDecodeError, IndexError) as e:
            print(f"Warning: Failed to parse committees JSON: {e}")
            print(f"Raw response: {committees_text[:200]}")
            committees = []

        return committees


# @function_tool
async def extract_important_dates(conference_url: str):
    """Extract conference's important dates from the website.

    :param conference_url: URL of the conference.
    :return: Conference important dates in list.
    """
    async with AsyncWebCrawler() as crawler:
        adaptive = AdaptiveCrawler(crawler)

        queries = [
            "important dates",
            "submission deadline",
            "registration deadline",
            "notification of acceptance",
        ]

        for query in queries:
            await adaptive.digest(
                start_url=conference_url,
                query=query,
            )

        # View statistics
        adaptive.print_stats()

        # Get the most relevant content
        relevant_pages = adaptive.get_relevant_content(top_k=5)
        for page in relevant_pages:
            print(f"- {page['url']} (score: {page['score']:.2f})")

        content = adaptive.get_relevant_content(top_k=1)

        dates = (
            process_important_dates(content[0]["content"]) if content else "[]"
        )
        dates = json.loads(dates)

        return dates


# @function_tool
# async def extract_papers_accepted(conference_url: str):
#     """Extract conference's papers accepted from the website.

#     :param conference_url: URL of the conference.
#     :return: Conference accepted papers in list.
#     """

#     async with AsyncWebCrawler() as crawler:
#         config = AdaptiveConfig(
#             strategy="embedding",
#             n_query_variations=10,  # Generate 10 query variations
#             embedding_min_confidence_threshold=0.1,  # Stop if completely irrelevant
#             embedding_llm_config={
#                 "provider": "openai/text-embedding-3-small",
#                 "api_token": os.getenv("OPENAI_API_KEY"),
#             },
#         )

#         adaptive = AdaptiveCrawler(crawler, config)

#         await adaptive.digest(
#             start_url=conference_url,
#             query="pdf links of scholarly article papers that are in this conference",
#         )

#         content = adaptive.get_relevant_content(top_k=1)

#         return content

#         papers = (
#             process_paper_metadata(content[0]["content"]) if content else "[]"
#         )
#         papers = json.loads(papers)

#         return papers


# @function_tool
async def extract_papers_accepted(conference_url: str):
    """Extract conference's papers accepted from the website.

    :param conference_url: URL of the conference.
    :return: Conference accepted papers in list.
    """
    from crawl4ai import (
        BrowserConfig,
        CacheMode,
        LLMConfig,
        LLMExtractionStrategy,
    )

    # 1. Define the LLM extraction strategy
    llm_strategy = LLMExtractionStrategy(
        llm_config=LLMConfig(
            provider="openai/gpt-5", api_token=os.getenv("OPENAI_API_KEY")
        ),
        schema=Article.model_json_schema(),  # Or use model_json_schema()
        extraction_type="schema",
        instruction="Extract all scholarly article objects with 'name', 'authors', and 'url' from the content.",
        chunk_token_threshold=1000,
        overlap_rate=0.0,
        apply_chunking=True,
        input_format="markdown",  # or "html", "fit_markdown"
        extra_args={"temperature": 0.0, "max_tokens": 800},
    )

    # 2. Build the crawler config
    crawl_config = CrawlerRunConfig(
        extraction_strategy=llm_strategy, cache_mode=CacheMode.BYPASS
    )

    # 3. Create a browser config if needed
    browser_cfg = BrowserConfig(headless=True)

    async with AsyncWebCrawler(config=browser_cfg) as crawler:
        # 4. Let's say we want to crawl a single page
        result = await crawler.arun(url=conference_url, config=crawl_config)

        if result.success:
            # 5. The extracted content is presumably JSON
            data = json.loads(result.extracted_content)

            # 6. Show usage stats
            print("extract_papers_accepted token usage:")
            llm_strategy.show_usage()  # prints token usage

            return [item for item in data]

            articles_validated = [Article.model_validate(item) for item in data]

            # return as json
            return [article.model_dump() for article in articles_validated]
        else:
            print("Error:", result.error_message)
            return []


#
# Agents
#
# manager_agent = Agent(  # Not used in current implementation
#     name="Manager Agent",
#     instructions=(
#         "From the given conference website url, extract the conference name along with its location, start date, end date, topics, official URL, year, publisher, submission deadline, acceptance rate, contact email, etc."
#         "Do not miss any metadata in the entire content. Return only one object in json format."
#         "Use as many tools as you needed."
#         "If the year is not available, don't make up one; leave it null."
#     ),
#     model="gpt-5-mini",
#     tools=[
#         extract_conference_metadata,
#         # extract_committees,
#         extract_important_dates,
#         extract_papers_accepted,
#     ],
#     output_type=ConferenceProceeding,
# )


async def run_conference_single_agent(conference_url: str):
    """Run the conference single agent to extract conference metadata.

    :param conference_url: URL of the conference.
    :return: Conference proceeding metadata.
    """
    metadata = await extract_conference_metadata(conference_url)
    committees = await extract_committees(conference_url)
    important_dates = await extract_important_dates(conference_url)
    papers_accepted = await extract_papers_accepted(conference_url)

    metadata["committees"] = committees
    metadata["important_dates"] = important_dates
    metadata["papers_accepted"] = papers_accepted

    return metadata
