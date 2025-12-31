import spacy
from spacy import displacy
from pydantic import BaseModel


class Entity(BaseModel):
    text: str
    label: str


nlp = spacy.load("en_core_web_sm")


def extract_entities(text: str) -> list[Entity]:
    """Extract named entities from text and return a mapping of entity text to entity label."""

    doc = nlp(text)

    entities = [Entity(text=ent.text, label=ent.label_) for ent in doc.ents]

    return entities


if __name__ == "__main__":
    # Process whole documents
    # text = (
    #     "When Sebastian Thrun started working on self-driving cars at "
    #     "Google in 2007, few people outside of the company took him "
    #     "seriously. “I can tell you very senior CEOs of major American "
    #     "car companies would shake my hand and turn away because I wasn’t "
    #     "worth talking to,” said Thrun, in an interview with Recode earlier "
    #     "this week."
    # )
    # text = "Ariq Heritsa Maalik is a software engineer at OpenAI working on AI research and development."
    # doc = nlp(text)

    # # Analyze syntax
    # print("Noun phrases:", [chunk.text for chunk in doc.noun_chunks])
    # print("Verbs:", [token.lemma_ for token in doc if token.pos_ == "VERB"])

    # # Find named entities, phrases and concepts
    # for entity in doc.ents:
    #     print(entity.text, entity.label_)
    #
    sample_text = (
        "Dr. John Smith, a renowned physicist from MIT, collaborated with "
        "Prof. Jane Doe of Stanford University on a groundbreaking research "
        "paper published in Nature on March 15, 2021."
    )

    print(extract_entities(sample_text))
