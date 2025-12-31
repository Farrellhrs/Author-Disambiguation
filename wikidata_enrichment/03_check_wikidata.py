"""
Step 3: Check if disambiguated authors exist in Wikidata
Uses SPARQL to query Wikidata for each author
"""

import json
import os
import time
from typing import Dict, List, Optional, Tuple

from SPARQLWrapper import JSON, SPARQLWrapper


WIKIDATA_ENDPOINT = "https://query.wikidata.org/sparql"


def create_sparql_client() -> SPARQLWrapper:
    """Create a SPARQL client for Wikidata."""
    sparql = SPARQLWrapper(WIKIDATA_ENDPOINT)
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader("User-Agent", "AuthorDisambiguationBot/1.0 (educational research)")
    return sparql


def search_author_by_name(name: str) -> List[Dict]:
    """
    Search Wikidata for a person by name.
    Returns list of matching entities.
    """
    sparql = create_sparql_client()
    
    # SPARQL query to search for humans by name
    query = f"""
    SELECT DISTINCT ?person ?personLabel ?personDescription ?orcid ?googleScholarId WHERE {{
      ?person wdt:P31 wd:Q5 .  # instance of human
      ?person rdfs:label ?label .
      FILTER(LANG(?label) = "en")
      FILTER(CONTAINS(LCASE(?label), LCASE("{name}")))
      
      OPTIONAL {{ ?person wdt:P496 ?orcid }}  # ORCID
      OPTIONAL {{ ?person wdt:P1960 ?googleScholarId }}  # Google Scholar ID
      
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    LIMIT 10
    """
    
    sparql.setQuery(query)
    sparql.setTimeout(30)  # 30 second timeout
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            results = sparql.query().convert()
            
            matches = []
            for result in results["results"]["bindings"]:
                matches.append({
                    "qid": result["person"]["value"].split("/")[-1],
                    "name": result.get("personLabel", {}).get("value", ""),
                    "description": result.get("personDescription", {}).get("value", ""),
                    "orcid": result.get("orcid", {}).get("value"),
                    "google_scholar_id": result.get("googleScholarId", {}).get("value")
                })
            
            return matches
        
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 10 * (2 ** attempt)  # 10, 20, 40 seconds (exponential backoff)
                print(f"  Retry {attempt + 1}/{max_retries - 1} after error: {e} (waiting {wait_time}s)")
                time.sleep(wait_time)
            else:
                print(f"  Error querying Wikidata for {name} after {max_retries} attempts: {e}")
                return []


def search_author_by_orcid(orcid_id: str) -> Optional[Dict]:
    """
    Search Wikidata for a person by ORCID ID.
    """
    sparql = create_sparql_client()
    
    query = f"""
    SELECT ?person ?personLabel ?personDescription WHERE {{
      ?person wdt:P496 "{orcid_id}" .
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    """
    
    sparql.setQuery(query)
    sparql.setTimeout(30)
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            results = sparql.query().convert()
            
            bindings = results["results"]["bindings"]
            if bindings:
                result = bindings[0]
                return {
                    "qid": result["person"]["value"].split("/")[-1],
                    "name": result.get("personLabel", {}).get("value", ""),
                    "description": result.get("personDescription", {}).get("value", ""),
                    "orcid": orcid_id
                }
        
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 10 * (2 ** attempt)  # 10, 20, 40 seconds
                print(f"  Retry {attempt + 1}/{max_retries - 1} for ORCID {orcid_id} (waiting {wait_time}s)")
                time.sleep(wait_time)
            else:
                print(f"  Error querying Wikidata for ORCID {orcid_id}: {e}")
    
    return None


def search_author_by_google_scholar_id(gs_id: str) -> Optional[Dict]:
    """
    Search Wikidata for a person by Google Scholar ID.
    """
    sparql = create_sparql_client()
    
    query = f"""
    SELECT ?person ?personLabel ?personDescription ?orcid WHERE {{
      ?person wdt:P1960 "{gs_id}" .
      OPTIONAL {{ ?person wdt:P496 ?orcid }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    """
    
    sparql.setQuery(query)
    
    try:
        results = sparql.query().convert()
        
        bindings = results["results"]["bindings"]
        if bindings:
            result = bindings[0]
            return {
                "qid": result["person"]["value"].split("/")[-1],
                "name": result.get("personLabel", {}).get("value", ""),
                "description": result.get("personDescription", {}).get("value", ""),
                "google_scholar_id": gs_id,
                "orcid": result.get("orcid", {}).get("value")
            }
    
    except Exception as e:
        print(f"Error querying Wikidata for Google Scholar ID {gs_id}: {e}")
    
    return None


