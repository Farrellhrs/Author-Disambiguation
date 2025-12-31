"""
Scholarly Wikidata Extraction Pipeline
Replicating methodology from "Scholarly Wikidata: Population and Exploration 
of Conference Data in Wikidata Using LLMs" (Mihindukulasooriya et al.)

Two workflows:
- Workflow A: Website Extraction (Important Dates)
- Workflow B: PDF Front Matter Extraction (Stats, Org Committee, PC Members)
"""

from .workflow_a_dates import (
    extract_important_dates_from_website,
    process_multiple_conferences,
    load_conferences_from_excel,
)
from .workflow_b_pdf import (
    extract_from_single_pdf,
    process_all_pdfs,
)
from .evaluation import (
    run_full_evaluation,
    calculate_name_match_metrics,
)
from .main import run_full_pipeline

__all__ = [
    # Workflow A
    "extract_important_dates_from_website",
    "process_multiple_conferences",
    "load_conferences_from_excel",
    # Workflow B
    "extract_from_single_pdf",
    "process_all_pdfs",
    # Evaluation
    "run_full_evaluation",
    "calculate_name_match_metrics",
    # Main
    "run_full_pipeline",
]
