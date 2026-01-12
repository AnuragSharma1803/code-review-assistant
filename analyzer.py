# analyzer.py
import ast
from typing import List, Tuple, Dict, Any
import tempfile
import subprocess
import os
import sys
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer

from sklearn.pipeline import Pipeline  # harmless if not used directly

DOC_MODEL_PATH = os.path.join("models", "doc_tfidf_clf.joblib")

def get_ast_tree(code: str):
    try:
        tree = ast.parse(code, filename="input_code")
        return tree, None
    except SyntaxError as e:
        # Get offending line safely
        lines = code.splitlines()
        line_text = lines[e.lineno - 1] if e.lineno and e.lineno <= len(lines) else ""

        # Expand tabs for accurate caret position
        expanded_line = line_text.expandtabs(4)

        # Pointer
        caret = " " * (e.offset - 1) + "^" if e.offset else ""

        # Build final error block
        err_msg = (
            f"{e.__class__.__name__}: {e.msg} (line {e.lineno})\n"
            f"{expanded_line}\n"
            f"{caret}"
        )

        return None, err_msg



def find_while_true_without_break(tree: ast.AST) -> List[Tuple[int, str]]:
    findings = []
    class WhileVisitor(ast.NodeVisitor):
        def visit_While(self, node):
            is_true = isinstance(node.test, ast.Constant) and node.test.value is True
            if not is_true and hasattr(ast, "NameConstant"):
                is_true = isinstance(node.test, ast.NameConstant) and node.test.value is True
            if is_true:
                has_exit = any(isinstance(n, (ast.Break, ast.Return)) for n in ast.walk(node))
                if not has_exit:
                    findings.append((node.lineno, "Possible infinite loop: 'while True' without break/return"))
            self.generic_visit(node)
    WhileVisitor().visit(tree)
    return findings

def check_function_docstrings(tree: ast.AST) -> List[Tuple[int, str]]:
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False)
            if not doc or len(doc.strip()) < 10:
                findings.append((node.lineno, f"Function '{node.name}' has missing/insufficient docstring"))
    return findings

def variable_naming_heuristics(tree: ast.AST) -> List[Tuple[int, str]]:
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    name = target.id
                    if len(name) == 1 and name not in ('i','j','k','x','y','z'):
                        findings.append((target.lineno, f"Suspicious short variable name: '{name}'"))
    return findings

# ---------- pylint wrapper ----------
def find_unused_with_pylint(code: str, timeout: int = 8) -> List[Tuple[int, str]]:
    """
    Run pylint on a temp file and return list of (lineno, message) for
    unused-import and unused-variable messages (and related).
    This version normalizes line endings to LF before writing the file
    to avoid pylint syntax errors on CR characters.
    """
    findings: List[Tuple[int, str]] = []
    fd, tmp_path = tempfile.mkstemp(suffix='.py', text=True)
    try:
        # normalize line endings to LF to avoid pylint syntax errors on uploaded CR characters
        code_to_write = code.replace('\r\n', '\n').replace('\r', '\n')
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write(code_to_write)

        cmd = [sys.executable, "-m", "pylint", tmp_path, "--disable=all", "--enable=unused-import,unused-variable", "--score=no"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
        out = proc.stdout + proc.stderr
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(":", 4)
            if len(parts) >= 4:
                try:
                    lineno = int(parts[1])
                except:
                    lineno = None
                msg = parts[-1].strip()
                if "unused-import" in line or "unused-variable" in line or "W0611" in line or "W0612" in line:
                    findings.append((lineno, f"Pylint: {msg}"))
        return findings
    except subprocess.TimeoutExpired:
        return [(None, "Pylint timed out")]
    except Exception as e:
        return [(None, f"Pylint error: {e}")]
    finally:
        try:
            os.remove(tmp_path)
        except:
            pass


# ---------- TF-IDF docstring quality detector ----------

def docstring_quality_check(tree: ast.AST, vect: TfidfVectorizer) -> List[Tuple[int, str]]:
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False) or ""
            if not doc.strip():
                findings.append((node.lineno, f"Missing docstring for '{node.name}'"))
            else:
                vec = vect.transform([doc])
                score = float(vec.sum())  # coarse proxy
                # threshold chosen for demo; tune later
                if score < 0.2:
                    findings.append((node.lineno, f"Docstring for '{node.name}' looks low-quality/too short (score={score:.3f})"))
    return findings

def analyze_code(code: str) -> Dict[str, Any]:
    results = {"errors": [], "issues": [], "suggestions": []}
    tree, syntax_error = get_ast_tree(code)
    if syntax_error:
        results["errors"].append(str(syntax_error))
        return results

    # Existing rule-based checks
    results["issues"].extend(find_while_true_without_break(tree))
    results["issues"].extend(check_function_docstrings(tree))
    results["issues"].extend(variable_naming_heuristics(tree))
    results["issues"].extend(find_unused_with_pylint(code))


    # ⭐ NEW ML MODEL CHECK (add this block)
    try:
        ml_issues, ml_suggestions = ml_docstring_check(code, tree)
        results["issues"].extend(ml_issues)
        results["suggestions"].extend(ml_suggestions)
    except Exception as e:
        results["issues"].append((None, f"ML-check error: {e}"))

    return results


