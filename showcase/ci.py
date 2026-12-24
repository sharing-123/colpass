"""Fetch the latest green CI run. Writes its test counts to docs/ci.json and its docs/evidence.json."""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, encoding="utf8").stdout


run = json.loads(gh("run", "list", "-w", "CI", "-s", "success", "-L", "1", "--json", "databaseId,url,headSha"))[0]
log = gh("run", "view", str(run["databaseId"]), "--log")
passed = {}
for line in log.splitlines():
    job, _, text = line.partition("\t")
    found = re.search(r"\b(\d+) passed\b", text)
    if found:
        passed[job] = int(found[1])
        assert " failed" not in text and " skipped" not in text, line
environments = [{"name": name, "passed": n} for name, n in sorted(passed.items())]
out = {"environments": environments, "total": sum(passed.values()), "commit": run["headSha"][:7], "url": run["url"]}
docs = Path(__file__).parent.parent / "docs"
with tempfile.TemporaryDirectory() as tmp:
    gh("run", "download", str(run["databaseId"]), "-n", "evidence", "-D", tmp)
    shutil.copy(Path(tmp) / "evidence.json", docs / "evidence.json")
(docs / "ci.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
print(out["total"], *passed.items(), sep="\n")
