# dataset_generator_expanded.py
import os, csv, random, itertools
from datetime import datetime

random.seed(42)

OUT_DIR = "data"
os.makedirs(OUT_DIR, exist_ok=True)

OUT_FILE = os.path.join(OUT_DIR, "docstring_dataset_expanded.csv")
MERGE_OLD = True  # if you want to append old small dataset into the new file

# templates for good docstrings (verbs, longer, descriptive)
good_starts = [
    "Return", "Compute", "Calculate", "Get", "Retrieve", "Convert",
    "Parse", "Validate", "Serialize", "Deserialize", "Open", "Close",
    "Save", "Load", "Create", "Build", "Normalize", "Filter", "Aggregate"
]
good_bodies = [
    "the {thing} and return the result.",
    "a {thing} from the provided input and raise ValueError on invalid input.",
    "the {thing} using {method} and return a {type}.",
    "the {thing} and ensure resources are released afterwards.",
    "the sum of two values and return a numeric result.",
    "a canonical representation of the input and return a dict.",
    "the Euclidean distance between two points.",
    "a validated object conforming to the schema.",
    "the file contents as a string.",
    "the parsed configuration and default missing fields where appropriate.",
    "the list filtered by predicate and return new list."
]
things = ["value", "string", "JSON payload", "configuration", "file", "list", "matrix", "dictionary", "user input", "HTTP response"]
methods = ["the default algorithm", "an iterative method", "recursion", "vectorized numpy ops", "a regex", "the built-in parser"]
types = ["string", "int", "float", "dict", "list", "tuple", "boolean"]

# templates for bad docstrings (placeholders, TODO, meaningless, very short)
bad_examples = [
    "TODO",
    "fixme",
    "temporary",
    "placeholder",
    "no doc",
    "",
    "TBD",
    "to be implemented",
    "needs work",
    "do later",
    "do something",
    "check this",
    "bad",
    "not sure",
    "debugging helper",
    "remove me"
]

# generate synthethic good docstrings
def gen_good(n):
    out = []
    for i in range(n):
        start = random.choice(good_starts)
        body = random.choice(good_bodies)
        thing = random.choice(things)
        method = random.choice(methods)
        typ = random.choice(types)
        doc = f"{start} {body.format(thing=thing, method=method, type=typ)}"
        # sometimes multi-sentence docstrings
        if random.random() < 0.3:
            extra = random.choice([
                "This function is robust to invalid input and raises a ValueError.",
                "Use keyword arguments for optional parameters.",
                "This is thread-safe and idempotent.",
                "It caches results to improve performance on repeated calls."
            ])
            doc = doc + " " + extra
        # ensure length > 40 for majority
        if len(doc) < 40:
            doc = doc + " " + random.choice(["Returns result.", "Performs operation."])
        out.append(doc)
    return out

# generate synthetic bad docstrings
def gen_bad(n):
    out = []
    for i in range(n):
        if random.random() < 0.5:
            # pick a short placeholder or add noise
            doc = random.choice(bad_examples)
            # add occasional short verbs that resemble good but too short
            if random.random() < 0.2:
                doc = random.choice(["Return value", "Add two values", "Compute sum"])
        else:
            # weird garbage docstrings (short or noisy sentences)
            choices = [
                " ".join(random.choices(["tmp","todo","fix","hack","remove","temp","quick"], k=random.randint(1,4))),
                "This is a temporary helper. FIXME: improve.",
                "Not documented. See related function.",
                "Dont know what this does",
                ""
            ]
            doc = random.choice(choices)
        out.append(doc)
    return out

# produce code snippets that wrap the docstrings into a function for context
def wrap_doc_into_func(doc, fn_index):
    # make function name unique
    name = f"gen_fn_{fn_index}"
    if doc is None:
        doc = ""
    # use triple quotes and preserve line breaks if any
    snippet = f"def {name}(x):\n    \"\"\"{doc}\"\"\"\n    return x\n"
    return snippet

def main():
    N_GOOD = 200
    N_BAD = 200

    goods = gen_good(N_GOOD)
    bads = gen_bad(N_BAD)

    rows = []
    idx = 0
    for doc in goods:
        rows.append((wrap_doc_into_func(doc, idx), "good"))
        idx += 1
    for doc in bads:
        rows.append((wrap_doc_into_func(doc, idx), "bad"))
        idx += 1

    # shuffle
    random.shuffle(rows)

    # optional: append old small dataset if available
    if MERGE_OLD and os.path.exists(os.path.join(OUT_DIR, "docstring_dataset.csv")):
        with open(os.path.join(OUT_DIR, "docstring_dataset.csv"), "r", encoding="utf-8") as oldf:
            reader = csv.reader(oldf)
            next(reader, None)
            for r in reader:
                # r expected as [code,label]
                if len(r) >= 2:
                    rows.append((r[0], r[1]))

    # write out
    with open(OUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["code", "label"])
        for code, label in rows:
            writer.writerow([code, label])

    print(f"Wrote {len(rows)} rows to {OUT_FILE}")
    print("Sample rows:")
    for i in range(6):
        print(rows[i])

if __name__ == "__main__":
    main()
