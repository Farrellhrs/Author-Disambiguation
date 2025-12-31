import json
from typing import List

import pymupdf
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Author(BaseModel):
    name: str
    affiliations: List[str]
    email: str


class PaperMetadata(BaseModel):
    title: str
    authors: List[Author]
    abstract: str


def download_paper(url: str):
    import urllib.error
    import urllib.request
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter

    # URL of the PDF file
    # url = "https://ceur-ws.org/Vol-4041/paper12.pdf"

    # Initialize the PDF writer
    writer = PdfWriter()

    # 1. Fetch the remote PDF file
    # urllib.request.urlopen replaces urllib2.urlopen
    try:
        with urllib.request.urlopen(url) as response:
            remoteFile = response.read()
    except urllib.error.URLError as e:
        print(f"Error fetching URL: {e}")
        # Handle the error appropriately (e.g., exit or raise)
        # For demonstration, we'll exit if the download fails
        exit(1)

    # 2. Load the file content into an in-memory file-like object
    # io.BytesIO replaces StringIO (for binary data like PDFs)
    memoryFile = BytesIO(remoteFile)

    # 3. Read the PDF content
    # Note: pyPdf has been succeeded by PyPDF2
    pdfFile = PdfReader(memoryFile)

    # 4. Iterate through pages and add them to the writer
    # range() replaces xrange() in Python 3
    for pageNum in range(pdfFile.get_num_pages()):
        currentPage = pdfFile.get_page(pageNum)
        # The original script had a commented-out watermark line
        # currentPage.mergePage(watermark.getPage(0))
        writer.add_page(currentPage)

    # 5. Write the output PDF file
    output_filename = "output.pdf"
    try:
        with open("data/temp/" + output_filename, "wb") as output_stream:
            writer.write(output_stream)
        print(f"Successfully created '{output_filename}'.")
    except IOError as e:
        print(f"Error writing file: {e}")


def extract_paper_content(filename: str) -> str:
    # doc = pymupdf.open(f"data/raw/{filename}")
    doc = pymupdf.open("data/temp/output.pdf")

    content = ""

    for i, page in enumerate(doc):
        text = page.get_text()
        content += text + "\n"

        if "abstract" in text.lower():
            break

    return content


def process_paper_metadata(content: str) -> PaperMetadata:
    from openai import OpenAI

    client = OpenAI()

    prompt = f"""
    You are an information extraction system.
    Your task is to read the following research paper metadata text and extract structured metadata in strict JSON format.

    Text:
    <<<
    {content}
    >>>

    - If an author has multiple affiliations, return them as a list under "affiliations".
    - Always return valid JSON only.
    """

    response = client.responses.parse(
        model="gpt-5-mini",
        input=prompt,
        text_format=PaperMetadata,
    )

    return response.output_parsed


def main():
    # filename = "2411.08696v1.pdf"
    # filename = "karma2502.06472v1.pdf"
    with open("data/processed/conferences_20251031_124424.json", "r") as f:
        filename = f.read().strip()
        conference_data = json.loads(filename)

    processed_papers = []

    for paper in conference_data["accepted_papers"]:
        url = paper["url"]
        download_paper(url)
        content = extract_paper_content(filename)
        metadata = process_paper_metadata(content)

        processed_papers.append(metadata.model_dump())

    with open("data/processed/article_ceur_ws.json", "w") as f:
        json.dump(processed_papers, f, indent=2)


if __name__ == "__main__":
    main()
