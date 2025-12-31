"""
Step 2: Disambiguate Authors using Google Scholar and ORCID
Takes the authors from Step 1 and finds their identifiers
"""

import json
import os
import time
from typing import Dict, List, Optional

import requests
import openai
from dotenv import load_dotenv
from serpapi import GoogleSearch

load_dotenv()


def normalize_name(name: str) -> tuple:
    """
    Normalize a name and return (first_name, last_name, all_parts).
    Handles both Western (First Last) and Asian (Last First) name orders.
    """
    name_lower = name.lower().strip()
    # Remove common prefixes/suffixes
    name_lower = name_lower.replace("dr.", "").replace("prof.", "").replace("dr ", "").replace("prof ", "")
    parts = [p.strip() for p in name_lower.split() if p.strip()]
    
    if not parts:
        return ("", "", [])
    if len(parts) == 1:
        return (parts[0], parts[0], parts)
    
    # For names with 2+ parts, try to identify first/last
    # Western: First Last
    # Asian: could be Last First
    first_name = parts[0]
    last_name = parts[-1]
    
    return (first_name, last_name, parts)


def name_similarity(name1: str, name2: str) -> float:
    """
    Calculate similarity between two names (0.0 to 1.0).
    Handles initials, abbreviations, and different orderings.
    """
    first1, last1, parts1 = normalize_name(name1)
    first2, last2, parts2 = normalize_name(name2)
    
    if not parts1 or not parts2:
        return 0.0
    
    score = 0.0
    max_score = 100.0
    
    # Last name exact match (most important)
    if last1 == last2:
        score += 40
    # Try reversed order (Asian names)
    elif first1 == last2 and last1 == first2:
        score += 35  # Likely same person, different name order
    elif last1 in last2 or last2 in last1:
        score += 15  # Partial last name match
    else:
        # Last names don't match at all - very unlikely to be the same person
        return 0.0
    
    # First name matching
    if first1 == first2:
        score += 30
    elif first1 and first2:
        # Check if one is initial of the other
        if first1[0] == first2[0]:
            if len(first1) == 1 or len(first2) == 1:
                score += 15  # Initial match
            else:
                # Both are full names but only first letter matches
                score += 10
        # Check if first name appears elsewhere
        elif first1 in parts2:
            score += 20
        elif first2 in parts1:
            score += 20
    
    # Middle name / additional parts matching
    if len(parts1) > 2 or len(parts2) > 2:
        common_parts = set(parts1) & set(parts2)
        if len(common_parts) >= 2:
            score += 15
    
    # Exact match bonus
    if set(parts1) == set(parts2):
        score += 15
    
    return min(score / max_score, 1.0)


def fetch_google_scholar_profile(name: str, affiliation: str = "") -> Optional[Dict]:
    """
    Search Google Scholar for an author and return their profile.
    Uses google_scholar engine to search for papers by author, then extracts author_id.
    Uses strict name matching to avoid false positives.
    """
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        print("Warning: SERPAPI_API_KEY not set")
        return None
    
    # Parse the search name
    search_first, search_last, search_parts = normalize_name(name)
    
    if not search_parts:
        return None
    
    # Try multiple search queries - prioritize exact matches
    search_queries = [
        f'author:"{name}"',  # Exact author search
    ]
    
    # Also try reversed name order for Asian names
    if len(search_parts) >= 2:
        reversed_name = f"{search_parts[-1]} {' '.join(search_parts[:-1])}"
        search_queries.append(f'author:"{reversed_name}"')
    
    best_match = None
    best_similarity = 0.0
    
    for query in search_queries:
        params = {
            "engine": "google_scholar",
            "q": query,
            "api_key": api_key,
            "num": 20,
        }
        
        # Retry logic for network issues
        max_retries = 3
        for attempt in range(max_retries):
            try:
                search = GoogleSearch(params)
                results = search.get_dict()
                
                # Check for errors
                if "error" in results:
                    print(f"    API Error: {results['error']}")
                    break  # Don't retry API errors
                
                organic_results = results.get("organic_results", [])
                
                if not organic_results:
                    break  # No results, try next query
                
                # Find best matching author with strict matching
                for result in organic_results:
                    pub_info = result.get("publication_info", {})
                    authors = pub_info.get("authors", [])
                    
                    for author in authors:
                        author_name = author.get("name", "").strip()
                        author_id = author.get("author_id")
                        
                        if not author_id or not author_name:
                            continue
                        
                        # Calculate name similarity
                        similarity = name_similarity(name, author_name)
                        
                        # Require at least 50% similarity (last name match + some first name match)
                        if similarity >= 0.50 and similarity > best_similarity:
                            best_similarity = similarity
                            best_match = {
                                "scholar_id": author_id,
                                "name": author_name,
                                "affiliations": "",
                                "email": "",
                                "cited_by": 0,
                                "thumbnail": "",
                                "match_score": similarity
                            }
                            
                            # If we have a very high match, accept it immediately
                            if similarity >= 0.85:
                                print(f"    High confidence match: {author_name} ({similarity:.0%})")
                                return best_match
                
                break  # Success, move to next query
                            
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"    Retry {attempt + 1}/{max_retries} after error: {str(e)[:50]}")
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    print(f"Error searching Google Scholar for {name}: {e}")
                continue
    
    if best_match:
        print(f"    Best match: {best_match['name']} ({best_similarity:.0%} confidence)")
    
    return best_match


