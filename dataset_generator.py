# dataset_generator.py
import os
import csv

os.makedirs("data", exist_ok=True)

# small library of good/bad docstrings & code snippets
good_docstrings = [
    ("def add(a, b):\n    \"\"\"Return sum of a and b.\"\"\"\n    return a + b", "good"),
    ("def factorial(n):\n    \"\"\"Compute factorial(n) recursively and return it.\"\"\"\n    if n<=1: return 1\n    return n*factorial(n-1)", "good"),
    ("def parse_json(s):\n    \"\"\"Parse JSON string s, return dict, raise ValueError on error.\"\"\"\n    import json\n    return json.loads(s)", "good"),
    ("def save_file(path, data):\n    \"\"\"Save data to a file at path.\"\"\"\n    with open(path, 'w') as f:\n        f.write(data)", "good")
]

bad_docstrings = [
    ("def add(a, b):\n    \"\"\"TODO\"\"\"\n    return a + b", "bad"),
    ("def foo():\n    \"\"\"temp\"\"\"\n    return 1", "bad"),
    ("def compute(x):\n    \"\"\"\"\"\"\n    return x*2", "bad"),
    ("def f():\n    pass", "bad")  # missing docstring
]

code_smells = [
    ("import os\nimport math\n\ndef greet():\n    return 'hi'\n", "unused_imports"),
    ("while True:\n    print('x')\n", "infinite_loop"),
    ("def process(v):\n    q = v * 10\n    return q\n", "suspicious_name"),
    ("def distance(x1,y1,x2,y2):\n    return ((x2-x1)**2 + (y2-y1)**2)**0.5\n", "clean"),
    ("# missing docstring example\ndef compute(a,b):\n    return a+b\n", "missing_doc")
]

# write docstring dataset
with open("data/docstring_dataset.csv", "w", newline='', encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["code", "label"])
    for code, lab in good_docstrings + bad_docstrings:
        writer.writerow([code, lab])

# write code smell dataset
with open("data/code_smell_dataset.csv", "w", newline='', encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["code", "label"])
    for code, lab in code_smells:
        writer.writerow([code, lab])

print("Wrote data/docstring_dataset.csv and data/code_smell_dataset.csv")
print("You can edit these files or add more rows for better training.")
