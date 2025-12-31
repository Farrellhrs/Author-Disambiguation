"""
Step 5: Fetch all papers by each author from Google Scholar
Gets publication history for disambiguated authors
"""

import json
import os
import time
from typing import Dict, List

from dotenv import load_dotenv
from serpapi import GoogleSearch

load_dotenv()


def fetch_author_publications(author_id: str, num_articles: int = 1000) -> List[Dict]:
    """
    Fetch all publications by an author from Google Scholar.
    
    NOTE: Google Scholar API typically limits results to ~100 articles per author,
    regardless of the num_articles parameter.
    
    Args:
        author_id: Google Scholar author ID
        num_articles: Maximum number of articles to attempt to fetch (may be capped at 100 by API)
    
    Returns:
        List of article dictionaries
    """
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        print("Error: SERPAPI_API_KEY not set")
        return []
    
    all_articles = []
    start = 0
    page_size = 100
    max_retries = 3
    
    while start < num_articles:
        params = {
            "engine": "google_scholar_author",
            "author_id": author_id,
            "api_key": api_key,
            "start": start,
            "num": min(page_size, num_articles - start)
        }
        
        retry_count = 0
        success = False
        
        while retry_count < max_retries and not success:
            try:
                search = GoogleSearch(params)
                results = search.get_dict()
                
                # Check for API errors
                if "error" in results:
                    print(f"  ⚠ API Error: {results['error']}")
                    if "limit" in results['error'].lower() or "quota" in results['error'].lower():
                        print(f"  ⚠ Rate limit hit, stopping fetch for this author")
                        return all_articles
                    retry_count += 1
                    time.sleep(2)
                    continue
                
                articles = results.get("articles", [])
                
                # Debug: Show if no articles found
                if not articles and start == 0:
                    print(f"  ⚠ No articles found for author_id: {author_id}")
                    print(f"  ⚠ API Response keys: {list(results.keys())}")
                
                if not articles:
                    break
                
                for article in articles:
                    all_articles.append({
                        "title": article.get("title"),
                        "link": article.get("link"),
                        "citation_id": article.get("citation_id"),
                        "authors": article.get("authors"),
                        "publication": article.get("publication"),
                        "cited_by_count": article.get("cited_by", {}).get("value", 0),
                        "year": article.get("year")
                    })
                
                start += len(articles)
                success = True
                
                # Google Scholar API typically maxes out at 100 articles total
                if len(all_articles) >= 100:
                    break
                
                if len(articles) < page_size:
                    break
                
                time.sleep(1)  # Rate limiting
                
            except Exception as e:
                print(f"  ⚠ Error fetching articles (attempt {retry_count + 1}/{max_retries}): {e}")
                retry_count += 1
                if retry_count < max_retries:
                    time.sleep(2)
                else:
                    break
    
    return all_articles


def extract_publication_venue(publication: str) -> Dict:
    """
    Extract venue information from publication string.
    
    Args:
        publication: Publication string like "Conference Name, 2023"
    
    Returns:
        Dict with venue name, type, and year
    """
    result = {
        "venue_name": "",
        "venue_type": "unknown",  # journal, conference, workshop, etc.
        "year": None
    }
    
    if not publication:
        return result
    
    # Common conference indicators
    conference_keywords = [
        "conference", "symposium", "workshop", "proceedings",
        "ISWC", "ESWC", "WWW", "AAAI", "IJCAI", "NeurIPS", "ICML",
        "ACL", "EMNLP", "NAACL", "SIGKDD", "SIGIR", "CHI"
    ]
    
    # Common journal indicators
    journal_keywords = [
        "journal", "transactions", "review", "letters",
        "IEEE", "ACM", "Elsevier", "Springer"
    ]
    
    publication_lower = publication.lower()
    
    # Detect venue type
    if any(kw.lower() in publication_lower for kw in conference_keywords):
        result["venue_type"] = "conference"
    elif any(kw.lower() in publication_lower for kw in journal_keywords):
        result["venue_type"] = "journal"
    
    # Extract year (4 digits, typically 19xx or 20xx)
    import re
    year_match = re.search(r'\b(19|20)\d{2}\b', publication)
    if year_match:
        result["year"] = int(year_match.group())
    
    # Clean up venue name
    result["venue_name"] = publication
    
    return result


def fetch_papers_for_all_authors(input_file: str = "disambiguated_authors.json") -> List[Dict]:
    """
    Fetch papers for all disambiguated authors who have Google Scholar IDs.
    """
    # Load disambiguated authors
    with open(input_file, "r", encoding="utf-8") as f:
        authors = json.load(f)
    
    results = []
    
    # Filter authors with Google Scholar IDs
    authors_with_gs = [
        a for a in authors 
        if a.get("google_scholar") and a.get("google_scholar").get("scholar_id")
    ]
    
    print(f"\n{'=' * 60}")
    print(f"Fetching papers for {len(authors_with_gs)} authors with Google Scholar profiles")
    print("=" * 60)
    
    for i, author in enumerate(authors_with_gs, 1):
        name = author.get("input_name", "Unknown")
        gs_data = author.get("google_scholar", {})
        scholar_id = gs_data.get("scholar_id")
        
        print(f"\n[{i}/{len(authors_with_gs)}] {name} (ID: {scholar_id})")
        
        # Fetch publications
        publications = fetch_author_publications(scholar_id)
        
        print(f"  Found {len(publications)} publications")
        
        # Process each publication
        processed_pubs = []
        for pub in publications:
            venue_info = extract_publication_venue(pub.get("publication", ""))
            
            processed_pubs.append({
                "title": pub.get("title"),
                "authors": pub.get("authors"),
                "year": pub.get("year") or venue_info.get("year"),
                "venue": venue_info.get("venue_name"),
                "venue_type": venue_info.get("venue_type"),
                "citations": pub.get("cited_by_count", 0),
                "link": pub.get("link"),
                "citation_id": pub.get("citation_id")
            })
        
        author_result = {
            "name": name,
            "google_scholar_id": scholar_id,
            "orcid_ids": [o.get("orcid_id") for o in author.get("orcid", [])],
            "total_publications": len(processed_pubs),
            "publications": processed_pubs
        }
        
        results.append(author_result)
        
        time.sleep(2)  # Rate limiting between authors
    
    return results


if __name__ == "__main__":
    import sys
    
    input_file = sys.argv[1] if len(sys.argv) > 1 else "data/disambiguated_authors.json"
    
    print("=" * 60)
    print("Fetching Author Papers from Google Scholar")
    print("=" * 60)
    
    results = fetch_papers_for_all_authors(input_file)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    
    total_papers = sum(r.get("total_publications", 0) for r in results)
    print(f"Authors processed: {len(results)}")
    print(f"Total papers found: {total_papers}")
    
    # Top authors by publication count
    print("\nTop authors by publication count:")
    sorted_results = sorted(results, key=lambda x: x.get("total_publications", 0), reverse=True)
    for r in sorted_results[:10]:
        print(f"  - {r['name']}: {r['total_publications']} papers")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/author_publications.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to {output_file}")