def load_doc_model():
    try:
        if os.path.exists(DOC_MODEL_PATH):
            return joblib.load(DOC_MODEL_PATH)
    except Exception as e:
        print("ML model load error:", e)
    return None

_doc_model = load_doc_model()

def extract_functions_with_docstrings(tree):
    funcs = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False) or ""
            funcs.append((node.name, node.lineno, doc))
    return funcs


def ml_docstring_check(code: str, tree):
    """
    ML docstring classifier integration.

    Model labels (int):
        0 - very weak / trivial docstring
        1 - short / basic docstring
        2 - good docstring
        3 - high-quality docstring

    We flag levels 0 and 1 as "needs improvement" and attach suggestions.
    """
    issues = []
    suggestions = []
    if _doc_model is None:
        return issues, suggestions

    MIN_DOC_LEN = 10        # relaxed so more docs are analyzed
    SHORT_WORDS = 3
    VERB_WHITELIST = {
        "return", "returns", "add", "adds", "compute", "computes", "get", "sets",
        "set", "create", "build", "process", "calculate", "calculates", "parse",
        "check", "checks", "validate", "validates", "convert", "converts"
    }

    # Build a lookup of function nodes by (name, lineno) so we can inspect parameters
    func_nodes = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_nodes[(node.name, node.lineno)] = node

    funcs = extract_functions_with_docstrings(tree)
    candidates = []

    # Filter out empty/tiny docstrings, keep “substantial” ones for ML
    for name, lineno, doc in funcs:
        if not doc:
            continue

        clean = doc.strip()
        if not clean:
            continue

        # Basic filtering: skip extremely tiny docstrings
        if len(clean) < MIN_DOC_LEN:
            words = clean.replace("\n", " ").split()
            if len(words) <= SHORT_WORDS:
                first = words[0].lower() if words else ""
                if first in VERB_WHITELIST:
                    # Simple verb phrase like "Return value" / "Add two numbers"
                    # -> treat as harmless and skip ML
                    continue
            # Too short / noisy for reliable classification -> skip ML
            continue

        candidates.append((name, lineno, clean))

    if not candidates:
        return issues, suggestions

    texts = [doc for (_, _, doc) in candidates]

    try:
        preds = _doc_model.predict(texts)

        # Try to get confidence scores, if supported
        try:
            proba = _doc_model.predict_proba(texts)
        except Exception:
            proba = None

        for idx, ((name, lineno, doc), pred) in enumerate(zip(candidates, preds)):
            label = int(pred)

            # Human-readable level
            if label == 0:
                level_text = "very weak docstring"
            elif label == 1:
                level_text = "short / basic docstring"
            elif label == 2:
                level_text = "good docstring"
            else:  # 3
                level_text = "high-quality docstring"

            # Only flag weaker classes as issues
            if label in (0, 1):
                # Build a smarter suggestion based on function signature and doc content
                func_node = func_nodes.get((name, lineno))
                param_count = 0
                if func_node is not None:
                    # Count positional args (ignore *args/**kwargs for simplicity)
                    param_count = len(getattr(func_node.args, "args", []))

                doc_lower = doc.lower()
                has_return_info = "return" in doc_lower or "returns" in doc_lower

                suggest_parts = []

                if param_count > 0:
                    suggest_parts.append("add parameter descriptions")
                else:
                    suggest_parts.append("add a clear summary of what the function does")

                if not has_return_info:
                    suggest_parts.append("describe the return value")

                # Fallback generic suggestion if nothing specific
                if not suggest_parts:
                    suggest_text = "Improve the docstring with more detail."
                else:
                    suggest_text = "Improve docstring: " + " and ".join(suggest_parts) + "."

                # Issue message
                msg = (
                    f"ML: docstring for '{name}' seems low quality "
                    f"({level_text}, class={label})"
                )
                if proba is not None:
                    max_conf = float(max(proba[idx]))
                    msg += f" [confidence={max_conf:.2f}]"

                issues.append((lineno, msg))
                suggestions.append((lineno, suggest_text))

            # For classes 2 and 3, we currently don't add issues or suggestions.
            # (You could later add positive feedback if you want.)

    except Exception as e:
        issues.append((None, f"ML model error: {e}"))

    return issues, suggestions








# --- quick self-tests when run directly ---
if __name__ == "__main__":
    tests = {
        "good": "def add(a, b):\n    '''Return sum of a and b.'''\n    return a + b\n",
        "no_doc": "def foo(x):\n    return x * 2\n",
        "short_doc": "def bar(x):\n    '''temp'''\n    return x\n",
        "complex": "import os\n\ndef foo():\n    '''TODO'''\n    while True:\n        print('x')\n"
    }
    for name, src in tests.items():
        print("=== TEST:", name, "===")
        out = analyze_code(src)
        print(out)
        print()
