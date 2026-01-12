# app.py (deep debug for sample1 issue)
from flask import Flask, request, render_template
import os, subprocess, sys, tempfile, traceback
from analyzer import analyze_code

app = Flask(__name__, template_folder="templates", static_folder="static")

def run_raw_pylint_on_code(code: str, timeout: int = 8):
    fd, tmp_path = tempfile.mkstemp(suffix='.py', text=True)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(code)
        cmd = [sys.executable, "-m", "pylint", tmp_path, "--disable=all", "--enable=unused-import,unused-variable", "--score=no"]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as e:
        return -1, "", f"pylint-run-error: {e}"
    finally:
        try:
            os.remove(tmp_path)
        except:
            pass

@app.route("/", methods=["GET", "POST"])
def index():
    code = ""
    errors = []
    issues = []
    suggestions = []
    analyzed = False   # NEW

    try:
        print("=== NEW REQUEST ===")
        print("Method:", request.method)
        print("Form keys:", list(request.form.keys()))
        print("Files keys:", list(request.files.keys()))

        if request.method == "POST":
            analyzed = True  # NEW – we actually ran analysis

            uploaded = request.files.get("file")
            # Prefer uploaded file if provided
            if uploaded and getattr(uploaded, "filename", "") and uploaded.filename.endswith(".py"):
                raw = uploaded.read()
                try:
                    code = raw.decode("utf-8", errors="ignore")
                except Exception:
                    code = raw.decode("latin-1", errors="ignore")
                print("Uploaded file:", repr(uploaded.filename), "bytes_read=", len(raw))
            else:
                code = request.form.get("code", "")
                print("Using textarea; len=", len(code))

            preview = (repr(code[:400]) + '...') if len(code) > 400 else repr(code)
            print("Code preview (repr):", preview)

            print("Calling analyze_code() ...")
            res = analyze_code(code)
            print("analyze_code returned:", res)

            # pylint debug stuff...
            rc, pout, perr = run_raw_pylint_on_code(code)
            print("pylint rc:", rc)
            print("pylint stdout (first 800 chars):", (pout[:800] + '...') if len(pout) > 800 else pout)
            print("pylint stderr:", perr)

            errors = res.get("errors", [])
            issues = res.get("issues", [])
            suggestions = res.get("suggestions", [])

    except Exception as e:
        print("Exception in route:", traceback.format_exc())
        errors.append(str(e))

    return render_template(
        "index.html",
        code=code,
        errors=errors,
        issues=issues,
        suggestions=suggestions,
        analyzed=analyzed   # NEW
    )


if __name__ == "__main__":
    os.makedirs("models", exist_ok=True)
    app.run(debug=True, port=5000)
