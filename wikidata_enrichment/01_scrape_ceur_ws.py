"""
Step 1: Scrape CEUR-WS Vol-3828 Industry Track Papers
Extracts paper titles and authors from the Industry track (11 papers: paper41-paper51)
"""

import json
import os
import re
import requests
from bs4 import BeautifulSoup
from typing import List, Dict

# Target URL
CEUR_WS_URL = "https://ceur-ws.org/Vol-3828/"

# Industry track papers are paper41.pdf to paper51.pdf (11 papers)
INDUSTRY_PAPER_START = 41
INDUSTRY_PAPER_END = 51


def scrape_industry_papers_directly(url: str = CEUR_WS_URL) -> List[Dict]:
    """
    Directly extract Industry track papers (paper41-paper51) by finding PDF links.
    """
    print(f"Fetching {url}...")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    
    soup = BeautifulSoup(response.content, 'html.parser')
    
    papers = []
    
    for paper_num in range(INDUSTRY_PAPER_START, INDUSTRY_PAPER_END + 1):
        pdf_filename = f"paper{paper_num}.pdf"
        
        # Find the link element
        link = soup.find("a", href=pdf_filename)
        
        if link:
            pdf_url = f"{url}{pdf_filename}"
            
            # Get the title (link text)
            title = link.get_text(strip=True)
            
            # Get authors - they follow the link in the HTML
            # Look at the parent element and get text after the link
            parent = link.parent
            
            # Get all text in the parent
            if parent:
                full_text = parent.get_text(separator=" ", strip=True)
                # Remove the title part to get authors
                authors_text = full_text.replace(title, "").strip()
                # Clean up
                authors_text = authors_text.strip().strip(",").strip()
            else:
                authors_text = ""
            
            # Also try to get from next sibling
            if not authors_text:
                next_sibling = link.next_sibling
                if next_sibling:
                    if isinstance(next_sibling, str):
                        authors_text = next_sibling.strip()
                    elif hasattr(next_sibling, 'get_text'):
                        authors_text = next_sibling.get_text(strip=True)
            
            # Parse authors (comma-separated)
            authors = []
            if authors_text:
                # Clean up
                authors_text = authors_text.strip().strip(",").strip()
                # Split by comma
                author_parts = [a.strip() for a in authors_text.split(",")]
                authors = [a for a in author_parts if a and len(a) > 2]
            
            paper = {
                "paper_number": paper_num,
                "title": title,
                "authors": authors,
                "authors_string": authors_text,
                "pdf_url": pdf_url
            }
            papers.append(paper)
            print(f"  ✓ Paper {paper_num}: {title[:50]}...")
        else:
            print(f"  ✗ Paper {paper_num}: Not found")
    
    return papers


def extract_unique_authors(papers: List[Dict]) -> List[str]:
    """Extract all unique author names."""
    all_authors = set()
    for paper in papers:
        for author in paper.get("authors", []):
            if author:
                all_authors.add(author)
    return sorted(list(all_authors))


if __name__ == "__main__":
    print("=" * 60)
    print("Scraping CEUR-WS Vol-3828 Industry Track Papers")
    print("=" * 60)
    
    # Create data directory
    os.makedirs("data", exist_ok=True)
    
    # Scrape Industry track papers directly
    print(f"\nExtracting papers {INDUSTRY_PAPER_START}-{INDUSTRY_PAPER_END}...\n")
    industry_papers = scrape_industry_papers_directly()
    
    if industry_papers:
        print(f"\n{'=' * 60}")
        print(f"Found {len(industry_papers)} Industry track papers")
        print("=" * 60)
        
        for paper in industry_papers:
            print(f"\n[Paper {paper['paper_number']}]")
            print(f"  Title: {paper['title']}")
            authors_display = ', '.join(paper['authors']) if paper['authors'] else paper['authors_string']
            print(f"  Authors: {authors_display}")
            print(f"  PDF: {paper['pdf_url']}")
        
        # Extract unique authors
        unique_authors = extract_unique_authors(industry_papers)
        print(f"\n{'=' * 60}")
        print(f"Unique Authors ({len(unique_authors)})")
        print("=" * 60)
        for i, author in enumerate(unique_authors, 1):
            print(f"  {i}. {author}")
        
        # Save to JSON
        output = {
            "source": CEUR_WS_URL,
            "track": "Industry",
            "paper_count": len(industry_papers),
            "papers": industry_papers,
            "unique_authors": unique_authors
        }
        
        output_file = "data/industry_track_papers.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Results saved to {output_file}")
    else:
        print("\nNo Industry track papers found. Check the page structure.")

