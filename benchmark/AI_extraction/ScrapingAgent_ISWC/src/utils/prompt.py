EXTRACTION_PROMPT_INITIAL = """
From the crawled content, extract all mentioned conference names along with their URL.
Do not miss any conferences in the entire content.
"""

EXTRACTION_PROMPT = """
From the crawled content, extract the conference name along with its location, start date, end date, topics, official URL, year, publisher, submission deadline, acceptance rate, and contact email.
Do not miss any metadata in the entire content. Return only one object.
"""