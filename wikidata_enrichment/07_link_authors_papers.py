"""
Step 7: Link authors to their papers in Wikidata
Updates paper items to include author links (P50)
Updates author items to include notable works (P800)
"""

import json
import os
from typing import Dict, List, Optional

from dotenv import load_dotenv
from wikibaseintegrator import WikibaseIntegrator, wbi_login
from wikibaseintegrator.datatypes import Item
from wikibaseintegrator.wbi_config import config as wbi_config
from wikibaseintegrator.wbi_enums import ActionIfExists

load_dotenv()

# Configure wikibaseintegrator
wbi_config["MEDIAWIKI_API_URL"] = "https://www.wikidata.org/w/api.php"
wbi_config["SPARQL_ENDPOINT_URL"] = "https://query.wikidata.org/sparql"
wbi_config["WIKIBASE_URL"] = "https://www.wikidata.org"
wbi_config["USER_AGENT"] = "ScholarPaperBot/1.0 (https://github.com/your-repo; your-email@example.com) wikibaseintegrator"

# Wikidata property IDs
PROP_AUTHOR = "P50"  # author (on paper items)
PROP_NOTABLE_WORK = "P800"  # notable work (on author items)
PROP_AUTHORED = "P50"  # authored by


def get_existing_links(item_qid: str, property_id: str, login) -> List[str]:
    """
    Get existing linked items for a property.
    """
    wbi = WikibaseIntegrator(login=login)
    
    try:
        item = wbi.item.get(item_qid)
        claims = item.claims.get(property_id)
        
        if claims:
            return [c.mainsnak.datavalue["value"]["id"] for c in claims]
    except Exception as e:
        print(f"Error getting existing links: {e}")
    
    return []


def add_author_to_paper(
    paper_qid: str,
    author_qid: str,
    login=None,
    dry_run: bool = True
) -> bool:
    """
    Add author (P50) claim to a paper item.
    """
    if dry_run:
        print(f"    [DRY RUN] Would add P50 (author): {author_qid} to {paper_qid}")
        return True
    
    wbi = WikibaseIntegrator(login=login)
    
    try:
        # Check if link already exists
        existing = get_existing_links(paper_qid, PROP_AUTHOR, login)
        if author_qid in existing:
            print(f"    Link already exists: {paper_qid} -> {author_qid}")
            return True
        
        item = wbi.item.get(paper_qid)
        
        # Add author claim
        item.claims.add(
            Item(prop_nr=PROP_AUTHOR, value=author_qid),
            action_if_exists=ActionIfExists.APPEND_OR_REPLACE
        )
        
        item.write(summary=f"Adding author {author_qid}")
        print(f"    ✓ Added author to paper: {paper_qid} -> {author_qid}")
        return True
        
    except Exception as e:
        print(f"    ✗ Error: {e}")
        return False


def add_notable_work_to_author(
    author_qid: str,
    paper_qid: str,
    login=None,
    dry_run: bool = True
) -> bool:
    """
    Add notable work (P800) claim to an author item.
    """
    if dry_run:
        print(f"    [DRY RUN] Would add P800 (notable work): {paper_qid} to {author_qid}")
        return True
    
    wbi = WikibaseIntegrator(login=login)
    
    try:
        # Check if link already exists
        existing = get_existing_links(author_qid, PROP_NOTABLE_WORK, login)
        if paper_qid in existing:
            print(f"    Link already exists: {author_qid} has {paper_qid}")
            return True
        
        item = wbi.item.get(author_qid)
        
        # Add notable work claim
        item.claims.add(
            Item(prop_nr=PROP_NOTABLE_WORK, value=paper_qid),
            action_if_exists=ActionIfExists.APPEND_OR_REPLACE
        )
        
        item.write(summary=f"Adding notable work {paper_qid}")
        print(f"    ✓ Added notable work: {author_qid} <- {paper_qid}")
        return True
        
    except Exception as e:
        print(f"    ✗ Error: {e}")
        return False


