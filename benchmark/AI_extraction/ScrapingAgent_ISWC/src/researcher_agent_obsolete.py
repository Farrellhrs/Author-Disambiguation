import asyncio
import json
import os
from asyncio import Runner
from typing import Optional

import requests

from agents import Agent, function_tool
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from serpapi import GoogleSearch

load_dotenv()


class Researcher(BaseModel):
    name: str = Field(
        ..., description="Full name of the researcher as commonly published"
    )
    affiliation: Optional[str] = Field(
        None, description="Current or most recent institutional affiliation"
    )
    dblp_id: Optional[str] = Field(
        None, description="DBLP database identifier (format: numbers/numbers)"
    )
    orcid_id: Optional[str] = Field(
        None,
        description="ORCID persistent digital identifier (format: 0000-0000-0000-0000)",
    )
    orkg_id: Optional[str] = Field(
        None, description="Open Research Knowledge Graph unique identifier"
    )
    scholar_id: Optional[str] = Field(None, description="Google Scholar profile ID")
    acm_id: Optional[str] = Field(
        None, description="ACM Digital Library author identifier"
    )
    github_username: Optional[str] = Field(
        None, description="GitHub username (without @ symbol)"
    )
    twitter_username: Optional[str] = Field(
        None, description="Twitter/X username (without @ symbol)"
    )


class ResearcherDisambiguated(BaseModel):
    id: str = Field(
        ..., description="The unique Wikidata identifier for this researcher"
    )
    name: str = Field(
        ..., description="Full name of the researcher as it appears in publications"
    )
    confidence: float = Field(
        ..., description="How certain we are this is the correct match (0.0 to 1.0)"
    )
    reasoning: str = Field(
        ...,
        description="Why we believe this researcher matches the query, including key evidence",
    )
    flag_human_reviewed: bool = Field(
        ...,
        description="Whether a human expert should verify this disambiguation result",
    )


from typing import Dict, List


def search_orcid_registry(
    client_id: str, client_secret: str, query: str, rows: int = 10
) -> List[Dict]:
    """
    Search the ORCID registry for researchers using the Public API.

    This function handles authentication (fetches an access token) and
    performs a search query against the ORCID public API.
    Results are returned as a list of dictionaries with ORCID ID, name, and affiliation.

    :param client_id: ORCID Public API client ID.
    :type client_id: str
    :param client_secret: ORCID Public API client secret.
    :type client_secret: str
    :param query: The search query string using Solr syntax
                 (e.g. ``affiliation-org-name:"Massachusetts Institute of Technology"``).
    :type query: str
    :param rows: Number of results to return (default: 10).
    :type rows: int
    :return: A list of search results, each as a dictionary containing ORCID ID, name, and affiliation.
    :rtype: List[Dict]
    :raises requests.HTTPError: If the token request or search query fails.

    **Example usage:**

    ```
    results = search_orcid_registry(
        client_id="YOUR_CLIENT_ID",
        client_secret="YOUR_CLIENT_SECRET",
        query='affiliation-org-name:"Massachusetts Institute of Technology"',
        rows=5
    )
    for r in results:
        print(r["orcid"], r["name"], r["affiliation"])
    ```
    """
    # === Step 1: Get Access Token ===
    token_url = "https://orcid.org/oauth/token"
    token_payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
        "scope": "/read-public",
    }

    token_response = requests.post(token_url, data=token_payload)
    token_response.raise_for_status()
    access_token = token_response.json()["access_token"]

    # === Step 2: Search the ORCID Registry ===
    search_url = "https://pub.orcid.org/v3.0/expanded-search/"
    params = {"q": query, "rows": rows}
    headers = {"Accept": "application/json", "Authorization": f"Bearer {access_token}"}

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


def search_google_scholar_author(name: str):
    """
    Optimized Google Scholar author search using SerpAPI's dedicated profiles engine.

    - Uses `google_scholar_profiles` engine with `mauthors` for better precision.
    - Handles missing API keys and network/API errors gracefully.
    - Returns a list of author profile dicts (or empty list on failure) and prints for demo usage.
    """
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        print(
            "SERPAPI_API_KEY is not set. Please set it in your environment or .env file."
        )
        return []

    params = {
        "engine": "google_scholar",
        "q": f"author:{name.lower()}",
        "api_key": api_key,
    }

    try:
        search = GoogleSearch(params)
        results = search.get_dict()
        profiles = results.get("profiles", {})
        authors = profiles.get("authors", []) if isinstance(profiles, dict) else []

        # Basic normalization of returned authors to a compact schema
        normalized = []
        for a in authors:
            normalized.append(
                {
                    "name": a.get("name"),
                    "author_id": a.get("author_id"),
                    "affiliations": a.get("affiliations"),
                    "email": a.get("email"),
                    "cited_by": a.get("cited_by"),
                    "interests": [
                        i.get("title")
                        for i in (a.get("interests") or [])
                        if isinstance(i, dict)
                    ],
                    "link": a.get("link"),
                }
            )

        # Keep print for current script demo behavior
        print(normalized)
        return normalized
    except Exception as e:
        print(f"Error while searching Google Scholar author: {e}")
        return []


