"""
Step 8: Verify Notable Works for "not_found" Authors
Checks if papers linked to authors (P800 - notable work) are actually written by them.
If not, removes or corrects the author attribution.
"""

import json
import os
import time
from typing import Dict, List, Optional

from dotenv import load_dotenv
from SPARQLWrapper import JSON, SPARQLWrapper
from wikibaseintegrator import WikibaseIntegrator, wbi_login
from wikibaseintegrator.wbi_config import config as wbi_config

load_dotenv()

# Configure wikibaseintegrator
wbi_config["MEDIAWIKI_API_URL"] = "https://www.wikidata.org/w/api.php"
wbi_config["SPARQL_ENDPOINT_URL"] = "https://query.wikidata.org/sparql"
wbi_config["WIKIBASE_URL"] = "https://www.wikidata.org"


def get_not_found_authors() -> List[Dict]:
    """
    Get all authors with disambiguation_status = 'not_found'
    """
    with open("data/disambiguated_authors.json", "r", encoding="utf-8") as f:
        authors = json.load(f)
    
    not_found = [a for a in authors if a.get("disambiguation_status") == "not_found"]
    return not_found


def get_author_wikidata_qid(author_name: str) -> Optional[str]:
    """
    Get Wikidata QID for an author from wikidata_created_authors.json
    """
    if not os.path.exists("data/wikidata_created_authors.json"):
        return None
    
    with open("data/wikidata_created_authors.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    
    for author in data.get("added", []):
        if author.get("name") == author_name:
            qid = author.get("wikidata_qid")
            if qid and qid.startswith("Q"):
                return qid
    
    return None


def query_notable_works(author_qid: str) -> List[Dict]:
    """
    Query Wikidata for all notable works (P800) of an author.
    Returns list of papers with their titles and QIDs.
    """
    sparql = SPARQLWrapper("https://query.wikidata.org/sparql")
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader("User-Agent", "NotableWorkChecker/1.0")
    
    query = f"""
    SELECT ?work ?workLabel WHERE {{
      wd:{author_qid} wdt:P800 ?work .
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        papers = []
        for binding in results["results"]["bindings"]:
            papers.append({
                "qid": binding["work"]["value"].split("/")[-1],
                "title": binding.get("workLabel", {}).get("value", "")
            })
        
        return papers
    
    except Exception as e:
        print(f"    Error querying notable works: {e}")
        return []


def query_papers_where_author(author_qid: str) -> List[Dict]:
    """
    Query Wikidata for all papers where this person is listed as author (P50).
    Returns list of papers with their titles and QIDs.
    """
    sparql = SPARQLWrapper("https://query.wikidata.org/sparql")
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader("User-Agent", "NotableWorkChecker/1.0")
    
    query = f"""
    SELECT ?paper ?paperLabel WHERE {{
      ?paper wdt:P50 wd:{author_qid} .
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        papers = []
        for binding in results["results"]["bindings"]:
            papers.append({
                "qid": binding["paper"]["value"].split("/")[-1],
                "title": binding.get("paperLabel", {}).get("value", "")
            })
        
        return papers
    
    except Exception as e:
        print(f"    Error querying papers: {e}")
        return []


def get_paper_authors(paper_qid: str) -> List[Dict]:
    """
    Get all authors (P50) for a specific paper from Wikidata.
    Returns list with author QIDs and names.
    """
    sparql = SPARQLWrapper("https://query.wikidata.org/sparql")
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader("User-Agent", "NotableWorkChecker/1.0")
    
    query = f"""
    SELECT ?author ?authorLabel WHERE {{
      wd:{paper_qid} wdt:P50 ?author .
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        authors = []
        for binding in results["results"]["bindings"]:
            authors.append({
                "qid": binding["author"]["value"].split("/")[-1],
                "name": binding.get("authorLabel", {}).get("value", "")
            })
        
        return authors
    
    except Exception as e:
        print(f"    Error querying paper authors: {e}")
        return []


def remove_author_from_paper(author_qid: str, paper_qid: str, login, dry_run: bool = True) -> bool:
    """
    Remove P50 (author) statement from a paper.
    """
    if dry_run:
        print(f"      [DRY RUN] Would remove author {author_qid} from paper {paper_qid}")
        return True
    
    try:
        wbi = WikibaseIntegrator(login=login)
        paper_item = wbi.item.get(entity_id=paper_qid)
        
        # Find and remove the P50 statement
        claims_to_remove = []
        for claim in paper_item.claims.get("P50", []):
            if claim.mainsnak.datavalue.get("value", {}).get("id") == author_qid:
                claims_to_remove.append(claim)
        
        for claim in claims_to_remove:
            paper_item.claims.remove(claim)
        
        paper_item.write(summary=f"Removing incorrect author {author_qid}")
        
        print(f"      ✓ Removed author from paper")
        return True
    
    except Exception as e:
        print(f"      ✗ Error removing author from paper: {e}")
        return False


def remove_notable_work_from_author(author_qid: str, paper_qid: str, login, dry_run: bool = True) -> bool:
    """
    Remove P800 (notable work) statement from an author.
    """
    if dry_run:
        print(f"      [DRY RUN] Would remove P800: paper {paper_qid} from author {author_qid}")
        return True
    
    try:
        wbi = WikibaseIntegrator(login=login)
        author_item = wbi.item.get(entity_id=author_qid)
        
        # Find and remove the P800 statement
        claims_to_remove = []
        for claim in author_item.claims.get("P800", []):
            if claim.mainsnak.datavalue.get("value", {}).get("id") == paper_qid:
                claims_to_remove.append(claim)
        
        for claim in claims_to_remove:
            author_item.claims.remove(claim)
        
        author_item.write(summary=f"Removing incorrect notable work {paper_qid}")
        
        print(f"      ✓ Removed notable work from author")
        return True
    
    except Exception as e:
        print(f"      ✗ Error removing notable work: {e}")
        return False


def clean_incorrect_papers(dry_run: bool = True):
    """
    Remove all papers incorrectly attributed to 'not_found' authors.
    Removes both P50 (author on paper) and P800 (notable work on author).
    """
    print("=" * 60)
    print("Cleaning Incorrect Papers for 'not_found' Authors")
    if dry_run:
        print("(DRY RUN MODE)")
    print("=" * 60)
    
    # Get not_found authors
    not_found_authors = get_not_found_authors()
    print(f"\nFound {len(not_found_authors)} authors with status 'not_found'")
    print("These authors were incorrectly matched to Google Scholar profiles.")
    print("Will remove ALL their paper links from Wikidata.\n")
    
    # Login to Wikidata (only if not dry run)
    login = None
    if not dry_run:
        try:
            username = os.getenv("WIKIDATA_USERNAME")
            password = os.getenv("WIKIDATA_PASSWORD")
            login = wbi_login.Login(user=username, password=password)
            print("✓ Logged in to Wikidata")
        except Exception as e:
            print(f"✗ Login failed: {e}")
            return
    
    results = {
        "processed_authors": [],
        "papers_removed_from_author": [],
        "author_removed_from_paper": []
    }
    
    for i, author in enumerate(not_found_authors, 1):
        author_name = author.get("input_name")
        print(f"\n[{i}/{len(not_found_authors)}] Processing: {author_name}")
        
        # Get Wikidata QID
        author_qid = get_author_wikidata_qid(author_name)
        if not author_qid:
            print(f"  ⚠ No Wikidata QID found (not created in Wikidata)")
            continue
        
        print(f"  Wikidata: https://www.wikidata.org/wiki/{author_qid}")
        
        # Get all papers in notable works (P800)
        notable_works = query_notable_works(author_qid)
        
        # Get all papers where listed as author (P50)
        papers_as_author = query_papers_where_author(author_qid)
        
        # Combine both lists (remove duplicates)
        all_papers = {p["qid"]: p for p in notable_works + papers_as_author}.values()
        
        if not all_papers:
            print(f"  No papers found")
            continue
        
        print(f"  Found {len(all_papers)} papers to clean:")
        
        for paper in all_papers:
            paper_qid = paper["qid"]
            paper_title = paper["title"]
            
            print(f"\n    Cleaning: {paper_title[:80]}")
            print(f"    QID: https://www.wikidata.org/wiki/{paper_qid}")
            
            # Remove P800 (notable work) from author
            if remove_notable_work_from_author(author_qid, paper_qid, login, dry_run):
                results["papers_removed_from_author"].append({
                    "author_qid": author_qid,
                    "author_name": author_name,
                    "paper_qid": paper_qid,
                    "paper_title": paper_title
                })
            
            # Remove P50 (author) from paper
            if remove_author_from_paper(author_qid, paper_qid, login, dry_run):
                results["author_removed_from_paper"].append({
                    "author_qid": author_qid,
                    "author_name": author_name,
                    "paper_qid": paper_qid,
                    "paper_title": paper_title
                })
            
            # Rate limiting
            if not dry_run:
                time.sleep(3)
        
        results["processed_authors"].append({
            "name": author_name,
            "qid": author_qid,
            "papers_cleaned": len(all_papers)
        })
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    print(f"Authors processed: {len(results['processed_authors'])}")
    print(f"P800 (notable work) removed: {len(results['papers_removed_from_author'])}")
    print(f"P50 (author) removed: {len(results['author_removed_from_paper'])}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/notable_work_verification.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n✓ Results saved to {output_file}")
    
    if results["processed_authors"]:
        print("\n📋 Cleaned authors:")
        for author in results["processed_authors"]:
            print(f"  - {author['name']}: {author['papers_cleaned']} papers unlinked")


if __name__ == "__main__":
    import sys
    
    dry_run = True
    if len(sys.argv) > 1 and sys.argv[1] == "--execute":
        dry_run = False
        print("⚠️  EXECUTING IN LIVE MODE - Will remove author-paper links!")
        confirm = input("Continue? (yes/no): ")
        if confirm.lower() != "yes":
            print("Aborted.")
            sys.exit(0)
    
    clean_incorrect_papers(dry_run=dry_run)
    
    if dry_run:
        print("\n⚠️  This was a DRY RUN. To remove links, run:")
        print("   python 08_verify_notable_works.py --execute")
