"""Turn a CI failure into GitHub annotations the API can read (temporary diagnostics only).

Reads the combined step output captured in $RUNNER_TEMP/all.log plus any JUnit XML results, and
prints up to 10 `::error` annotations with the most relevant excerpts.
"""
import glob
import os
import re
import xml.etree.ElementTree as ET

LOG = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "all.log")
MAX = 3500


def emit(title, text):
    text = text[-MAX:]
    text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::error title={title}::{text}")


lines = open(LOG, errors="replace").read().splitlines() if os.path.exists(LOG) else []
lines = [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in lines]
out = []

# 1. Gradle "What went wrong" blocks
for i, l in enumerate(lines):
    if "What went wrong" in l:
        out.append(("gradle", "\n".join(lines[i:i + 25])))
# 2. Compiler / tool errors
errs = [l for l in lines if re.match(r"^(e: |error: |ERROR|E/|.*: error:|.*FAILED$|.*> Task .* FAILED|make: \*\*\*|FAILURE:|Caused by:)", l.strip())]
if errs:
    out.append(("errors", "\n".join(dict.fromkeys(errs))[:MAX]))
# 3. Failed tests from JUnit XML
fails = []
for f in glob.glob("**/build/test-results/**/*.xml", recursive=True) + glob.glob("**/test-results/**/*.xml", recursive=True):
    try:
        for tc in ET.parse(f).getroot().iter("testcase"):
            for k in ("failure", "error"):
                e = tc.find(k)
                if e is not None:
                    fails.append(f"{tc.get('classname')}.{tc.get('name')}: {(e.get('message') or '')[:300]}\n{(e.text or '')[:600]}")
    except Exception:
        pass
for j in range(0, min(len(fails), 30), 6):
    out.append(("tests", "\n---\n".join(fails[j:j + 6])))
# 4. Always: the last lines of output
out.append(("tail", "\n".join(lines[-60:])))

for title, text in out[:10]:
    emit(title, text)