def reconcile_researchers(person: Researcher):
    """
    Find researchers with the given data from Wikidata
    :param person: Researcher
    :return:
    """
    try:
        query = {
            "q1": {
                "query": person.name,
                "type": "Q5",
                "limit": 5,
                "properties": [
                    {"pid": "P106", "v": "researcher*"},
                    {"pid": "P106", "v": "computer scientist*"},
                    {"pid": "P108", "v": f"{person.affiliation}*"},
                    {"pid": "P2456", "v": f"{person.dblp_id}*"},
                    {"pid": "P496", "v": f"{person.orcid_id}*"},
                    {"pid": "P10225", "v": f"{person.orkg_id}*"},
                    {"pid": "P1960", "v": f"{person.scholar_id}*"},
                    {"pid": "P8645", "v": f"{person.acm_id}*"},
                    {"pid": "P2037", "v": f"{person.github_username}*"},
                    {"pid": "P2002", "v": f"{person.twitter_username}*"},
                    # {"pid": "P4012", "v": f"{person['authorId']}*"} if "authorId" in person else {},
                ],
            }
        }

        response = requests.post(
            "https://wikidata.reconci.link/en/api", data={"queries": json.dumps(query)}
        )
        response.raise_for_status()
        result = response.json()

        if "result" not in result.get("q1", {}):
            return []

        return [
            {
                "id": r["id"],
                "name": r["name"],
                "score": r["score"],
                "description": r["description"],
            }
            for r in result["q1"]["result"]
        ]
    except requests.RequestException as e:
        print(f"Error fetching from Wikidata: {e}")
        return []


@function_tool
def search_researcher_from_google_scholar(name: str):
    """
    Search researcher from Google Scholar

    :param name: The name of the researcher
    :return: The list of researchers
    """
    params = {
        "engine": "google_scholar",
        "q": f"author:{name.lower()}",
        "api_key": os.getenv("SERPAPI_API_KEY"),
    }
    search = GoogleSearch(params)
    results = search.get_dict()
    authors = results["profiles"]["authors"]

    return authors


manager_agent = Agent(
    name="Manager Agent",
    instructions="""
    You are an expert author disambiguation agent. Given information about a target researcher and candidate records, determine which candidates refer to the same person.

    **Analysis Steps:**
    1. Compare names, affiliations, publications, co-authors, research topics, and unique identifiers
    2. Assess likelihood each candidate matches the target researcher
    3. Consider name variations, career moves, research evolution, and collaboration patterns
    4. Account for common issues: name changes, transliterations, multiple affiliations, career transitions
    5. Use available tools to gather additional verification data

    **Output Requirements:**
    - Return one ResearcherDisambiguated object with the best match
    - Include confidence score (0.0-1.0)
    - Provide detailed reasoning with supporting/conflicting evidence
    - Flag cases needing human review (confidence < 0.8)

    Use all available tools to make accurate disambiguation decisions.
    """,
    output_type=ResearcherDisambiguated,
)


async def main():
    researcher = Researcher(
        name="Jeff Z. Pan",
        affiliation="The University of Edinburgh, UK",
        dblp_id="59/6490",
        orcid_id="0000-0002-9779-2088",
        scholar_id="zLDAY8QAAAAJ",
        acm_id="",
        orkg_id="",
        github_username="",
        twitter_username="",
    )

    candidates = reconcile_researchers(researcher)

    if not candidates:
        print("No candidates found")
        return

    input_data = {
        "target_researcher": researcher.model_dump(),
        "candidates": candidates,
    }

    result = await Runner.run(manager_agent, json.dumps(input_data, indent=2))

    with open(os.path.join("data/processed", "researcher.json"), "w") as f:
        json.dump(json.loads(result.final_output.model_dump_json()), f)

    print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
