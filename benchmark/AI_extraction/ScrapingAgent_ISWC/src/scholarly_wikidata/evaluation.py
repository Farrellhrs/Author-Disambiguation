"""
Evaluation Module for Scholarly Wikidata Extraction
Compares extracted data with ground truth from Wikidata.

Generates evaluation metrics: Precision, Recall, F1
"""

import os
from typing import Dict, List, Tuple

import pandas as pd
from SPARQLWrapper import JSON, SPARQLWrapper


def setup_sparql():
    """Setup SPARQL endpoint for Wikidata queries."""
    sparql = SPARQLWrapper("https://query.wikidata.org/sparql")
    sparql.setReturnFormat(JSON)
    sparql.addCustomHttpHeader(
        "User-Agent",
        "ScholarlyWikidataExtraction/1.0 (Educational Research Project)"
    )
    sparql.setTimeout(30)
    return sparql


def get_wikidata_conference_dates(conference_qid: str) -> List[Dict]:
    """
    Fetch important dates from Wikidata for a conference.
    
    Args:
        conference_qid: Wikidata QID of the conference
    
    Returns:
        List of dicts with event_name and date
    """
    sparql = setup_sparql()
    
    # Query for various date properties
    query = f"""
    SELECT ?dateLabel ?date WHERE {{
      wd:{conference_qid} ?dateProp ?date .
      ?dateProp wikibase:directClaim ?p .
      ?p rdfs:label ?dateLabel .
      FILTER(LANG(?dateLabel) = "en")
      FILTER(DATATYPE(?date) = xsd:dateTime)
    }}
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        dates = []
        for result in results["results"]["bindings"]:
            dates.append({
                "event_name": result["dateLabel"]["value"],
                "date": result["date"]["value"][:10]  # Extract date part
            })
        return dates
    except Exception as e:
        print(f"Error querying Wikidata for {conference_qid}: {e}")
        return []


def get_wikidata_org_committee(conference_qid: str) -> List[Dict]:
    """
    Fetch organizing committee members from Wikidata for a conference.
    
    Args:
        conference_qid: Wikidata QID of the conference
    
    Returns:
        List of dicts with name, role, affiliation
    """
    sparql = setup_sparql()
    
    query = f"""
    SELECT ?person ?personLabel ?roleLabel ?affiliationLabel WHERE {{
      wd:{conference_qid} ?role ?person .
      ?person wdt:P31 wd:Q5 .  # instance of human
      OPTIONAL {{ ?person wdt:P108 ?affiliation }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}
    """
    
    try:
        sparql.setQuery(query)
        results = sparql.query().convert()
        
        committee = []
        for result in results["results"]["bindings"]:
            committee.append({
                "name": result.get("personLabel", {}).get("value", ""),
                "role": result.get("roleLabel", {}).get("value", ""),
                "affiliation": result.get("affiliationLabel", {}).get("value", "")
            })
        return committee
    except Exception as e:
        print(f"Error querying Wikidata for {conference_qid}: {e}")
        return []


def normalize_name(name: str) -> str:
    """Normalize a name for comparison."""
    if not name:
        return ""
    # Lowercase, remove extra spaces, remove titles
    name = name.lower().strip()
    name = " ".join(name.split())
    # Remove common titles
    for title in ["dr.", "prof.", "professor", "dr"]:
        name = name.replace(title, "")
    return name.strip()


def normalize_date(date: str) -> str:
    """Normalize a date string for comparison."""
    if not date:
        return ""
    # Remove time component
    return date[:10] if len(date) >= 10 else date


def calculate_name_match_metrics(
    extracted: List[str],
    ground_truth: List[str]
) -> Dict[str, float]:
    """
    Calculate precision, recall, F1 for name matching.
    
    Args:
        extracted: List of extracted names
        ground_truth: List of ground truth names
    
    Returns:
        Dict with precision, recall, f1
    """
    extracted_normalized = set(normalize_name(n) for n in extracted if n)
    ground_truth_normalized = set(normalize_name(n) for n in ground_truth if n)
    
    if not extracted_normalized and not ground_truth_normalized:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    
    if not extracted_normalized:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    
    if not ground_truth_normalized:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    
    # True positives: extracted names that are in ground truth
    tp = len(extracted_normalized & ground_truth_normalized)
    
    # Precision: TP / (TP + FP)
    precision = tp / len(extracted_normalized) if extracted_normalized else 0
    
    # Recall: TP / (TP + FN)
    recall = tp / len(ground_truth_normalized) if ground_truth_normalized else 0
    
    # F1: 2 * (precision * recall) / (precision + recall)
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
    
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4)
    }


def calculate_stats_accuracy(
    extracted: Dict,
    ground_truth: Dict,
    fields: List[str]
) -> Dict[str, float]:
    """
    Calculate accuracy for statistical fields.
    
    Args:
        extracted: Dict of extracted stats
        ground_truth: Dict of ground truth stats
        fields: List of field names to compare
    
    Returns:
        Dict with accuracy per field and overall
    """
    results = {}
    correct = 0
    total = 0
    
    for field in fields:
        ext_val = extracted.get(field)
        gt_val = ground_truth.get(field)
        
        if gt_val is not None:
            total += 1
            if ext_val == gt_val:
                correct += 1
                results[f"{field}_match"] = True
            else:
                results[f"{field}_match"] = False
            results[f"{field}_extracted"] = ext_val
            results[f"{field}_truth"] = gt_val
    
    results["accuracy"] = round(correct / total, 4) if total > 0 else 0.0
    results["fields_evaluated"] = total
    
    return results


def evaluate_dates_extraction(
    extracted_file: str,
    ground_truth_file: str
) -> pd.DataFrame:
    """
    Evaluate dates extraction against ground truth.
    
    Args:
        extracted_file: Path to extracted dates CSV
        ground_truth_file: Path to ground truth dates CSV
    
    Returns:
        DataFrame with evaluation metrics
    """
    extracted_df = pd.read_csv(extracted_file)
    ground_truth_df = pd.read_csv(ground_truth_file)
    
    results = []
    
    # Group by conference
    for conf in extracted_df['conference_year'].unique():
        ext_dates = extracted_df[extracted_df['conference_year'] == conf]
        gt_dates = ground_truth_df[ground_truth_df['conference_year'] == conf]
        
        ext_events = ext_dates['event_name'].tolist()
        gt_events = gt_dates['event_name'].tolist()
        
        metrics = calculate_name_match_metrics(ext_events, gt_events)
        metrics['conference'] = conf
        metrics['extracted_count'] = len(ext_events)
        metrics['ground_truth_count'] = len(gt_events)
        
        results.append(metrics)
    
    return pd.DataFrame(results)


def evaluate_org_committee_extraction(
    extracted_file: str,
    ground_truth_file: str
) -> pd.DataFrame:
    """
    Evaluate organizing committee extraction against ground truth.
    
    Args:
        extracted_file: Path to extracted org committee CSV
        ground_truth_file: Path to ground truth org committee CSV
    
    Returns:
        DataFrame with evaluation metrics
    """
    extracted_df = pd.read_csv(extracted_file)
    ground_truth_df = pd.read_csv(ground_truth_file)
    
    results = []
    
    # Group by conference
    for conf in extracted_df['conference'].unique():
        ext_members = extracted_df[extracted_df['conference'] == conf]
        gt_members = ground_truth_df[ground_truth_df['conference'] == conf]
        
        ext_names = ext_members['name'].tolist()
        gt_names = gt_members['name'].tolist()
        
        metrics = calculate_name_match_metrics(ext_names, gt_names)
        metrics['conference'] = conf
        metrics['extracted_count'] = len(ext_names)
        metrics['ground_truth_count'] = len(gt_names)
        
        results.append(metrics)
    
    return pd.DataFrame(results)


def evaluate_pc_members_extraction(
    extracted_file: str,
    ground_truth_file: str
) -> pd.DataFrame:
    """
    Evaluate PC members extraction against ground truth.
    
    Args:
        extracted_file: Path to extracted PC members CSV
        ground_truth_file: Path to ground truth PC members CSV
    
    Returns:
        DataFrame with evaluation metrics
    """
    extracted_df = pd.read_csv(extracted_file)
    ground_truth_df = pd.read_csv(ground_truth_file)
    
    results = []
    
    # Group by conference
    for conf in extracted_df['conference'].unique():
        ext_members = extracted_df[extracted_df['conference'] == conf]
        gt_members = ground_truth_df[ground_truth_df['conference'] == conf]
        
        ext_names = ext_members['name'].tolist()
        gt_names = gt_members['name'].tolist()
        
        metrics = calculate_name_match_metrics(ext_names, gt_names)
        metrics['conference'] = conf
        metrics['extracted_count'] = len(ext_names)
        metrics['ground_truth_count'] = len(gt_names)
        
        results.append(metrics)
    
    return pd.DataFrame(results)


def run_full_evaluation(
    extracted_dir: str = "data/eval",
    ground_truth_dir: str = "data/ground_truth",
    output_file: str = "data/eval/evaluation_results.csv"
) -> pd.DataFrame:
    """
    Run full evaluation on all extracted data.
    
    Args:
        extracted_dir: Directory with extracted CSV files
        ground_truth_dir: Directory with ground truth CSV files
        output_file: Path to save evaluation results
    
    Returns:
        DataFrame with all evaluation metrics
    """
    all_results = []
    
    # Evaluate dates
    dates_ext = os.path.join(extracted_dir, "extracted_dates.csv")
    dates_gt = os.path.join(ground_truth_dir, "ground_truth_dates.csv")
    if os.path.exists(dates_ext) and os.path.exists(dates_gt):
        dates_eval = evaluate_dates_extraction(dates_ext, dates_gt)
        dates_eval['category'] = 'important_dates'
        all_results.append(dates_eval)
    
    # Evaluate org committee
    org_ext = os.path.join(extracted_dir, "extracted_org_committee.csv")
    org_gt = os.path.join(ground_truth_dir, "ground_truth_org_committee.csv")
    if os.path.exists(org_ext) and os.path.exists(org_gt):
        org_eval = evaluate_org_committee_extraction(org_ext, org_gt)
        org_eval['category'] = 'org_committee'
        all_results.append(org_eval)
    
    # Evaluate PC members
    pc_ext = os.path.join(extracted_dir, "extracted_pc_members.csv")
    pc_gt = os.path.join(ground_truth_dir, "ground_truth_pc_members.csv")
    if os.path.exists(pc_ext) and os.path.exists(pc_gt):
        pc_eval = evaluate_pc_members_extraction(pc_ext, pc_gt)
        pc_eval['category'] = 'pc_members'
        all_results.append(pc_eval)
    
    # Combine all results
    if all_results:
        combined_df = pd.concat(all_results, ignore_index=True)
        
        # Reorder columns
        cols = ['category', 'conference', 'precision', 'recall', 'f1', 
                'extracted_count', 'ground_truth_count']
        combined_df = combined_df[[c for c in cols if c in combined_df.columns]]
        
        combined_df.to_csv(output_file, index=False)
        print(f"[Evaluation] Saved results to {output_file}")
        
        # Print summary
        print("\n=== Evaluation Summary ===")
        for category in combined_df['category'].unique():
            cat_data = combined_df[combined_df['category'] == category]
            avg_precision = cat_data['precision'].mean()
            avg_recall = cat_data['recall'].mean()
            avg_f1 = cat_data['f1'].mean()
            print(f"\n{category}:")
            print(f"  Avg Precision: {avg_precision:.4f}")
            print(f"  Avg Recall:    {avg_recall:.4f}")
            print(f"  Avg F1:        {avg_f1:.4f}")
        
        return combined_df
    else:
        print("[Evaluation] No data files found for evaluation")
        return pd.DataFrame()


# For standalone testing
if __name__ == "__main__":
    run_full_evaluation()