def check_author_in_wikidata(author: Dict) -> Tuple[bool, Optional[Dict]]:
    """
    Check if an author exists in Wikidata.
    Tries multiple identifiers: ORCID, Google Scholar ID, then name.
    
    Returns:
        Tuple of (found: bool, wikidata_entity: Dict or None)
    """
    name = author.get("input_name", "")
    
    # Try ORCID first (most reliable)
    orcid_data = author.get("orcid", [])
    if orcid_data:
        for orcid in orcid_data:
            orcid_id = orcid.get("orcid_id")
            if orcid_id:
                result = search_author_by_orcid(orcid_id)
                if result:
                    result["match_source"] = "orcid"
                    return True, result
                time.sleep(2)  # Delay between ORCID queries
    
    # Try Google Scholar ID
    gs_data = author.get("google_scholar", {})
    if gs_data:
        gs_id = gs_data.get("scholar_id")
        if gs_id:
            time.sleep(2)  # Delay before GS query
            result = search_author_by_google_scholar_id(gs_id)
            if result:
                result["match_source"] = "google_scholar_id"
                return True, result
    
    # Fall back to name search
    time.sleep(2)  # Delay before name search
    name_matches = search_author_by_name(name)
    if name_matches:
        # Return the first match but mark it as needing verification
        match = name_matches[0]
        match["match_source"] = "name_search"
        match["needs_verification"] = True
        match["all_name_matches"] = name_matches
        return True, match
    
    return False, None


def check_all_authors(input_file: str = "disambiguated_authors.json") -> Dict:
    """
    Check all disambiguated authors against Wikidata.
    """
    # Load disambiguated authors
    with open(input_file, "r", encoding="utf-8") as f:
        authors = json.load(f)
    
    results = {
        "in_wikidata": [],
        "not_in_wikidata": [],
        "needs_verification": []
    }
    
    print(f"\n{'=' * 60}")
    print(f"Checking {len(authors)} authors in Wikidata")
    print(f"{'=' * 60}")
    
    for i, author in enumerate(authors, 1):
        name = author.get("input_name", "Unknown")
        print(f"\n[{i}/{len(authors)}] Checking: {name}")
        
        found, wikidata_entity = check_author_in_wikidata(author)
        
        # Safely extract data with None checks
        google_scholar = author.get("google_scholar")
        google_scholar_id = google_scholar.get("scholar_id") if google_scholar else None
        
        orcid_data = author.get("orcid") or []
        orcid_ids = [o.get("orcid_id") for o in orcid_data if o and o.get("orcid_id")]
        
        author_result = {
            "name": name,
            "disambiguation_status": author.get("disambiguation_status"),
            "google_scholar_id": google_scholar_id,
            "orcid_ids": orcid_ids,
            "papers": author.get("all_papers", [])
        }
        
        if found:
            author_result["wikidata"] = wikidata_entity
            
            if wikidata_entity.get("needs_verification"):
                print(f"  ⚠️  Possible match (needs verification): {wikidata_entity.get('qid')}")
                results["needs_verification"].append(author_result)
            else:
                print(f"  ✓ Found in Wikidata: {wikidata_entity.get('qid')} ({wikidata_entity.get('name')})")
                results["in_wikidata"].append(author_result)
        else:
            print(f"  ✗ Not found in Wikidata")
            results["not_in_wikidata"].append(author_result)
        
        # Longer delay between authors to respect Wikidata rate limits
        # 8 seconds per author ensures we don't exceed ~7 requests/minute
        time.sleep(8)
    
    return results


if __name__ == "__main__":
    import sys
    
    input_file = sys.argv[1] if len(sys.argv) > 1 else "data/disambiguated_authors.json"
    
    print("=" * 60)
    print("Checking Authors in Wikidata")
    print("=" * 60)
    
    results = check_all_authors(input_file)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    print(f"In Wikidata: {len(results['in_wikidata'])}")
    print(f"Not in Wikidata: {len(results['not_in_wikidata'])}")
    print(f"Needs Verification: {len(results['needs_verification'])}")
    
    # List authors not in Wikidata
    if results["not_in_wikidata"]:
        print(f"\n{'=' * 60}")
        print("AUTHORS NOT IN WIKIDATA (to be added):")
        print("=" * 60)
        for author in results["not_in_wikidata"]:
            print(f"  - {author['name']}")
            if author.get("google_scholar_id"):
                print(f"    Google Scholar: {author['google_scholar_id']}")
            if author.get("orcid_ids"):
                print(f"    ORCID: {', '.join(filter(None, author['orcid_ids']))}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/wikidata_check_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\n✓ Results saved to {output_file}")
