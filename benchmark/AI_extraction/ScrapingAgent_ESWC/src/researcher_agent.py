import asyncio
import json
import os

import requests
from dotenv import load_dotenv
from serpapi import GoogleSearch

load_dotenv()


def fetch_researcher_from_google_scholar(name, affiliation) -> dict:
    params = {
        "engine": "google_scholar",
        "q": f"{name}, {affiliation}",
        "api_key": os.getenv("SERPAPI_API_KEY"),
    }

    search = GoogleSearch(params)
    organic_results = search.get_dict()["organic_results"]

    result = {
        "author_id": organic_results[0]["publication_info"]["authors"][0].get(
            "author_id", "-"
        ),
        "name": name,
        "affiliation": affiliation,
        "co-authors": [],
    }

    for item in organic_results:
        for author in item.get("publication_info", {}).get("authors", []):
            result["co-authors"].append(author["name"])

    result["co-authors"] = list(set(result["co-authors"]))

    return result


def fetch_researcher_detail_from_google_scholar(id: str):
    params = {
        "engine": "google_scholar_author",
        "author_id": id,
        "api_key": os.getenv("SERPAPI_API_KEY"),
    }

    search = GoogleSearch(params)
    results = search.get_dict()
    author = results.get("author")
    author["id"] = id

    return author


def fetch_researcher_from_orcid(name, affiliation):
    # === Step 1: Get Access Token ===
    token_url = "https://orcid.org/oauth/token"
    token_payload = {
        "client_id": os.getenv("ORCID_CLIENT_ID"),
        "client_secret": os.getenv("ORCID_CLIENT_SECRET"),
        "grant_type": "client_credentials",
        "scope": "/read-public",
    }

    token_response = requests.post(token_url, data=token_payload)
    token_response.raise_for_status()
    access_token = token_response.json()["access_token"]

    # === Step 2: Search the ORCID Registry ===
    search_url = "https://pub.orcid.org/v3.0/expanded-search/"
    params = {
        "q": f"{name}, {affiliation}",
        "rows": 5,
    }
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}",
    }

    search_response = requests.get(search_url, params=params, headers=headers)
    search_response.raise_for_status()
    data = search_response.json()

    # === Step 3: Format Results ===
    results = []
    for item in data.get("expanded-result", []):
        results.append(
            {
                "orcid": item.get("orcid-id"),
                "name": f"{item.get('given-names', '')} {item.get('family-name', '')}".strip(),
                "affiliation": item.get("institution-name", ""),
            }
        )
    return results


def disambiguate_with_agent(content: str):
    from openai import OpenAI

    client = OpenAI()

    prompt = """
    You are a Coordinator Agent for author name disambiguation.
    Your job is to decide whether the author extracted from a paper is the same person as one of several ORCID candidates.

    You will receive:
    1. `author_info`: The author metadata extracted from a paper (name, affiliation, email, co-authors).
    2. `candidates`: A list of ORCID profiles (each with ORCID ID, name, affiliations).

    Your task:
    - Compare the author_info with each candidate.
    - Use these signals:
      • NAME MATCH: Does the name (including family name and given name order/variations) match?
      • AFFILIATION MATCH: Is the current or past affiliation of the candidate similar to the affiliation in the paper?
      • CO-AUTHOR NETWORK: Do the author’s co-authors overlap with people typically found in the candidate’s known publications (if present)?
      • FIELD CONSISTENCY: Are the affiliations and network consistent with the expected research area (e.g., Semantic Web, Knowledge Graph, IBM Research)?
    - Choose the most likely matching ORCID (or return `null` if no good match).

    Return strictly in this JSON format:
    {
      "matched_orcid": "<ORCID ID or null>",
      "confidence": "<high | medium | low>",
      "reason": "<short explanation of why you chose this orcid or why no match>"
    }

    Be strict: If the affiliation and network do not align strongly, prefer `null`.
    If there is a clear match (name + IBM Research + Thomas J. Watson + co-authors overlap), return `high` confidence.

    Data:
    """

    response = client.chat.completions.create(
        model="gpt-5",
        messages=[{"role": "user", "content": prompt + content}],
        temperature=0.0
    )

    return response.choices[0].message.content


async def main():
    from datetime import datetime

    import pandas as pd

    from models.articles import Article

    articles: list[Article] = json.load(
        open(os.path.join("data/processed", "article_ceur_ws.json"))
    )

    list_of_authors = []
    list_of_authors_raw = []

    for article in articles:
        print(article["title"])

        for author in article.get("authors", []):
            name = author["name"]
            affiliation = author["affiliations"][0]

            try:
                result = fetch_researcher_from_google_scholar(name, affiliation)

                result["candidates"] = fetch_researcher_from_orcid(
                    name, affiliation
                )

                list_of_authors_raw.append(result)

                final = disambiguate_with_agent(json.dumps(result, indent=4))
                final = json.loads(final)

                final["paper"] = article["title"]
                final["metadata"] = fetch_researcher_detail_from_google_scholar(
                    result["author_id"]
                )

                list_of_authors.append(final)

                # suspend for a bit to avoid rate limiting
                await asyncio.sleep(5)
            except Exception as e:
                print(f"Error processing author {author['name']}: {e}")
                list_of_authors.append(
                    {
                        "matched_orcid": None,
                        "confidence": "error",
                        "reason": str(e),
                        "paper": article["title"],
                        "metadata": {
                            "name": author["name"],
                            "affiliations": author["affiliations"][0],
                        },
                    }
                )
                continue

    processed_data = {
        "disambiguated_at": datetime.now().isoformat(),
        "authors": list_of_authors,
    }

    json.dump(
        processed_data,
        open("data/processed/authors.json", "w"),
        indent=2,
    )

    json.dump(
        list_of_authors_raw,
        open("data/raw/authors.json", "w"),
        indent=2,
    )

    df = pd.json_normalize(list_of_authors)
    df.to_excel(
        f"data/processed/authors_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
        index=False,
    )
    print("Author data saved to data/processed/authors.json")
    print("Author data saved to Excel file.")


if __name__ == "__main__":
    asyncio.run(main())
    # print(fetch_researcher_from_orcid("Dali Wang", "Waseda University"))
