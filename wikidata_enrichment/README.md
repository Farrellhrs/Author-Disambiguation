# Note 3: CEUR-WS Industry Track Author Disambiguation & Wikidata Integration

## Task Description
1. Scrape authors from CEUR-WS Vol-3828 Industry Track (11 papers)
2. Disambiguate authors (Google Scholar + ORCID)
3. Check if disambiguated authors exist in Wikidata
4. Add missing authors to Wikidata using wikibase-integrator
5. Query Google Scholar for each author's papers
6. Create Wikidata pages for papers
7. Link author pages to their papers

## Scripts

### Step 1: `01_scrape_ceur_ws.py`
Scrapes the 11 Industry track papers from https://ceur-ws.org/Vol-3828/
- Output: `data/industry_track_papers.json`

### Step 2: `02_disambiguate_authors.py`
Disambiguates authors using Google Scholar, ORCID, and LLM verification
- Input: `data/industry_track_papers.json`
- Output: `data/disambiguated_authors.json`

### Step 3: `03_check_wikidata.py`
Checks if authors exist in Wikidata using SPARQL queries
- Input: `data/disambiguated_authors.json`
- Output: `data/wikidata_check_results.json`

### Step 4: `04_add_to_wikidata.py`
Adds missing authors to Wikidata using wikibase-integrator
- Input: `data/wikidata_check_results.json`
- Output: `data/wikidata_created_authors.json`
- **⚠️ Requires Wikidata bot credentials**

### Step 5: `05_fetch_papers_google_scholar.py`
Fetches all papers by each author from Google Scholar
- Input: `disambiguated_authors.json`
- Output: `data/wikidata_created_authors.json`

### Step 5a: `05a_create_iswc_papers.py`
Create wikikdata items for ISWC Industry Track Paper extraacted from https://ceur-ws.org/Vol-3828/
- Input: `data/disambiguated_authors.json`
- Output: `data/author_publications.json`

### Step 6: `06_create_paper_wikidata.py`
Creates Wikidata items for scholarly articles
- Input: `data/author_publications.json`
- Output: `data/paper_creation_results.json`
- **⚠️ Requires Wikidata bot credentials**

### Step 7: `07_link_authors_papers.py`
Creates bidirectional links between authors and papers in Wikidata
- Adds P50 (author) to paper items
- Adds P800 (notable work) to author items
- Input: `data/wikidata_created_authors.json`, `data/paper_creation_results.json`
- Output: `data/linking_results.json`
- **⚠️ Requires Wikidata bot credentials**

### Step 8: `08_verify_notable_works.py`
Double check everything. Optional to run.

## How to Run

```bash
cd ScrapingAgent/note_3

# Step 1: Scrape CEUR-WS
python 01_scrape_ceur_ws.py

# Step 2: Disambiguate authors
python 02_disambiguate_authors.py

# Step 3: Check Wikidata
python 03_check_wikidata.py

# Step 4: Add missing authors (DRY RUN first!)
python 04_add_to_wikidata.py
python 04_add_to_wikidata.py --execute  # When ready

# Step 5: Fetch author publications
python 05_fetch_papers_google_scholar.py

# Step 5a: Create paper pages from extracted ISWC Papers
python 05a_create_iswc_papers.py

# Step 6: Create paper pages (DRY RUN first!)
python 06_create_paper_wikidata.py
python 06_create_paper_wikidata.py data/author_publications.json --execute

# Step 7: Link authors and papers (DRY RUN first!)
python 07_link_authors_papers.py
python 07_link_authors_papers.py data/wikidata_created_authors.json data/paper_creation_results.json --execute
```

## Requirements
```bash
pip install requests beautifulsoup4 google-search-results SPARQLWrapper wikibaseintegrator openai python-dotenv
```

## Environment Variables (.env)
```
OPENAI_API_KEY=sk-...
SERPAPI_API_KEY=...
ORCID_CLIENT_ID=...
ORCID_CLIENT_SECRET=...
WIKIDATA_USERNAME=...
WIKIDATA_PASSWORD=...
```

## Wikidata Properties Used

| Property | Name | Usage |
|----------|------|-------|
| P31 | instance of | Q5 (human), Q13442814 (scholarly article) |
| P50 | author | Link paper to author |
| P106 | occupation | Q1650915 (researcher) |
| P356 | DOI | Paper identifier |
| P407 | language | Q1860 (English) |
| P496 | ORCID | Author identifier |
| P577 | publication date | Paper year |
| P800 | notable work | Link author to paper |
| P1476 | title | Paper title |
| P2093 | author name string | When no Wikidata item |

## Example Wikidata Items
- Author: https://www.wikidata.org/wiki/Q133825327
- Paper: https://www.wikidata.org/wiki/Q133933552
