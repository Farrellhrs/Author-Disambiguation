import json
import os

DATA_DIR = "data"


def read_json_file(directory: str, filename: str) -> list[dict]:
    # load from data/[directory]/filename
    return json.load(open(os.path.join(DATA_DIR + "/" + directory, filename)))


def dump_json_file(directory: str, filename: str, data: list[dict]) -> None:
    if not os.path.exists(os.path.join(DATA_DIR + "/" + directory, filename)):
        os.makedirs(os.path.join(DATA_DIR + "/" + directory, filename))

    with open(os.path.join(DATA_DIR + "/" + directory, filename), "w") as f:
        json.dump(data, f)
