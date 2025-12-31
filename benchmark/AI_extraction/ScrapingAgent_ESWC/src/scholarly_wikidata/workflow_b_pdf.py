"""
Workflow B: PDF Front Matter Extraction
Extracts Stats, Organizing Committee, and PC Members from PDF front matter.

Outputs:
- extracted_stats.csv: Conference statistics (submissions, acceptances, etc.)
- extracted_org_committee.csv: Organizing committee members
- extracted_pc_members.csv: Program committee members

PDF Location: D:\farrell2\and-kge\ScrapingAgent_ESWC_New\data\Front Matter ESWC
"""

import json
import os
import re
from typing import Dict, List, Tuple

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader

load_dotenv()


def extract_pdf_text(pdf_path: str) -> str:
    """Extract text from a PDF file using pypdf."""
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        print(f"Error reading PDF {pdf_path}: {e}")
        return ""


def extract_stats_with_llm(content: str, conference_name: str = "") -> Dict:
    """
    Use LLM to extract conference statistics from front matter.
    
    Returns dict with: total_submissions, total_accepted
    """
    client = OpenAI()

    prompt = f"""You are an expert at extracting conference statistics from front matter content.

Your task is to extract the submission and acceptance statistics.

Extract ONLY the following:
1. total_submissions: Total number of papers/submissions received
2. total_accepted: Total number of papers accepted

IMPORTANT:
- Extract numbers from natural language like "We received 200 submissions..."
- Look for phrases like "received X submissions", "X papers were submitted", "accepted Y papers", etc.
- If a number is mentioned as approximate (e.g., "about 150"), still extract it
- Convert textual numbers to digits (e.g., "two hundred" -> 200)
- If you find track-specific numbers but no total, sum them up for the total

Return a JSON object with exactly these two fields.
Use null for any field not found in the content.

Example output:
{{"total_submissions": 456, "total_accepted": 80}}

Conference: {conference_name}

Content to analyze:
{content}
"""

    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"}
    )

    result = response.choices[0].message.content
    return json.loads(result)


def extract_org_committee_with_llm(content: str, conference_name: str = "") -> List[Dict]:
    """
    Use LLM to extract organizing committee members from front matter.
    
    Returns list of dicts with: name, role, affiliation
    """
    client = OpenAI()

    prompt = f"""You are an expert at extracting organizing committee information from conference front matter.

Your task is to extract ALL organizing committee members mentioned.

For each person found, extract:
1. name: Full name of the person
2. role: Their role in the organizing committee (e.g., "General Chair", "Program Chair", "Local Chair", "Web Chair", etc.)
3. affiliation: Their institution/organization

IMPORTANT:
- Include all types of chairs: General, Program, Local, Publicity, Sponsorship, Web, Proceedings, etc.
- Do NOT include Program Committee (PC) members here - only organizing committee
- If affiliation includes location, include it
- If a role has multiple people, list each person separately with the same role

Return a JSON object with an "organizing_committee" key containing an array.
Each object must have "name" (string), "role" (string), and "affiliation" (string) fields.

Example output:
{{"organizing_committee": [
    {{"name": "John Smith", "role": "General Chair", "affiliation": "Stanford University, USA"}},
    {{"name": "Jane Doe", "role": "Program Chair", "affiliation": "MIT, USA"}},
    {{"name": "Bob Wilson", "role": "Local Chair", "affiliation": "University of Athens, Greece"}}
]}}

If no organizing committee is found, return: {{"organizing_committee": []}}

Conference: {conference_name}

Content to analyze:
{content}
"""

    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"}
    )

    result = response.choices[0].message.content
    parsed = json.loads(result)
    
    return parsed.get("organizing_committee", [])


def extract_pc_members_with_llm(content: str, conference_name: str = "") -> List[Dict]:
    """
    Use LLM to extract program committee members from front matter.
    
    Returns list of dicts with: name, affiliation, track
    """
    client = OpenAI()

    prompt = f"""You are an expert at extracting Program Committee (PC) member lists from conference front matter.

Your task is to extract ALL Program Committee members mentioned.

For each PC member found, extract:
1. name: Full name of the person
2. affiliation: Their institution/organization (if listed)
3. track: Which track they reviewed for (e.g., "Research Track", "Industry Track", "Resources Track", "In-Use Track", or "General" if not specified)

IMPORTANT:
- This is for PC members ONLY, not organizing committee chairs
- PC members are usually listed in a long list, sometimes just names
- If affiliations are not listed with names, set affiliation to null
- Senior PC members should be included too
- Extract from sections titled "Program Committee", "PC Members", "Reviewers", etc.

Return a JSON object with a "pc_members" key containing an array.
Each object must have "name" (string), "affiliation" (string or null), and "track" (string) fields.

Example output:
{{"pc_members": [
    {{"name": "Alice Johnson", "affiliation": "Google Research", "track": "Research Track"}},
    {{"name": "Bob Brown", "affiliation": "IBM Research", "track": "Industry Track"}},
    {{"name": "Carol White", "affiliation": null, "track": "General"}}
]}}

If no PC members are found, return: {{"pc_members": []}}

Conference: {conference_name}

Content to analyze:
{content}
"""

    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"}
    )

    result = response.choices[0].message.content
    parsed = json.loads(result)
    
    return parsed.get("pc_members", [])


