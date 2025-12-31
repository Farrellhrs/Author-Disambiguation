"""
Simple Runner for Scholarly Wikidata Extraction
Run this script from ScrapingAgent directory with yolo-env1 conda environment.

Usage:
    # Run both workflows + evaluation
    python run_scholarly_wikidata.py
    
    # Run only Workflow A (website dates)
    python run_scholarly_wikidata.py -a
    
    # Run only Workflow B (PDF extraction)
    python run_scholarly_wikidata.py -b
    
    # Run only evaluation
    python run_scholarly_wikidata.py -e
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from scholarly_wikidata.main import main

if __name__ == "__main__":
    main()
