"""
Main Pipeline for Scholarly Wikidata Extraction
Replicating methodology from Mihindukulasooriya et al.

This script orchestrates both workflows:
- Workflow A: Website extraction (Important Dates)
- Workflow B: PDF Front Matter extraction (Stats, Org Committee, PC Members)

And runs evaluation against Wikidata ground truth.
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime

import pandas as pd

# Add src to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scholarly_wikidata.workflow_a_dates import (
    extract_important_dates_from_website,
    process_multiple_conferences,
    load_conferences_from_excel,
)
from scholarly_wikidata.workflow_b_pdf import (
    extract_from_single_pdf,
    process_all_pdfs,
)
from scholarly_wikidata.evaluation import run_full_evaluation


def get_project_root() -> str:
    """Get the ScrapingAgent project root directory."""
    # This file is in src/scholarly_wikidata/
    current = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(os.path.dirname(current))


async def run_workflow_a(
    output_dir: str = None,
    excel_file: str = None
) -> pd.DataFrame:
    """
    Run Workflow A: Extract important dates from conference websites.
    
    Uses the iswc20022025.xlsx file for conference URLs.
    Reads from the important_dates_url column.
    
    Args:
        output_dir: Output directory for CSV files
        excel_file: Path to Excel file with conference data
    
    Returns:
        DataFrame with extracted dates
    """
    if output_dir is None:
        output_dir = os.path.join(get_project_root(), "data", "eval")
    
    if excel_file is None:
        excel_file = os.path.join(get_project_root(), "data", "iswc20022025.xlsx")
    
    output_file = os.path.join(output_dir, "extracted_dates.csv")
    
    print("\n" + "="*60)
    print("WORKFLOW A: Website Important Dates Extraction")
    print("="*60)
    print(f"Using Excel file: {excel_file}")
    
    # Load conferences from Excel and process
    df = await process_multiple_conferences(
        conferences=None,  # Will load from Excel
        output_file=output_file,
        excel_file=excel_file
    )
    
    print(f"\nWorkflow A completed. Extracted {len(df)} dates.")
    return df
    return df


def run_workflow_b(
    pdf_directory: str = None,
    output_dir: str = None
) -> tuple:
    """
    Run Workflow B: Extract data from PDF front matter.
    
    Args:
        pdf_directory: Directory containing PDF files
        output_dir: Output directory for CSV files
    
    Returns:
        Tuple of (stats_df, org_committee_df, pc_members_df)
    """
    if pdf_directory is None:
        pdf_directory = os.path.join(
            get_project_root(), "data", "Front Matter ISWC"
        )
    
    if output_dir is None:
        output_dir = os.path.join(get_project_root(), "data", "eval")
    
    print("\n" + "="*60)
    print("WORKFLOW B: PDF Front Matter Extraction")
    print("="*60)
    print(f"Processing PDFs from: {pdf_directory}")
    
    if not os.path.exists(pdf_directory):
        print(f"ERROR: PDF directory not found: {pdf_directory}")
        print("Please ensure the 'Front Matter ISWC' folder exists with PDF files.")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    
    stats_df, org_df, pc_df = process_all_pdfs(pdf_directory, output_dir)
    
    print(f"\nWorkflow B completed.")
    print(f"  - Stats: {len(stats_df)} conferences")
    print(f"  - Organizing Committee: {len(org_df)} members")
    print(f"  - PC Members: {len(pc_df)} members")
    
    return stats_df, org_df, pc_df


def run_evaluation(
    extracted_dir: str = None,
    ground_truth_dir: str = None
) -> pd.DataFrame:
    """
    Run evaluation against ground truth.
    
    Args:
        extracted_dir: Directory with extracted CSV files
        ground_truth_dir: Directory with ground truth CSV files
    
    Returns:
        DataFrame with evaluation metrics
    """
    if extracted_dir is None:
        extracted_dir = os.path.join(get_project_root(), "data", "eval")
    
    if ground_truth_dir is None:
        ground_truth_dir = os.path.join(get_project_root(), "data", "ground_truth")
    
    print("\n" + "="*60)
    print("EVALUATION: Comparing with Ground Truth")
    print("="*60)
    
    if not os.path.exists(ground_truth_dir):
        print(f"WARNING: Ground truth directory not found: {ground_truth_dir}")
        print("Creating placeholder ground truth files...")
        create_placeholder_ground_truth(ground_truth_dir)
    
    output_file = os.path.join(extracted_dir, "evaluation_results.csv")
    results_df = run_full_evaluation(extracted_dir, ground_truth_dir, output_file)
    
    return results_df


def create_placeholder_ground_truth(ground_truth_dir: str):
    """Create placeholder ground truth files for testing."""
    os.makedirs(ground_truth_dir, exist_ok=True)
    
    # Placeholder dates
    dates_data = {
        "conference_year": ["ISWC2024", "ISWC2024"],
        "event_name": ["Paper Submission Deadline", "Conference Dates"],
        "date": ["2024-05-15", "2024-11-11 to 2024-11-15"]
    }
    pd.DataFrame(dates_data).to_csv(
        os.path.join(ground_truth_dir, "ground_truth_dates.csv"),
        index=False
    )
    
    # Placeholder org committee
    org_data = {
        "conference": ["ISWC2024", "ISWC2024"],
        "name": ["Example Chair", "Example Co-Chair"],
        "role": ["General Chair", "Program Chair"],
        "affiliation": ["University A", "University B"]
    }
    pd.DataFrame(org_data).to_csv(
        os.path.join(ground_truth_dir, "ground_truth_org_committee.csv"),
        index=False
    )
    
    # Placeholder PC members
    pc_data = {
        "conference": ["ISWC2024", "ISWC2024"],
        "name": ["PC Member 1", "PC Member 2"],
        "affiliation": ["Institution A", "Institution B"],
        "track": ["Research Track", "Industry Track"]
    }
    pd.DataFrame(pc_data).to_csv(
        os.path.join(ground_truth_dir, "ground_truth_pc_members.csv"),
        index=False
    )
    
    print(f"Created placeholder ground truth files in {ground_truth_dir}")
    print("Please replace with actual ground truth data for accurate evaluation.")


async def run_full_pipeline(
    run_a: bool = True,
    run_b: bool = True,
    run_eval: bool = True,
    pdf_directory: str = None,
    output_dir: str = None,
    excel_file: str = None
):
    """
    Run the complete extraction and evaluation pipeline.
    
    Args:
        run_a: Whether to run Workflow A (website dates)
        run_b: Whether to run Workflow B (PDF front matter)
        run_eval: Whether to run evaluation
        pdf_directory: Custom PDF directory for Workflow B
        output_dir: Custom output directory
        excel_file: Path to Excel file with conference data
    """
    start_time = datetime.now()
    print("\n" + "="*60)
    print("SCHOLARLY WIKIDATA EXTRACTION PIPELINE")
    print(f"Started at: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    if run_a:
        await run_workflow_a(output_dir, excel_file)
    
    if run_b:
        run_workflow_b(pdf_directory, output_dir)
    
    if run_eval:
        run_evaluation(output_dir)
    
    end_time = datetime.now()
    duration = end_time - start_time
    
    print("\n" + "="*60)
    print("PIPELINE COMPLETED")
    print(f"Duration: {duration}")
    print("="*60)


def main():
    """Main entry point with argument parsing."""
    parser = argparse.ArgumentParser(
        description="Scholarly Wikidata Extraction Pipeline"
    )
    
    parser.add_argument(
        "--workflow-a", "-a",
        action="store_true",
        help="Run only Workflow A (website dates extraction)"
    )
    
    parser.add_argument(
        "--workflow-b", "-b",
        action="store_true",
        help="Run only Workflow B (PDF front matter extraction)"
    )
    
    parser.add_argument(
        "--evaluate", "-e",
        action="store_true",
        help="Run only evaluation"
    )
    
    parser.add_argument(
        "--pdf-dir",
        type=str,
        default=None,
        help="Custom PDF directory for Workflow B"
    )
    
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Custom output directory for CSV files"
    )
    
    args = parser.parse_args()
    
    # If no specific workflow is selected, run all
    run_all = not (args.workflow_a or args.workflow_b or args.evaluate)
    
    asyncio.run(run_full_pipeline(
        run_a=args.workflow_a or run_all,
        run_b=args.workflow_b or run_all,
        run_eval=args.evaluate or run_all,
        pdf_directory=args.pdf_dir,
        output_dir=args.output_dir
    ))


if __name__ == "__main__":
    main()
