"""
Step 4: Add missing authors to Wikidata using wikibaseintegrator
Creates new Wikidata items for researchers not yet in Wikidata

IMPORTANT: This requires a Wikidata bot account with appropriate permissions.
See: https://www.wikidata.org/wiki/Wikidata:Bots
"""

import json
import os
import time
from typing import Dict, Optional

from dotenv import load_dotenv
from wikibaseintegrator import WikibaseIntegrator, wbi_login
from wikibaseintegrator.datatypes import ExternalID, Item, MonolingualText, String
from wikibaseintegrator.wbi_config import config as wbi_config

load_dotenv()

# Configure wikibaseintegrator for Wikidata
wbi_config["MEDIAWIKI_API_URL"] = "https://www.wikidata.org/w/api.php"
wbi_config["SPARQL_ENDPOINT_URL"] = "https://query.wikidata.org/sparql"
wbi_config["WIKIBASE_URL"] = "https://www.wikidata.org"
wbi_config["USER_AGENT"] = "AuthorDisambiguationBot/1.0 (https://github.com/; research@example.edu)"

# Wikidata property IDs
PROP_INSTANCE_OF = "P31"  # instance of
PROP_OCCUPATION = "P106"  # occupation
PROP_ORCID = "P496"  # ORCID iD
PROP_GOOGLE_SCHOLAR = "P1960"  # Google Scholar author ID
PROP_EMPLOYER = "P108"  # employer
PROP_AFFILIATION = "P1416"  # affiliation
PROP_GIVEN_NAME = "P735"  # given name
PROP_FAMILY_NAME = "P734"  # family name

# Wikidata item IDs
ITEM_HUMAN = "Q5"
ITEM_RESEARCHER = "Q1650915"
ITEM_COMPUTER_SCIENTIST = "Q82594"


def create_wikidata_login():
    """
    Create login credentials for Wikidata.
    Uses bot credentials from environment variables.
    """
    username = os.getenv("WIKIDATA_USERNAME")
    password = os.getenv("WIKIDATA_PASSWORD")
    
    if not username or not password:
        raise ValueError(
            "WIKIDATA_USERNAME and WIKIDATA_PASSWORD must be set in .env file.\n"
            "You need a Wikidata bot account: https://www.wikidata.org/wiki/Wikidata:Bots"
        )
    
    return wbi_login.Login(user=username, password=password)


def create_author_item(
    author: Dict,
    login,
    dry_run: bool = True
) -> Optional[str]:
    """
    Create a new Wikidata item for an author.
    
    Args:
        author: Dictionary with author information
        login: Wikidata login object
        dry_run: If True, don't actually create the item (for testing)
    
    Returns:
        QID of created item, or None if failed
    """
    name = author.get("name", "")
    
    if not name:
        print("Error: Author name is required")
        return None
    
    print(f"\nCreating Wikidata item for: {name}")
    
    wbi = WikibaseIntegrator(login=login)
    
    # Create new item
    item = wbi.item.new()
    
    # Set labels (name in English)
    item.labels.set("en", name)
    
    # Set description
    description = "researcher"
    if author.get("google_scholar_id"):
        gs_data = author.get("google_scholar", {})
        if gs_data.get("affiliations"):
            description = f"researcher at {gs_data['affiliations']}"
    
    item.descriptions.set("en", description)
    
    # Add claims (statements)
    
    # P31 (instance of) = Q5 (human)
    item.claims.add(Item(prop_nr=PROP_INSTANCE_OF, value=ITEM_HUMAN))
    
    # P106 (occupation) = Q1650915 (researcher)
    item.claims.add(Item(prop_nr=PROP_OCCUPATION, value=ITEM_RESEARCHER))
    
    # Add ORCID if available
    orcid_ids = author.get("orcid_ids", [])
    for orcid_id in orcid_ids:
        if orcid_id:
            item.claims.add(ExternalID(prop_nr=PROP_ORCID, value=orcid_id))
            print(f"  Adding ORCID: {orcid_id}")
    
    # Add Google Scholar ID if available
    gs_id = author.get("google_scholar_id")
    if gs_id:
        item.claims.add(ExternalID(prop_nr=PROP_GOOGLE_SCHOLAR, value=gs_id))
        print(f"  Adding Google Scholar ID: {gs_id}")
    
    if dry_run:
        print(f"  [DRY RUN] Would create item with:")
        print(f"    Label: {name}")
        print(f"    Description: {description}")
        print(f"    ORCID: {orcid_ids}")
        print(f"    Google Scholar: {gs_id}")
        return "Q_DRY_RUN"
    
    try:
        # Write to Wikidata
        new_item = item.write(
            summary=f"Creating researcher item for {name}"
        )
        
        qid = new_item.id
        print(f"  ✓ Created: https://www.wikidata.org/wiki/{qid}")
        return qid
    
    except Exception as e:
        error_msg = str(e)
        
        # Check if item already exists - extract QID from error message
        if "already has label" in error_msg:
            import re
            match = re.search(r'Q\d+', error_msg)
            if match:
                existing_qid = match.group(0)
                print(f"  ⚠️  Already exists: https://www.wikidata.org/wiki/{existing_qid}")
                return existing_qid  # Return existing QID instead of None
        
        print(f"  ✗ Error creating item: {e}")
        return None


