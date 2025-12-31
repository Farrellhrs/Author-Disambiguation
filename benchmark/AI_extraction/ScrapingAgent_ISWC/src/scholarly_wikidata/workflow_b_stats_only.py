"""
Workflow B (Stats Only): PDF Front Matter Extraction - Stats Only
Extracts ONLY total_submissions and total_accepted from PDF front matter.

This is a lighter version that doesn't extract PC or OC members.
Use this when you only need stats and want to save API calls.

Output:
- extracted_stats.csv: Conference statistics (total_submissions, total_accepted)

PDF Location: D:\farrell2\and-kge\ScrapingAgent\data\Front Matter ISWC
"""

import json
import os
from typing import Dict, Tuple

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

Your task is to extract the submission and acceptance statistics for the RESEARCH TRACK ONLY.

Extract ONLY the following:
1. total_submissions: Number of papers/submissions received for the RESEARCH TRACK
2. total_accepted: Number of papers accepted for the RESEARCH TRACK

CRITICAL INSTRUCTIONS:
- ONLY extract numbers for the RESEARCH TRACK (also called "Main Track" or "Full Papers" track)
- IGNORE numbers from: Industry Track, In-Use Track, Resources Track, Posters, Demos, Workshops, Doctoral Consortium
- If the conference has only ONE track (common for older conferences 2002-2006), use those numbers
- Look for phrases like "research track received X submissions", "X full papers were submitted", "accepted Y research papers"
- If multiple tracks are mentioned, ONLY report the Research Track numbers
- If you cannot clearly identify Research Track numbers separately, use null

Return a JSON object with exactly these two fields.
Use null for any field not found or if you cannot determine Research Track numbers specifically.

Example output:
{{"total_submissions": 200, "total_accepted": 40}}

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


def extract_stats_from_single_pdf(
    pdf_path: str,
    conference_name: str = ""
) -> Dict:
    """
    Extract stats from a single PDF front matter.
    
    Args:
        pdf_path: Path to the PDF file
        conference_name: Name/year of the conference
    
    Returns:
        Dict with total_submissions, total_accepted, conference
    """
    print(f"[Stats Only] Processing: {pdf_path}")
    
    text = extract_pdf_text(pdf_path)
    if not text:
        return {"conference": conference_name, "total_submissions": None, "total_accepted": None}
    
    print(f"[Stats Only] Extracted {len(text)} chars of text")
    
    # Truncate if too long (LLM context limit)
    max_content = 30000
    if len(text) > max_content:
        text = text[:max_content]
        print(f"[Stats Only] Truncated to {max_content} chars")
    
    # Extract stats only
    stats = extract_stats_with_llm(text, conference_name)
    stats["conference"] = conference_name
    print(f"[Stats Only] Extracted: submissions={stats.get('total_submissions')}, accepted={stats.get('total_accepted')}")
    
    return stats


def process_all_pdfs_stats_only(
    pdf_directory: str = r"D:\farrell2\and-kge\ScrapingAgent\data\Front Matter ISWC",
    output_dir: str = "data/eval"
) -> pd.DataFrame:
    """
    Process all PDF front matter files - extract ONLY stats.
    
    Args:
        pdf_directory: Directory containing PDF files
        output_dir: Directory for output CSV files
    
    Returns:
        DataFrame with stats
    """
    all_stats = []
    
    # Get all PDF files
    pdf_files = [f for f in os.listdir(pdf_directory) if f.lower().endswith('.pdf')]
    print(f"[Stats Only] Found {len(pdf_files)} PDF files")
    
    for i, pdf_file in enumerate(pdf_files):
        pdf_path = os.path.join(pdf_directory, pdf_file)
        
        # Extract conference name from filename
        conference_name = pdf_file.replace('.pdf', '').replace('_front_matter', '').replace('_', ' ')
        
        print(f"\n[Stats Only] Processing {i+1}/{len(pdf_files)}: {conference_name}")
        
        stats = extract_stats_from_single_pdf(pdf_path, conference_name)
        all_stats.append(stats)
    
    # Create DataFrame
    stats_df = pd.DataFrame(all_stats)
    
    # Reorder columns
    cols = ["conference", "total_submissions", "total_accepted"]
    stats_df = stats_df[[c for c in cols if c in stats_df.columns]]
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Save to CSV
    stats_file = os.path.join(output_dir, "extracted_stats.csv")
    stats_df.to_csv(stats_file, index=False)
    
    print(f"\n[Stats Only] Saved {len(stats_df)} conference stats to {stats_file}")
    
    return stats_df


# For standalone testing
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Extract stats only from PDF front matter")
    parser.add_argument("--pdf-dir", type=str, default=None, help="PDF directory")
    parser.add_argument("--output-dir", type=str, default="data/eval", help="Output directory")
    
    args = parser.parse_args()
    
    if args.pdf_dir:
        process_all_pdfs_stats_only(args.pdf_dir, args.output_dir)
    else:
        process_all_pdfs_stats_only(output_dir=args.output_dir)
