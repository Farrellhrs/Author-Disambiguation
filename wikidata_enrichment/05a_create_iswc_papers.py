"""
Step 5a: Create Wikidata items for ISWC Industry Track papers
Creates scholarly article items for the scraped ISWC papers
This should run BEFORE Step 6 (which adds Google Scholar papers)
"""

import json
import os
import time
from typing import Dict, List, Optional

from dotenv import load_dotenv
from wikibaseintegrator import WikibaseIntegrator, wbi_login
from wikibaseintegrator.datatypes import ExternalID, Item, MonolingualText, String, Time, URL
from wikibaseintegrator.wbi_config import config as wbi_config
from wikibaseintegrator.wbi_enums import ActionIfExists, WikibaseTimePrecision
from wikibaseintegrator.wbi_exceptions import ModificationFailed

load_dotenv()

# Configure wikibaseintegrator
wbi_config["MEDIAWIKI_API_URL"] = "https://www.wikidata.org/w/api.php"
wbi_config["SPARQL_ENDPOINT_URL"] = "https://query.wikidata.org/sparql"
wbi_config["WIKIBASE_URL"] = "https://www.wikidata.org"
wbi_config["USER_AGENT"] = "ISWCPaperBot/1.0 (research purposes) wikibaseintegrator"

# Wikidata property IDs
PROP_INSTANCE_OF = "P31"  # instance of
PROP_TITLE = "P1476"  # title
PROP_AUTHOR = "P50"  # author (item)
PROP_AUTHOR_NAME_STRING = "P2093"  # author name string (when no Wikidata item)
PROP_PUBLICATION_DATE = "P577"  # publication date
PROP_PUBLISHED_IN = "P1433"  # published in (item)
PROP_PART_OF = "P361"  # part of
PROP_LANGUAGE = "P407"  # language of work
PROP_FULL_WORK_URL = "P953"  # full work available at URL
PROP_NOTABLE_WORK = "P800"  # notable work

# Wikidata item IDs
ITEM_SCHOLARLY_ARTICLE = "Q13442814"
ITEM_ENGLISH = "Q1860"
ITEM_ISWC_2024 = "Q130994033"  # ISWC 2024 (you may need to create this or find the correct QID)


def load_author_wikidata_mapping(
    disambiguated_file: str = "data/disambiguated_authors.json",
    created_file: str = "data/wikidata_created_authors.json"
) -> Dict[str, str]:
    """
    Create a mapping of author names to Wikidata QIDs.
    Combines info from disambiguation and creation results.
    """
    mapping = {}
    
    # Load created authors
    if os.path.exists(created_file):
        with open(created_file, "r", encoding="utf-8") as f:
            created_data = json.load(f)
        
        for author in created_data.get("added", []):
            name = author.get("name")
            qid = author.get("wikidata_qid")
            if name and qid and qid.startswith("Q"):
                mapping[name] = qid
    
    return mapping