def fetch_google_scholar_author_detail(author_id: str, expected_name: str = "") -> Optional[Dict]:
    """
    Get detailed info about an author from Google Scholar.
    Optionally verify that the profile matches the expected name.
    """
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        return None
    
    params = {
        "engine": "google_scholar_author",
        "author_id": author_id,
        "api_key": api_key,
    }
    
    try:
        search = GoogleSearch(params)
        results = search.get_dict()
        
        author = results.get("author", {})
        articles = results.get("articles", [])
        
        # Verify the profile matches expected name if provided
        if expected_name and author.get("name"):
            profile_name = author.get("name")
            similarity = name_similarity(expected_name, profile_name)
            if similarity < 0.40:
                print(f"    ⚠ Profile name '{profile_name}' doesn't match expected '{expected_name}' ({similarity:.0%})")
                return None
        
        return {
            "author_id": author_id,
            "name": author.get("name"),
            "affiliations": author.get("affiliations"),
            "email": author.get("email"),
            "website": author.get("website"),
            "interests": author.get("interests", []),
            "cited_by": results.get("cited_by", {}).get("table", []),
            "articles": [
                {
                    "title": a.get("title"),
                    "link": a.get("link"),
                    "citation_id": a.get("citation_id"),
                    "authors": a.get("authors"),
                    "publication": a.get("publication"),
                    "cited_by": a.get("cited_by", {}).get("value", 0),
                    "year": a.get("year")
                }
                for a in articles[:20]  # Limit to 20 articles
            ]
        }
    except Exception as e:
        print(f"Error fetching author detail for {author_id}: {e}")
    
    return None


def fetch_orcid_profile(name: str, affiliation: str = "") -> List[Dict]:
    """
    Search ORCID for an author.
    """
    client_id = os.getenv("ORCID_CLIENT_ID")
    client_secret = os.getenv("ORCID_CLIENT_SECRET")
    
    if not client_id or not client_secret:
        print("Warning: ORCID credentials not set")
        return []
    
    # Get access token
    token_url = "https://orcid.org/oauth/token"
    token_payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
        "scope": "/read-public",
    }
    
    try:
        token_response = requests.post(token_url, data=token_payload)
        token_response.raise_for_status()
        access_token = token_response.json()["access_token"]
        
        # Search ORCID
        search_url = "https://pub.orcid.org/v3.0/expanded-search/"
        
        # Build query
        query_parts = []
        name_parts = name.split()
        if len(name_parts) >= 2:
            query_parts.append(f'given-names:"{name_parts[0]}"')
            query_parts.append(f'family-name:"{" ".join(name_parts[1:])}"')
        else:
            query_parts.append(f'given-and-family-names:"{name}"')
        
        if affiliation:
            query_parts.append(f'affiliation-org-name:"{affiliation}"')
        
        params = {
            "q": " AND ".join(query_parts),
            "rows": 5,
        }
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
        }
        
        search_response = requests.get(search_url, params=params, headers=headers)
        search_response.raise_for_status()
        data = search_response.json()
        
        results = []
        for item in data.get("expanded-result", []):
            results.append({
                "orcid_id": item.get("orcid-id"),
                "name": f"{item.get('given-names', '')} {item.get('family-name', '')}".strip(),
                "affiliations": item.get("institution-name", []),
                "emails": item.get("email", [])
            })
        
        return results
    
    except Exception as e:
        print(f"Error searching ORCID for {name}: {e}")
        return []


def query_openai(prompt: str) -> Dict:
    """
    Query OpenAI GPT-4.1 to decide on the best candidate.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY not found.")
        return {"matched_candidate": "NONE", "confidence": "low", "reason": "API Key missing"}

    client = openai.OpenAI(api_key=api_key)

    try:
        response = client.chat.completions.create(
            model="gpt-4.1",
            messages=[
                {"role": "system", "content": "You are an expert at author disambiguation. Always respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.0
        )
        content = response.choices[0].message.content
        return json.loads(content)
    except Exception as e:
        print(f"OpenAI API Error: {e}")
        return {"matched_candidate": "NONE", "confidence": "low", "reason": str(e)}


def create_disambiguation_prompt(author_name: str, paper_title: str, co_authors: List[str], candidates: List[Dict]) -> str:
    """
    Create prompt for LLM to select best matching candidate.
    """
    prompt = f"""You are a Coordinator Agent for author name disambiguation.
