import pandas as pd


def main():
    iswc_conferences = pd.read_excel("data/iswc20022025.xlsx")

    to_eval_papers = pd.DataFrame()
    to_eval_dates = pd.DataFrame()

    for index, row in iswc_conferences.iterrows():
        print(f"Processing for conference {row['name']}")

        accepted_papers = pd.read_json(
            f"data/processed/{row['name']}_accepted_papers.json"
        )
        accepted_papers["conference"] = row["name"]
        accepted_papers["evaluate_to"] = row["accepted_papers_url"]
        to_eval_papers = pd.concat(
            [to_eval_papers, accepted_papers], ignore_index=True
        )

        important_dates = pd.read_json(
            f"data/processed/{row['name']}_important_dates.json"
        )
        important_dates["conference"] = row["name"]
        important_dates["evaluate_to"] = row["important_dates_url"]
        to_eval_dates = pd.concat(
            [to_eval_dates, important_dates], ignore_index=True
        )

    to_eval_papers.to_excel(
        "data/eval/accepted_papers_to_evaluate.xlsx", index=False
    )
    to_eval_dates.to_excel(
        "data/eval/important_dates_to_evaluate.xlsx", index=False
    )


if __name__ == "__main__":
    main()