def search_paper_in_wikidata(title: str) -> Optional[str]:
    """
    Search if a paper already exists in Wikidata.
    Returns QID if found.
    """
    from SPARQLWrapper import JSON, SPARQLWrapper
    
    sparql = SPARQLWrapper("https://query.wikidata.org/sparql")
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader("User-Agent", "ISWCPaperBot/1.0")
    
    # Clean title for search
    clean_title = title.replace('"', '\\"').replace("'", "\\'")[:100].strip()
    
    query = f"""
    SELECT ?paper WHERE {{
      ?paper wdt:P31 wd:Q13442814 .  # scholarly article
      ?paper rdfs:label ?label .
      FILTER(LANG(?label) = "en")
      FILTER(CONTAINS(LCASE(?label), LCASE("{clean_title[:50]}")))
    }}
    LIMIT 1
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        bindings = results["results"]["bindings"]
        if bindings:
            qid = bindings[0]["paper"]["value"].split("/")[-1]
            return qid
    except Exception as e:
        print(f"    Warning: Search error: {e}")
    
    return None


def add_notable_work_to_author(author_qid: str, paper_qid: str, login, dry_run: bool = False) -> bool:
    """
    Add P800 (notable work) to an author's Wikidata item.
    
    Args:
        author_qid: Author's Wikidata QID
        paper_qid: Paper's Wikidata QID
        login: Wikidata login object
        dry_run: If True, don't actually add the claim
    
    Returns:
        True if successful, False otherwise
    """
    if dry_run:
        print(f"        [DRY RUN] Would add P800 to {author_qid}")
        return True
    
    try:
        wbi = WikibaseIntegrator(login=login)
        author_item = wbi.item.get(entity_id=author_qid)
        
        # Check if P800 already exists for this paper
        existing_works = author_item.claims.get(PROP_NOTABLE_WORK) or []
        for work in existing_works:
            if work.mainsnak.datavalue.get("value", {}).get("id") == paper_qid:
                print(f"        ✓ P800 already exists")
                return True  # Already exists
        
        # Add P800 (notable work)
        author_item.claims.add(Item(prop_nr=PROP_NOTABLE_WORK, value=paper_qid))
        author_item.write(summary=f"Adding notable work {paper_qid}")
        
        print(f"        ✓ Added P800")
        return True
    
    except Exception as e:
        print(f"        ✗ Could not add P800: {e}")
        return False


def create_iswc_paper_item(
    paper: Dict,
    author_mapping: Dict[str, str],
    login,
    dry_run: bool = True
) -> Optional[str]:
    """
    Create a Wikidata item for an ISWC Industry Track paper.
    
    Args:
        paper: Paper dict from industry_track_papers.json
        author_mapping: Dict mapping author names to Wikidata QIDs
        login: Wikidata login
        dry_run: If True, don't create item
    
    Returns:
        QID of created item
    """
    title = paper.get("title", "").strip()
    if not title:
        return None
    
    print(f"\n  Creating: {title[:70]}...")
    
    # Check if paper already exists
    existing_qid = search_paper_in_wikidata(title)
    if existing_qid:
        print(f"    ✓ Already exists: https://www.wikidata.org/wiki/{existing_qid}")
        return existing_qid
    
    if dry_run:
        print(f"    [DRY RUN] Would create paper item")
        print(f"      Title: {title}")
        print(f"      Authors: {', '.join(paper.get('authors', []))}")
        print(f"      PDF: {paper.get('pdf_url', '')}")
        return "Q_DRY_RUN"
    
    wbi = WikibaseIntegrator(login=login)
    item = wbi.item.new()
    
    # Label and description
    # Remove newlines from title for Wikidata compatibility
    clean_title = title.replace('\n', ' ').replace('\r', ' ').strip()
    item.labels.set("en", clean_title[:250])
    item.descriptions.set("en", "2024 scholarly article from ISWC Industry Track"[:250])
    
    # P31 (instance of) = Q13442814 (scholarly article)
    item.claims.add(Item(prop_nr=PROP_INSTANCE_OF, value=ITEM_SCHOLARLY_ARTICLE))
    
    # P1476 (title) - monolingual text
    item.claims.add(MonolingualText(
        prop_nr=PROP_TITLE,
        text=clean_title[:400],
        language="en"
    ))
    
    # P407 (language) = Q1860 (English)
    item.claims.add(Item(prop_nr=PROP_LANGUAGE, value=ITEM_ENGLISH))
    
    # P577 (publication date) - 2024
    item.claims.add(Time(
        prop_nr=PROP_PUBLICATION_DATE,
        time="+2024-00-00T00:00:00Z",
        precision=WikibaseTimePrecision.YEAR
    ))
    
    # P953 (full work available at URL) - PDF link
    pdf_url = paper.get("pdf_url")
    if pdf_url:
        item.claims.add(URL(prop_nr=PROP_FULL_WORK_URL, value=pdf_url))
    
    # Add authors
    authors = paper.get("authors", [])
    for author_name in authors:
        author_qid = author_mapping.get(author_name)
        
        if author_qid and author_qid.startswith("Q"):
            # P50 (author) - linked to Wikidata item
            item.claims.add(Item(prop_nr=PROP_AUTHOR, value=author_qid))
            print(f"      Linking author: {author_name} ({author_qid})")
        else:
            # P2093 (author name string) - plain text
            item.claims.add(String(prop_nr=PROP_AUTHOR_NAME_STRING, value=author_name))
            print(f"      Adding author name: {author_name} (no QID)")
    
    # Retry logic for rate limiting
    max_retries = 3
    retry_delay = 60
    
    for attempt in range(max_retries):
        try:
            new_item = item.write(
                summary=f"Creating ISWC 2024 Industry Track paper: {title[:100]}"
            )
            
            qid = new_item.id
            print(f"    ✓ Created: https://www.wikidata.org/wiki/{qid}")
            
            # Add P800 (notable work) to each author's profile
            authors = paper.get("authors", [])
            for author_name in authors:
                author_qid = author_mapping.get(author_name)
                if author_qid and author_qid.startswith("Q"):
                    print(f"      Adding P800 to {author_name} ({author_qid})...")
                    add_notable_work_to_author(author_qid, qid, login, dry_run)
                    time.sleep(2)  # Rate limiting between author updates
            
            # Delay after successful creation
            time.sleep(5)
            
            return qid
        
        except ModificationFailed as e:
            error_msg = str(e)
            
            # Check if item already exists (from error message)
            if "already has label" in error_msg:
                import re
                match = re.search(r'Q\d+', error_msg)
                if match:
                    existing_qid = match.group(0)
                    print(f"    ✓ Already exists: https://www.wikidata.org/wiki/{existing_qid}")
                    
                    # Add P800 (notable work) to each author's profile for existing paper too
                    print(f"      Checking P800 for existing paper...")
                    authors = paper.get("authors", [])
                    for author_name in authors:
                        author_qid = author_mapping.get(author_name)
                        if author_qid and author_qid.startswith("Q"):
                            print(f"      Adding P800 to {author_name} ({author_qid})...")
                            add_notable_work_to_author(author_qid, existing_qid, login, dry_run)
                            time.sleep(2)  # Rate limiting between author updates
                    
                    return existing_qid
            
            # Re-raise if it's a different ModificationFailed error
            print(f"    ✗ Error creating item: {e}")
            return None
        
        except Exception as e:
            error_msg = str(e)
            
            # Check for rate limit
            if "anti-abuse" in error_msg.lower() or "too many times" in error_msg.lower():
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)
                    print(f"    ⚠ Rate limited. Waiting {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"    ✗ Rate limit exceeded after {max_retries} attempts")
                    return None
                    return existing_qid
            
            print(f"    ✗ Error: {error_msg[:200]}")
            return None
    
    return None


def create_iswc_papers(
    papers_file: str = "data/industry_track_papers.json",
    dry_run: bool = True
) -> Dict:
    """
    Create Wikidata items for all ISWC Industry Track papers.
    """
    # Load papers
    with open(papers_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    papers = data.get("papers", [])
    
    print(f"\n{'=' * 60}")
    print(f"Creating Wikidata items for ISWC Industry Track papers")
    print(f"Total papers: {len(papers)}")
    if dry_run:
        print("(DRY RUN MODE)")
    print("=" * 60)
    
    # Load author-to-QID mapping
    author_mapping = load_author_wikidata_mapping()
    print(f"\nLoaded Wikidata QIDs for {len(author_mapping)} authors")
    
    # Login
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
    
    for i, paper in enumerate(papers, 1):
        print(f"\n[{i}/{len(papers)}] Processing paper #{paper.get('paper_number')}:")
        
        qid = create_iswc_paper_item(paper, author_mapping, login, dry_run)
        
        paper_result = {
            "paper_number": paper.get("paper_number"),
            "title": paper.get("title"),
            "qid": qid,
            "authors": paper.get("authors", [])
        }
        
        if qid and qid != "Q_DRY_RUN":
            results["created"].append(paper_result)
        elif qid == "Q_DRY_RUN":
            results["skipped"].append(paper_result)
        else:
            results["failed"].append(paper_result)
        
        # Add delay between papers
        if not dry_run:
            print("  Waiting 10 seconds before next paper...")
            time.sleep(10)
    
    return results


if __name__ == "__main__":
    import sys
    
    papers_file = sys.argv[1] if len(sys.argv) > 1 else "data/industry_track_papers.json"
    
    dry_run = True
    if len(sys.argv) > 2 and sys.argv[2] == "--execute":
        dry_run = False
        print("⚠️  EXECUTING IN LIVE MODE!")
        confirm = input("Create ISWC paper items in Wikidata? (yes/no): ")
        if confirm.lower() != "yes":
            print("Aborted.")
            sys.exit(0)
    
    print("=" * 60)
    print("Creating ISWC Industry Track Papers in Wikidata")
    print("=" * 60)
    
    results = create_iswc_papers(papers_file, dry_run=dry_run)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    print(f"Created: {len(results['created'])}")
    print(f"Skipped (dry run): {len(results['skipped'])}")
    print(f"Failed: {len(results['failed'])}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/iswc_papers_created.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n✓ Results saved to {output_file}")
    
    if dry_run:
        print("\n⚠️  This was a DRY RUN. To create items, run:")
        print(f"   python 05a_create_iswc_papers.py {papers_file} --execute")
