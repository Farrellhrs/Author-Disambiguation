"""
Step 6: Create Wikidata pages for papers
Creates scholarly article items in Wikidata
Example: https://www.wikidata.org/wiki/Q133933552
"""

import json
import os
import time
from typing import Dict, List, Optional

from dotenv import load_dotenv
from wikibaseintegrator import WikibaseIntegrator, wbi_login
from wikibaseintegrator.datatypes import ExternalID, Item, MonolingualText, String, Time
from wikibaseintegrator.wbi_config import config as wbi_config
from wikibaseintegrator.wbi_enums import ActionIfExists, WikibaseTimePrecision

load_dotenv()

# Configure wikibaseintegrator
wbi_config["MEDIAWIKI_API_URL"] = "https://www.wikidata.org/w/api.php"
wbi_config["SPARQL_ENDPOINT_URL"] = "https://query.wikidata.org/sparql"
wbi_config["WIKIBASE_URL"] = "https://www.wikidata.org"
#wbi_config["USER_AGENT"] = "ScholarPaperBot/1.0 (https://github.com/your-repo; your-email@example.com) wikibaseintegrator"

# Wikidata property IDs for papers
PROP_INSTANCE_OF = "P31"  # instance of
PROP_TITLE = "P1476"  # title
PROP_AUTHOR = "P50"  # author
PROP_AUTHOR_NAME_STRING = "P2093"  # author name string (when no Wikidata item)
PROP_PUBLICATION_DATE = "P577"  # publication date
PROP_PUBLISHED_IN = "P1433"  # published in
PROP_DOI = "P356"  # DOI
PROP_MAIN_SUBJECT = "P921"  # main subject
PROP_LANGUAGE = "P407"  # language of work
PROP_CITATION_COUNT = "P1104"  # number of citations

# Wikidata item IDs
ITEM_SCHOLARLY_ARTICLE = "Q13442814"
ITEM_ENGLISH = "Q1860"