Your job is to decide which candidate profile best matches the author of a given publication.

Author Name: {author_name}

Publication to Match:
- Title: {paper_title}
- Co-authors: {', '.join(co_authors[:10]) if co_authors else 'N/A'}

Candidate Profiles:
"""

    for i, candidate in enumerate(candidates, 1):
        source_data = candidate.get("source_data", {})
        
        # Extract details based on source
        if candidate["source"] == "google_scholar":
            detail = source_data.get("detail", {})
            articles = detail.get("articles", [])
            top_venues = list(set([a.get("publication") for a in articles if a.get("publication")]))[:3]
            top_coauthors = [] # Hard to extract from simple list without processing
            affiliations = candidate["affiliation"]
            num_pubs = len(articles) if articles else "Unknown"
        else: # ORCID
            affiliations = candidate["affiliation"]
            top_venues = "N/A"
            num_pubs = "Unknown"
            
        prompt += f"\n{i}. Candidate {i} ({candidate['source']} - {candidate['id']}):\n"
        prompt += f"   - Name: {candidate['name']}\n"
        prompt += f"   - Affiliations: {affiliations}\n"
        prompt += f"   - Typical venues: {', '.join(top_venues) if isinstance(top_venues, list) else top_venues}\n"
        prompt += f"   - Num Publications: {num_pubs}\n"

    prompt += f"""\nYour task:
Compare the publication with each candidate profile using these signals:
- NAME MATCH: Is the name consistent?
- AFFILIATION MATCH: Does the affiliation match candidate's affiliations?
- TOPIC CONSISTENCY: Do titles/venues suggest similar research areas?

Choose the most likely matching candidate number (1-{len(candidates)}).
If no good match exists, respond with "NONE".

