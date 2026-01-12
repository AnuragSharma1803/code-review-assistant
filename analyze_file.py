# analyze_file.py
import sys
import json
from analyzer import analyze_code

def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_file.py <path-to-python-file>")
        sys.exit(1)

    filename = sys.argv[1]

    try:
        with open(filename, "r", encoding="utf-8") as f:
            code = f.read()
    except Exception as e:
        print("Error reading file:", e)
        sys.exit(2)

    result = analyze_code(code)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
