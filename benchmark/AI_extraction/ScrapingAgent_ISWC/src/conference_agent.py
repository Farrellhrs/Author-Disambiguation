import asyncio
import json
import os
from urllib.parse import urlparse

# from agents import Runner  # Not used in current implementation
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig
from dotenv import load_dotenv

from agentics.conference_list import (
    extract_conference_list,
    extract_conference_metadata,
    process_conference_metadata,
)
from agentics.conference_single import (
    # manager_agent,  # Not used in current implementation
    run_conference_single_agent,
)
from models.conferences import ConferenceClassification

load_dotenv()


async def crawl_conference_site(url: str):
    """
    Crawl a conference website and print the markdown output.

    Args:
        url (str): The URL of the conference website to crawl.

    Returns:
        str: The markdown output from the conference website.
    """
    browser_config = BrowserConfig(headless=True)
    run_config = CrawlerRunConfig()

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url, config=run_config)

        return result.markdown


def classify_conference_page(markdown_content: str) -> ConferenceClassification:
    """Classify the type of conference page based on its markdown content.

    Args:
        markdown_content (str): The markdown content of the conference page.

    Returns:
        str: The classification label, either "conference_list", "single_conference", or "not_a_conference_page".
    """
    from openai import OpenAI

    client = OpenAI()

    prompt = f"""
    You are a classification agent. Your task is to read the simplified markdown content of a conference-related website
    and decide whether it represents:

    1. "conference_list" → A page that lists multiple conferences, proceedings, journals, or archives. CEUR-WS.org - CEUR Workshop Proceedings is also considered a conference list page. Treat arXiv as a conference list page.
    Examples: "Conference Proceedings 2024", "List of Past Conferences", "Conference Archive".
    If it is an arXiv page, classify it as "conference_list". If it is a ScienceDirect page listing journals and books, classify it as "conference_list".

    2. "single_conference" → A page about one specific conference.
    Examples: It contains metadata like conference name, acronym, year, dates, location, organizers, proceedings link.

    Instructions:
    - Look at the overall structure of the page.
    - If the page clearly contains multiple conference entries, classify as "conference_list".
    - If the page is dedicated to one event, classify as "single_conference".
    - Do not output explanations or reasoning.
    - Output must be exactly one of the three labels: "conference_list", "single_conference", or "not_a_conference_page".

    Markdown content to classify:
    {markdown_content}
    """

    response = client.chat.completions.create(
        model="gpt-5",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0
    )

    label = response.choices[0].message.content.strip().strip('"')
    return ConferenceClassification(label=label)


async def main():
    from datetime import datetime

    # url = "https://ieee-cas.org/conference-events/full-conference-list"
    # url = "https://iswc2025.semanticweb.org/"
    # url = "https://2024.icoict.org/"
    # url = "https://www.eswc2025.org/"
    # url = "https://ceur-ws.org/"
    # url = "https://ceur-ws.org/Vol-4041/"
    # url = "https://arxiv.org/"
    # url = "https://ieeexplore.ieee.org/xpl/conhome/11192824/proceeding"
    # url = "https://www.sciencedirect.com/browse/journals-and-books?subject=computer-science"
    # url = "https://www.openresearch.org/wiki/ISWC"
    # url = "https://www.openresearch.org/wiki/ISWC_2025"
    url = "https://iswc2025.semanticweb.org/"
    url = "https://www.eswc2025.org/"
    url = "https://iswc2023.semanticweb.org/"
    url = "https://iswc2022.semanticweb.org/"
    # url = "https://iswc2020.semanticweb.org/"
    # url = "https://iswc2019.semanticweb.org/"
    # url = "http://iswc2018.semanticweb.org/"

    markdown = await crawl_conference_site(url)
    page_type = classify_conference_page(markdown[:3000])

    print("Conference type", page_type.label)

    if page_type.label == "conference_list":
        conferences = await extract_conference_list(url)
        conferences_processed = []

        base = urlparse(url)
        base_url = f"{base.scheme}://{base.netloc}"

        for conference in conferences:
            conference_base = urlparse(conference["url"])
            conference_base_url = (
                f"{conference_base.scheme}://{conference_base.netloc}"
            )

            # Mark as subpage if it shares the same base domain as the main site
            conference["is_sub_page"] = conference_base_url == base_url

            # Fetch and parse the raw HTML content of the conference page
            conference["content"] = await extract_conference_metadata(
                conference["url"]
            )

            # Convert extracted content into structured JSON for easier downstream use
            conference_processed = process_conference_metadata(
                conference["content"]
            )
            conference_processed = json.loads(conference_processed)
            conferences_processed.append(conference_processed)

        # dump_json_file(
        #     "raw",
        #     f"conferences_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
        #     conferences_processed,
        # )
        # dump json file using json.dumps to ensure proper formatting
        with open(
            os.path.join(
                "data/raw",
                f"conferences_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            ),
            "w",
        ) as f:
            f.write(json.dumps(conferences_processed, indent=2))

        conferences_final = []

        for conference in conferences_processed[:20]:
            print(f"- {conference['title']} ({conference['url']})")
            result = await Runner.run(manager_agent, conference["url"])
            conferences_final.append(
                json.loads(result.final_output.model_dump_json())
            )

        # dump_json_file(
        #     "processed",
        #     f"conference_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
        #     conferences_final,
        # )
        with open(
            os.path.join(
                "data/processed",
                f"conferences_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            ),
            "w",
        ) as f:
            f.write(json.dumps(conferences_processed, indent=2))

    elif page_type.label == "single_conference":
        result = await run_conference_single_agent(url)
        # result = await Runner.run(manager_agent, url)

        with open(
            os.path.join(
                "data/processed",
                f"conference_single_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            ),
            "w",
        ) as f:
            json.dump(result, f)
            # json.dump(json.loads(result.final_output.model_dump_json()), f)

        # print(result.final_output)
    else:
        print("The page is not related to conferences.")


if __name__ == "__main__":
    # asyncio.run(main())
    import pandas as pd

    from agentics.conference_single import (
        extract_committees,
        extract_important_dates,
        extract_papers_accepted,
    )

    iswc_conferences = pd.read_excel("data/iswc20022025.xlsx")

    for index, row in iswc_conferences.iterrows():
        print(f"Processing for conference {row['name']}")

        if row["base_url"] == "-":
            print("Skipping due to the conference website not available")
            committees = []
            accepted_papers = []
            important_dates = []
        else:
            committees = asyncio.run(extract_committees(row["committees_url"]))
            accepted_papers = asyncio.run(
                extract_papers_accepted(row["accepted_papers_url"])
            )
            important_dates = asyncio.run(
                extract_important_dates(row["important_dates_url"])
            )

        accepted_papers_json = json.dumps(accepted_papers, indent=2)
        with open(
            f"data/processed/{row['name']}_accepted_papers.json", "w"
        ) as f:
            f.write(accepted_papers_json)

        committees_json = json.dumps(committees, indent=2)
        with open(f"data/processed/{row['name']}_committees.json", "w") as f:
            f.write(committees_json)

        important_dates_json = json.dumps(important_dates, indent=2)
        with open(
            f"data/processed/{row['name']}_important_dates.json", "w"
        ) as f:
            f.write(important_dates_json)
