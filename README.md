Wikidata Scholarly Enrichment: An Agentic System

This repository contains the implementation of an agentic AI framework designed to expand the coverage of Wikidata's Knowledge Graph with scholarly information. The system automates the lifecycle of academic data—from extraction and disambiguation to validation and Wikidata insertion—addressing the existing knowledge gap between Wikidata and publication-centric databases like Google Scholar or DBLP.

📌 Project Overview

While Wikidata is one of the largest knowledge bases in existence, it often lacks detailed scholarly data. Our approach solves this by leveraging a multi-agent architecture that ensures only reliable, non-ambiguous information is added to the graph.

Core Approach (Based on the Paper)

As described in "Development of an Agentic System to Expand the Coverage of Wikidata's Knowledge Graph", the framework is divided into three primary stages:

Extraction Agent (C): Combines web crawling (using Crawl4AI) and LLM-powered PDF extraction to retrieve metadata from conference websites (e.g., ISWC, ESWC) and workshop proceedings (CEUR-WS).

Disambiguating Agent (D): Resolves author identity conflicts by analyzing multiple signals—name, affiliation, co-author networks, and research field consistency—cross-referencing them against Google Scholar and ORCID profiles.

Enrichment Mechanism: Uses the Wikibase Integrator to link entities and insert novel, verified scholarly triples (authors, proceedings, and articles) directly into Wikidata.

📂 Repository Structure

The project is organized into three main modules: benchmarking, dataset storage, and the end-to-end enrichment pipeline.

github_wikidata_enrich/
├── AMiner-534K/                # Benchmarking dataset for Author Name Disambiguation (AND).
├── benchmark/                  # Evaluation and comparison modules.
│   ├── AI_extraction/          # Scraping agents for ESWC and ISWC conferences.
│   │   ├── ScrapingAgent_ESWC/ # Source code and data for ESWC extraction.
│   │   └── ScrapingAgent_ISWC/ # Source code and data for ISWC extraction.
│   └── author_disambiguation/  # Comparative analysis of disambiguation methods.
│       ├── alexandriak/        # Baseline: Alexandria3k approach.
│       ├── land_kge/           # Baseline: LAND (Knowledge Graph Embedding) approach.
│       └── our_approach/       # Notebooks for our LLM-based disambiguation agent.
├── wikidata_enrichment/        # The end-to-end production pipeline.
│   ├── 01_scrape_ceur_ws.py    # Step 1: Data acquisition from proceedings.
│   ├── 02_disambiguate_...     # Step 2: Author identity resolution.
│   ├── 03_check_wikidata.py    # Step 3: Verifying existing entities (SPARQL).
│   ├── 04_add_to_wikidata.py   # Step 4: Batch creation of items.
│   └── ...                     # Further steps for paper linking and verification.
└── structure.ipynb             # Utility notebook for directory/data management.


## Download Dataset

To download the dataset, visit [Zenodo](https://zenodo.org/records/5675801).

🚀 Key Features

Multi-Agent Architecture: Task-specific agents (Extraction vs. Disambiguation) allow for modular and scalable workflows.

Disambiguation-First Strategy: Prioritizes author identity resolution before any data insertion to prevent graph pollution.

External Signal Integration: Exploits ORCID and Google Scholar APIs to provide high-confidence validation.

Human-in-the-Loop: Designed to facilitate expert validation of extracted triples.

📊 Evaluation

Our system has been evaluated against:

Extraction: High F1-scores on ISWC/ESWC front-matter data.

Disambiguation: Benchmarked against LAND and Alexandria3k using the AMiner-534K dataset, showing superior performance in profile-based matching for small-to-medium clusters.

📖 Citation

If you use this work or code in your research, please cite our paper:

Wiharja, K. R. S., Maalik, A. H., Habibie, F., & Gani, P. H. (2025). Development of an Agentic System to Expand the Coverage of Wikidata's Knowledge Graph. IAES International Journal of Artificial Intelligence (IJ-AI).

Funding Acknowledgement: This work was supported by the internal grant of Telkom University (Grant No: 166/LIT06/PPM-LIT/2025).