def link_authors_and_papers(
    authors_file: str = "wikidata_created_authors.json",
    papers_file: str = "paper_creation_results.json",
    dry_run: bool = True
) -> Dict:
    """
    Create bidirectional links between authors and papers.
    
    - Paper -> Author (P50)
    - Author -> Paper (P800 notable work)
    """
    # Load created authors
    authors_data = {}
    if os.path.exists(authors_file):
        with open(authors_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Try both "added" and "created" keys
            author_list = data.get("added", data.get("created", []))
            for author in author_list:
                name = author.get("name")
                qid = author.get("wikidata_qid") or author.get("qid")
                if name and qid:
                    authors_data[name] = qid
    
    # Load created papers
    papers_data = {}
    if os.path.exists(papers_file):
        with open(papers_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            for paper in data.get("created", []):
                title = paper.get("title")
                qid = paper.get("qid")
                author = paper.get("author")
                if title and qid:
                    papers_data[title] = {"qid": qid, "author": author}
    
    print(f"\n{'=' * 60}")
    print("Linking Authors and Papers in Wikidata")
    if dry_run:
        print("(DRY RUN MODE)")
    print("=" * 60)
    print(f"Authors loaded: {len(authors_data)}")
    print(f"Papers loaded: {len(papers_data)}")
    
    login = None
    if not dry_run:
        try:
            username = os.getenv("WIKIDATA_USERNAME")
            password = os.getenv("WIKIDATA_PASSWORD")
            login = wbi_login.Login(user=username, password=password)
            print("✓ Logged in to Wikidata")
        except Exception as e:
            print(f"✗ Login failed: {e}")
            return {"linked": [], "failed": []}
    
    results = {
        "linked": [],
        "failed": []
    }
    
    # Link papers to authors
    print(f"\n{'=' * 40}")
    print("Adding authors to papers (P50)")
    print("=" * 40)
    
    for title, paper_info in papers_data.items():
        paper_qid = paper_info["qid"]
        author_name = paper_info["author"]
        
        if author_name in authors_data:
            author_qid = authors_data[author_name]
            
            print(f"\nPaper: {title[:50]}...")
            print(f"  Paper QID: {paper_qid}")
            print(f"  Author: {author_name} ({author_qid})")
            
            success = add_author_to_paper(paper_qid, author_qid, login, dry_run)
            
            link_info = {
                "paper_title": title,
                "paper_qid": paper_qid,
                "author_name": author_name,
                "author_qid": author_qid,
                "link_type": "P50_author"
            }
            
            if success:
                results["linked"].append(link_info)
            else:
                results["failed"].append(link_info)
    
    # Link authors to notable works
    print(f"\n{'=' * 40}")
    print("Adding notable works to authors (P800)")
    print("=" * 40)
    
    for author_name, author_qid in authors_data.items():
        print(f"\nAuthor: {author_name} ({author_qid})")
        
        # Find papers by this author
        author_papers = [
            (title, info) for title, info in papers_data.items()
            if info["author"] == author_name
        ]
        
        if not author_papers:
            print("  No papers found")
            continue
        
        # Add top papers as notable works (limit to 3)
        for title, info in author_papers[:3]:
            paper_qid = info["qid"]
            print(f"  Paper: {title[:40]}...")
            
            success = add_notable_work_to_author(author_qid, paper_qid, login, dry_run)
            
            link_info = {
                "author_name": author_name,
                "author_qid": author_qid,
                "paper_title": title,
                "paper_qid": paper_qid,
                "link_type": "P800_notable_work"
            }
            
            if success:
                results["linked"].append(link_info)
            else:
                results["failed"].append(link_info)
    
    return results


if __name__ == "__main__":
    import sys
    
    authors_file = sys.argv[1] if len(sys.argv) > 1 else "data/wikidata_created_authors.json"
    papers_file = sys.argv[2] if len(sys.argv) > 2 else "data/paper_creation_results.json"
    
    dry_run = True
    if len(sys.argv) > 3 and sys.argv[3] == "--execute":
        dry_run = False
        print("⚠️  EXECUTING IN LIVE MODE!")
        confirm = input("Create links in Wikidata? (yes/no): ")
        if confirm.lower() != "yes":
            print("Aborted.")
            sys.exit(0)
    
    print("=" * 60)
    print("Linking Authors and Papers in Wikidata")
    print("=" * 60)
    
    results = link_authors_and_papers(authors_file, papers_file, dry_run=dry_run)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    print(f"Links created: {len(results['linked'])}")
    print(f"Links failed: {len(results['failed'])}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/linking_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n✓ Results saved to {output_file}")
    
    if dry_run:
        print("\n⚠️  This was a DRY RUN. To create links, run:")
        print(f"   python 07_link_authors_papers.py {authors_file} {papers_file} --execute")