Return ONLY a JSON object in this format:
{{
  "matched_candidate": <number or "NONE">,
  "confidence": "high" | "medium" | "low",
  "reason": "<brief explanation>"
}}
"""
    return prompt


def disambiguate_author(name: str, paper_title: str = "", co_authors: List[str] = None) -> Dict:
    """
    Disambiguate an author using multiple sources.
    """
    result = {
        "input_name": name,
        "paper_title": paper_title,
        "co_authors": co_authors or [],
        "google_scholar": None,
        "orcid": [],
        "disambiguation_status": "pending",
        "matched_identity": None
    }
    
    print(f"\nDisambiguating: {name}")
    
    # Try Google Scholar
    print(f"  Searching Google Scholar...")
    gs_profile = fetch_google_scholar_profile(name)
    if gs_profile:
        result["google_scholar"] = gs_profile
        print(f"    Found: {gs_profile.get('name')} ({gs_profile.get('affiliations', 'No affiliation')})")
        
        # Get detailed info if we have an ID - also verifies the match
        if gs_profile.get("scholar_id"):
            time.sleep(1)  # Rate limiting
            detail = fetch_google_scholar_author_detail(gs_profile["scholar_id"], expected_name=name)
            if detail:
                result["google_scholar"]["detail"] = detail
                # Update the name from the verified profile
                if detail.get("name"):
                    result["google_scholar"]["verified_name"] = detail.get("name")
            else:
                # Profile verification failed - clear the match
                print(f"    ✗ Profile verification failed, discarding match")
                result["google_scholar"] = None
    else:
        print(f"    Not found on Google Scholar")
    
    # Try ORCID
    print(f"  Searching ORCID...")
    orcid_results = fetch_orcid_profile(name)
    if orcid_results:
        result["orcid"] = orcid_results
        print(f"    Found {len(orcid_results)} ORCID profiles:")
        for orcid in orcid_results[:3]:
            print(f"      - {orcid.get('orcid_id')}: {orcid.get('name')}")
    else:
        print(f"    Not found on ORCID")
    
    # Prepare candidates for LLM
    candidates = []
    
    # Add Google Scholar candidate
    if result["google_scholar"]:
        candidates.append({
            "source": "google_scholar",
            "id": result["google_scholar"].get("scholar_id"),
            "name": result["google_scholar"].get("verified_name") or result["google_scholar"].get("name"),
            "affiliation": result["google_scholar"].get("affiliations", ""),
            "source_data": result["google_scholar"]
        })
    
    # Add ORCID candidates
    if result["orcid"]:
        for orcid in result["orcid"]:
            candidates.append({
                "source": "orcid",
                "id": orcid.get("orcid_id"),
                "name": orcid.get("name", ""),
                "affiliation": "; ".join(orcid.get("affiliations", [])),
                "source_data": orcid
            })
            
    # Use LLM to decide
    if candidates:
        prompt = create_disambiguation_prompt(name, paper_title, co_authors, candidates)
        print(f"    Querying OpenAI (GPT-4o)...")
        llm_result = query_openai(prompt)
        
        matched_idx = llm_result.get("matched_candidate")
        confidence = llm_result.get("confidence", "low")
        reason = llm_result.get("reason", "")
        
        print(f"    LLM Decision: Candidate {matched_idx} ({confidence}) - {reason}")
        
        # Parse matched_idx (handle string/int)
        idx = -1
        if isinstance(matched_idx, int):
            idx = matched_idx - 1
        elif isinstance(matched_idx, str) and matched_idx.isdigit():
            idx = int(matched_idx) - 1
            
        if idx >= 0 and idx < len(candidates):
            selected = candidates[idx]
            
            # Map confidence string to float
            conf_score = 0.9 if confidence == "high" else 0.7 if confidence == "medium" else 0.4
            
            result["matched_identity"] = {
                "source": selected["source"],
                "id": selected["id"],
                "name": selected["name"],
                "affiliation": selected["affiliation"],
                "confidence": conf_score,
                "llm_reason": reason
            }
            
            # Set status based on sources found
            if result["google_scholar"] and result["orcid"]:
                result["disambiguation_status"] = "resolved_multiple"
            elif result["google_scholar"]:
                result["disambiguation_status"] = "google_scholar_only"
            elif result["orcid"]:
                result["disambiguation_status"] = "orcid_only"
                
            print(f"    ✓ Selected: {selected['source']} - {selected['name']}")
            
        else:
            result["disambiguation_status"] = "insufficient_confidence"
            result["matched_identity"] = None
            print(f"    ✗ No match selected by LLM")
            
        result["all_candidates"] = candidates
        result["llm_response"] = llm_result
        
    else:
        result["disambiguation_status"] = "not_found"
        result["matched_identity"] = None
    
    time.sleep(1)  # Rate limiting between authors
    
    return result


def disambiguate_all_authors(papers_file: str = "industry_track_papers.json") -> List[Dict]:
    """
    Disambiguate all authors from the scraped papers.
    """
    # Load papers
    with open(papers_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    papers = data.get("papers", [])
    
    # Collect unique authors with their paper context
    author_contexts = {}
    for paper in papers:
        title = paper.get("title", "")
        authors = paper.get("authors", [])
        
        for author in authors:
            if author not in author_contexts:
                author_contexts[author] = {
                    "name": author,
                    "papers": [],
                    "co_authors": set()
                }
            
            author_contexts[author]["papers"].append(title)
            author_contexts[author]["co_authors"].update(
                [a for a in authors if a != author]
            )
    
    # Disambiguate each author
    results = []
    total = len(author_contexts)
    
    print(f"\n{'=' * 60}")
    print(f"Disambiguating {total} unique authors")
    print(f"{'=' * 60}")
    
    for i, (name, context) in enumerate(author_contexts.items(), 1):
        print(f"\n[{i}/{total}] Processing: {name}")
        
        result = disambiguate_author(
            name=name,
            paper_title=context["papers"][0] if context["papers"] else "",
            co_authors=list(context["co_authors"])
        )
        
        result["all_papers"] = context["papers"]
        results.append(result)
    
    return results


if __name__ == "__main__":
    import sys
    
    input_file = sys.argv[1] if len(sys.argv) > 1 else "data/industry_track_papers.json"
    
    print("=" * 60)
    print("Author Disambiguation - Google Scholar & ORCID")
    print("=" * 60)
    
    results = disambiguate_all_authors(input_file)
    
    # Summary
    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print("=" * 60)
    
    stats = {
        "resolved_multiple": 0,
        "google_scholar_only": 0,
        "orcid_only": 0,
        "insufficient_confidence": 0,
        "not_found": 0,
        "pending": 0
    }
    
    for r in results:
        status = r.get("disambiguation_status", "pending")
        stats[status] = stats.get(status, 0) + 1
    
    print(f"Total authors: {len(results)}")
    for status, count in stats.items():
        print(f"  - {status}: {count}")
    
    # Save results
    os.makedirs("data", exist_ok=True)
    output_file = "data/disambiguated_authors.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False, default=list)
    
    print(f"\n✓ Results saved to {output_file}")