def search_paper_in_wikidata(title: str, year: int = None) -> Optional[Dict]:
    """
    Search if a paper already exists in Wikidata.
    """
    from SPARQLWrapper import JSON, SPARQLWrapper
    
    sparql = SPARQLWrapper("https://query.wikidata.org/sparql")
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader("User-Agent", "AuthorDisambiguationBot/1.0")
    
    # Clean title for search
    clean_title = title.replace('"', '\\"').replace("'", "\\'")[:100]
    
    query = f"""
    SELECT ?paper ?paperLabel WHERE {{
      ?paper wdt:P31 wd:Q13442814 .  # scholarly article
      ?paper rdfs:label ?label .
      FILTER(LANG(?label) = "en")
      FILTER(CONTAINS(LCASE(?label), LCASE("{clean_title[:50]}")))
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    LIMIT 5
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        bindings = results["results"]["bindings"]
        if bindings:
            result = bindings[0]
            return {
                "qid": result["paper"]["value"].split("/")[-1],
                "title": result.get("paperLabel", {}).get("value", "")
            }
    except Exception as e:
        print(f"Error searching paper: {e}")
    
    return None


def create_paper_item(
    paper: Dict,
    author_qid: str = None,
    login=None,
    dry_run: bool = True
) -> Optional[str]:
    """
    Create a Wikidata item for a scholarly article.
    
    Args:
        paper: Paper information dict
        author_qid: QID of the author (if available)
        login: Wikidata login
        dry_run: If True, don't create item
    
    Returns:
        QID of created item
    """
    title = paper.get("title", "")
    if not title:
        return None
    
    print(f"\n  Creating paper: {title[:60]}...")
    
    # Check if paper already exists
    existing = search_paper_in_wikidata(title)
    if existing:
        print(f"    Already exists: {existing.get('qid')}")
        return existing.get("qid")
    
    if dry_run:
        print(f"    [DRY RUN] Would create paper item")
        print(f"      Title: {title}")
        print(f"      Year: {paper.get('year')}")
        print(f"      Venue: {paper.get('venue')}")
        return "Q_DRY_RUN"
    
    wbi = WikibaseIntegrator(login=login)
    item = wbi.item.new()
    
    # Set label (paper title)
    item.labels.set("en", title[:250])  # Wikidata has label length limits
    
    # Set description
    year = paper.get("year")
    venue = paper.get("venue", "")
    description = "scholarly article"
    if year:
        description = f"{year} scholarly article"
    if venue:
        description = f"{description} published in {venue[:100]}"
    
    item.descriptions.set("en", description[:250])
    
    # Claims
    
    # P31 (instance of) = Q13442814 (scholarly article)
    item.claims.add(Item(prop_nr=PROP_INSTANCE_OF, value=ITEM_SCHOLARLY_ARTICLE))
    
    # P1476 (title) - monolingual text
    item.claims.add(MonolingualText(
        prop_nr=PROP_TITLE,
        text=title[:400],
        language="en"
    ))
    
    # P407 (language) = Q1860 (English)
    item.claims.add(Item(prop_nr=PROP_LANGUAGE, value=ITEM_ENGLISH))
    
    # P577 (publication date)
    if year:
        item.claims.add(Time(
            prop_nr=PROP_PUBLICATION_DATE,
            time=f"+{year}-00-00T00:00:00Z",
            precision=WikibaseTimePrecision.YEAR
        ))
    
    # P50 (author) - link to author Wikidata item
    if author_qid and author_qid.startswith("Q"):
        item.claims.add(Item(prop_nr=PROP_AUTHOR, value=author_qid))
    
    # P2093 (author name string) - for authors without Wikidata items
    authors = paper.get("authors", "")
    if authors:
        # Split author string and add each
        author_names = [a.strip() for a in authors.split(",")]
        for name in author_names[:5]:  # Limit to 5 authors
            if name and len(name) > 2:
                item.claims.add(String(prop_nr=PROP_AUTHOR_NAME_STRING, value=name))
    
    max_retries = 3
    retry_delay = 60  # Start with 60 seconds
    
    for attempt in range(max_retries):
        try:
            new_item = item.write(
                summary=f"Creating scholarly article: {title[:100]}"
            )
            
            qid = new_item.id
            print(f"    ✓ Created: https://www.wikidata.org/wiki/{qid}")
            
            # Add delay after successful creation to avoid rate limiting
            time.sleep(5)
            
            return qid
        
        except Exception as e:
            error_msg = str(e)
            
            # Check if it's a rate limit error
            if "anti-abuse" in error_msg.lower() or "too many times" in error_msg.lower():
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                    print(f"    ⚠ Rate limited. Waiting {wait_time} seconds before retry...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"    ✗ Rate limit exceeded after {max_retries} attempts")
                    return None
            
            # For other errors, don't retry
            print(f"    ✗ Error: {error_msg}")
            return None
    
    # If all retries exhausted without returning
    return None


def create_papers_for_authors(
    input_file: str = "author_publications.json",
    dry_run: bool = True
) -> Dict:
    """
    Create Wikidata items for all papers.
    """
    with open(input_file, "r", encoding="utf-8") as f:
        authors = json.load(f)
    
    print(f"\n{'=' * 60}")
    print(f"Creating Wikidata items for papers")
    if dry_run:
        print("(DRY RUN MODE)")
    print("=" * 60)
    
    login = None
    if not dry_run:
        try:
            username = os.getenv("WIKIDATA_USERNAME")
            password = os.getenv("WIKIDATA_PASSWORD")
            login = wbi_login.Login(user=username, password=password)
            print("✓ Logged in to Wikidata")
        except Exception as e:
            print(f"✗ Login failed: {e}")
            return {"created": [], "failed": [], "skipped": []}
    
    results = {
        "created": [],
        "failed": [],
        "skipped": []
    }
    
    for author_idx, author in enumerate(authors, 1):
        name = author.get("name")
        author_qid = author.get("wikidata_qid")  # If we have it from Step 4
        publications = author.get("publications", [])
        
        print(f"\n{'=' * 40}")
        print(f"[{author_idx}/{len(authors)}] Author: {name}")
        print(f"Papers: {len(publications)}")
        
        for paper_idx, paper in enumerate(publications[:20], 1):  # Limit per author
            title = paper.get("title", "")
            
            print(f"  [{paper_idx}/{min(20, len(publications))}] Processing: {title[:80]}...")
            
            qid = create_paper_item(paper, author_qid, login, dry_run)
            
            paper_result = {
                "title": title,
                "author": name,
                "qid": qid
            }
            
            if qid and qid != "Q_DRY_RUN":
                results["created"].append(paper_result)
            elif qid == "Q_DRY_RUN":
                results["skipped"].append(paper_result)
            else:
                results["failed"].append(paper_result)
            
            # Save progress after each paper
            with open("data/wikidata_creation_progress.json", "w") as f:
                json.dump(results, f, indent=2)
            
            # Add delay between papers (even on failure)
            if not dry_run:
                time.sleep(10)  # 10 second delay between each paper
    
    return results


if __name__ == "__main__":
    import sys
    
    input_file = sys.argv[1] if len(sys.argv) > 1 else "data/author_publications.json"
    
    dry_run = True
    if len(sys.argv) > 2 and sys.argv[2] == "--execute":
        dry_run = False
        print("⚠️  EXECUTING IN LIVE MODE!")
        confirm = input("Create paper items in Wikidata? (yes/no): ")
        if confirm.lower() != "yes":
            print("Aborted.")
            sys.exit(0)
    
    print("=" * 60)
    print("Creating Paper Items in Wikidata")
    print("=" * 60)
    
    results = create_papers_for_authors(input_file, dry_run=dry_run)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    print(f"Created: {len(results['created'])}")
    print(f"Skipped (dry run): {len(results['skipped'])}")
    print(f"Failed: {len(results['failed'])}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/paper_creation_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to {output_file}")
    
    if dry_run:
        print("\n⚠️  This was a DRY RUN. To create items, run:")
        print(f"   python 06_create_paper_wikidata.py {input_file} --execute")
