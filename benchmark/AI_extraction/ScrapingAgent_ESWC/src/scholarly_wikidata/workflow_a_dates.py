"""
Workflow A: Website Extraction - Important Dates
Extracts event names and dates from conference websites.

Uses the eswc20022025.xlsx file for conference URLs.
Reads from the important_dates_url column.

Output: extracted_dates.csv
Columns: conference_year, event_name, date
"""

import asyncio
import json
import os
from typing import List, Dict

import pandas as pd
from crawl4ai import AsyncWebCrawler
from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Path to the Excel file with conference URLs
EXCEL_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "eswc20022025.xlsx"
)


async def crawl_url(url: str) -> str:
    """Crawl a URL and return markdown content."""
    browser_config = BrowserConfig(headless=True)
    run_config = CrawlerRunConfig()

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url, config=run_config)
        return result.markdown


def extract_dates_with_llm(content: str, conference_name: str = "") -> List[Dict]:
    """
    Use LLM to extract important dates from conference website content.
    
    Returns list of dicts with: event_name, date
    """
    client = OpenAI()

    prompt = f"""You are an expert at extracting conference important dates from website content.

Your task is to extract ALL important dates mentioned in the content below.

For each date found, extract:
1. event_name: The name of the event/deadline (e.g., "Workshop Proposals Due", "Paper Submission Deadline", "Notification of Acceptance", "Camera Ready Due", "Conference Dates")
2. date: The date in ISO format (YYYY-MM-DD). For date ranges, use "YYYY-MM-DD to YYYY-MM-DD".

IMPORTANT:
- Extract ALL dates mentioned, including submission deadlines, notification dates, camera-ready dates, workshop dates, tutorial dates, etc.
- Convert ALL dates to ISO format (YYYY-MM-DD)
- For date ranges (e.g., "6-9 June 2024"), convert to "2024-06-06 to 2024-06-09"
- For single dates (e.g., "May 15, 2024"), convert to "2024-05-15"
- If the year is not explicitly stated, infer it from the conference name (e.g., ISWC2024 means 2024)
- Make sure dates are accurate - double check month/day order

Return a JSON object with a "dates" key containing an array of objects.
Each object must have "event_name" (string) and "date" (string) fields.

Example output:
{{"dates": [
    {{"event_name": "Abstract Submission Deadline", "date": "2024-05-01"}},
    {{"event_name": "Full Paper Submission", "date": "2024-05-15"}},
    {{"event_name": "Notification of Acceptance", "date": "2024-07-01"}},
    {{"event_name": "Conference Dates", "date": "2024-11-11 to 2024-11-15"}}
]}}

If no dates are found, return: {{"dates": []}}

Conference: {conference_name}

Content to analyze:
{content}
"""

    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        response_format={"type": "json_object"}
    )

    result = response.choices[0].message.content
    parsed = json.loads(result)
    
    return parsed.get("dates", [])


async def extract_important_dates_from_website(
    url: str,
    conference_year: str = ""
) -> List[Dict]:
    """
    Extract important dates from a conference website URL.
    
    Args:
        url: Conference website URL
        conference_year: Year of the conference (e.g., "2024")
    
    Returns:
        List of dicts with: conference_year, event_name, date
    """
    print(f"[Workflow A] Crawling: {url}")
    
    try:
        content = await crawl_url(url)
        print(f"[Workflow A] Extracted {len(content)} chars of content")
        
        # Truncate if too long (LLM context limit)
        max_content = 15000
        if len(content) > max_content:
            content = content[:max_content]
            print(f"[Workflow A] Truncated to {max_content} chars")
        
        dates = extract_dates_with_llm(content, conference_year)
        print(f"[Workflow A] Found {len(dates)} dates")
        
        # Add conference_year to each result
        results = []
        for d in dates:
            results.append({
                "conference_year": conference_year,
                "event_name": d.get("event_name", ""),
                "date": d.get("date", "")
            })
        
        return results
        
    except Exception as e:
        print(f"[Workflow A] Error: {e}")
        return []


def load_conferences_from_excel(excel_file: str = None) -> List[Dict]:
    """
    Load conference data from Excel file.
    
    Args:
        excel_file: Path to Excel file (defaults to EXCEL_FILE)
    
    Returns:
        List of dicts with 'name' and 'important_dates_url'
    """
    if excel_file is None:
        excel_file = EXCEL_FILE
    
    print(f"[Workflow A] Loading conferences from: {excel_file}")
    
    df = pd.read_excel(excel_file)
    
    # Normalize column names to lowercase for consistent access
    df.columns = df.columns.str.lower()
    
    conferences = []
    for _, row in df.iterrows():
        name = row.get("name", "")
        url = row.get("important_dates_url", "")
        
        if name and url and pd.notna(url) and url != "-":
            conferences.append({
                "name": name,
                "important_dates_url": url
            })
    
    print(f"[Workflow A] Found {len(conferences)} conferences with important dates URLs")
    return conferences


async def process_multiple_conferences(
    conferences: List[Dict] = None,
    output_file: str = "data/eval/extracted_dates.csv",
    excel_file: str = None
) -> pd.DataFrame:
    """
    Process multiple conferences and save to CSV.
    
    Args:
        conferences: List of dicts with 'name' and 'important_dates_url' keys.
                    If None, loads from Excel file.
        output_file: Path to output CSV file
        excel_file: Path to Excel file (only used if conferences is None)
    
    Returns:
        DataFrame with all extracted dates
    """
    # Load from Excel if no conferences provided
    if conferences is None:
        conferences = load_conferences_from_excel(excel_file)
    
    all_dates = []
    
    for i, conf in enumerate(conferences):
        url = conf.get("important_dates_url") or conf.get("url")
        name = conf.get("name") or conf.get("year", "")
        
        print(f"\n[Workflow A] Processing {i+1}/{len(conferences)}: {name}")
        
        if url and url != "-":
            dates = await extract_important_dates_from_website(url, name)
            all_dates.extend(dates)
            
            # Rate limiting
            await asyncio.sleep(2)
    
    df = pd.DataFrame(all_dates)
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    df.to_csv(output_file, index=False)
    print(f"\n[Workflow A] Saved {len(df)} dates to {output_file}")
    
    return df


# For standalone testing
if __name__ == "__main__":
    # Load conferences from Excel and process
    asyncio.run(process_multiple_conferences())