def add_authors_to_wikidata(
    input_file: str = "wikidata_check_results.json",
    dry_run: bool = True
) -> Dict:
    """
    Add all authors not in Wikidata.
    
    Args:
        input_file: JSON file from Step 3 (wikidata check results)
        dry_run: If True, don't actually create items
    
    Returns:
        Dictionary with results
    """
    # Load check results
    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    authors_to_add = data.get("not_in_wikidata", [])
    
    if not authors_to_add:
        print("No authors to add to Wikidata!")
        return {"added": [], "failed": []}
    
    print(f"\n{'=' * 60}")
    print(f"Adding {len(authors_to_add)} authors to Wikidata")
    if dry_run:
        print("(DRY RUN MODE - no actual changes will be made)")
    print("=" * 60)
    
    # Login to Wikidata (only if not dry run)
    login = None
    if not dry_run:
        try:
            login = create_wikidata_login()
            print("✓ Logged in to Wikidata")
        except Exception as e:
            print(f"✗ Login failed: {e}")
            return {"added": [], "failed": authors_to_add}
    
    results = {
        "added": [],
        "failed": []
    }
    
    for i, author in enumerate(authors_to_add, 1):
        print(f"\n[{i}/{len(authors_to_add)}] Processing: {author.get('name')}")
        
        qid = create_author_item(author, login, dry_run=dry_run)
        
        if qid:
            author["wikidata_qid"] = qid
            results["added"].append(author)
        else:
            results["failed"].append(author)
        
        # Rate limiting - wait 10 seconds between items to avoid Wikidata abuse protection
        if not dry_run and i < len(authors_to_add):
            print("  Waiting 10 seconds before next item (rate limiting)...")
            time.sleep(10)
    
    return results


if __name__ == "__main__":
    import sys
    
    input_file = sys.argv[1] if len(sys.argv) > 1 else "data/wikidata_check_results.json"
    
    # Default to dry run for safety
    dry_run = True
    if len(sys.argv) > 2 and sys.argv[2] == "--execute":
        dry_run = False
        print("⚠️  EXECUTING IN LIVE MODE - Items will be created in Wikidata!")
        confirm = input("Are you sure? (yes/no): ")
        if confirm.lower() != "yes":
            print("Aborted.")
            sys.exit(0)
    
    print("=" * 60)
    print("Adding Authors to Wikidata")
    print("=" * 60)
    
    results = add_authors_to_wikidata(input_file, dry_run=dry_run)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    print(f"Added: {len(results['added'])}")
    print(f"Failed: {len(results['failed'])}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/wikidata_created_authors.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n✓ Results saved to {output_file}")
    
    if dry_run:
        print("\n⚠️  This was a DRY RUN. To actually create items, run:")
        print(f"   python 04_add_to_wikidata.py {input_file} --execute")