def extract_from_single_pdf(
    pdf_path: str,
    conference_name: str = ""
) -> Tuple[Dict, List[Dict], List[Dict]]:
    """
    Extract all information from a single PDF front matter.
    
    Args:
        pdf_path: Path to the PDF file
        conference_name: Name/year of the conference
    
    Returns:
        Tuple of (stats_dict, org_committee_list, pc_members_list)
    """
    print(f"[Workflow B] Processing: {pdf_path}")
    
    text = extract_pdf_text(pdf_path)
    if not text:
        return {}, [], []
    
    print(f"[Workflow B] Extracted {len(text)} chars of text")
    
    # Truncate if too long (LLM context limit)
    max_content = 30000
    if len(text) > max_content:
        text = text[:max_content]
        print(f"[Workflow B] Truncated to {max_content} chars")
    
    # Extract all three types of information
    stats = extract_stats_with_llm(text, conference_name)
    stats["conference"] = conference_name
    print(f"[Workflow B] Stats extracted")
    
    org_committee = extract_org_committee_with_llm(text, conference_name)
    print(f"[Workflow B] Found {len(org_committee)} organizing committee members")
    
    pc_members = extract_pc_members_with_llm(text, conference_name)
    print(f"[Workflow B] Found {len(pc_members)} PC members")
    
    # Add conference name to each record
    for member in org_committee:
        member["conference"] = conference_name
    for member in pc_members:
        member["conference"] = conference_name
    
    return stats, org_committee, pc_members


def process_all_pdfs(
    pdf_directory: str = r"D:\farrell2\and-kge\ScrapingAgent_ESWC_New\data\Front Matter ESWC",
    output_dir: str = "data/eval"
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Process all PDF front matter files in a directory.
    
    Args:
        pdf_directory: Directory containing PDF files
        output_dir: Directory for output CSV files
    
    Returns:
        Tuple of DataFrames: (stats_df, org_committee_df, pc_members_df)
    """
    all_stats = []
    all_org_committee = []
    all_pc_members = []
    
    # Get all PDF files
    pdf_files = [f for f in os.listdir(pdf_directory) if f.lower().endswith('.pdf')]
    print(f"[Workflow B] Found {len(pdf_files)} PDF files")
    
    for pdf_file in pdf_files:
        pdf_path = os.path.join(pdf_directory, pdf_file)
        
        # Extract conference name from filename
        # Expected format: "ISWC2023_front_matter.pdf" or similar
        conference_name = pdf_file.replace('.pdf', '').replace('_front_matter', '').replace('_', ' ')
        
        stats, org_committee, pc_members = extract_from_single_pdf(pdf_path, conference_name)
        
        if stats:
            all_stats.append(stats)
        all_org_committee.extend(org_committee)
        all_pc_members.extend(pc_members)
    
    # Create DataFrames
    stats_df = pd.DataFrame(all_stats)
    org_committee_df = pd.DataFrame(all_org_committee)
    pc_members_df = pd.DataFrame(all_pc_members)
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Save to CSV
    stats_file = os.path.join(output_dir, "extracted_stats.csv")
    org_file = os.path.join(output_dir, "extracted_org_committee.csv")
    pc_file = os.path.join(output_dir, "extracted_pc_members.csv")
    
    stats_df.to_csv(stats_file, index=False)
    org_committee_df.to_csv(org_file, index=False)
    pc_members_df.to_csv(pc_file, index=False)
    
    print(f"[Workflow B] Saved {len(stats_df)} conference stats to {stats_file}")
    print(f"[Workflow B] Saved {len(org_committee_df)} organizing committee members to {org_file}")
    print(f"[Workflow B] Saved {len(pc_members_df)} PC members to {pc_file}")
    
    return stats_df, org_committee_df, pc_members_df


# For standalone testing
if __name__ == "__main__":
    process_all_pdfs()
