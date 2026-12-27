"""Write the training split, and only the training split, to JSONL."""
import json, sys
from jobs import JOBS
from models import messages
from store import Store

def export(store, path):
    n = 0
    with open(path, "w") as f:
        for name, text, truth in store.rows("train"):
            if JOBS[name].pinned:
                continue
            row = messages(JOBS[name], text) + [
                {"role": "assistant",
                 "content": json.dumps(truth, sort_keys=True)}]
            f.write(json.dumps({"messages": row}) + "\n")
            n += 1
    return n

if __name__ == "__main__":
    print(export(Store(), sys.argv[1]), "training rows")
