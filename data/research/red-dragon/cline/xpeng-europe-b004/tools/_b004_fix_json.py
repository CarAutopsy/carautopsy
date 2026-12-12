import json
import re
from pathlib import Path

p = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\red-dragon\cline\xpeng-europe-b004\b004a-x9-chemistry-visual-verification.json")
s = p.read_text(encoding="utf-8")

pattern = re.compile(r': \(\s*((?:"[^"]*"\s*)+)\)', re.S)

def join(m: "re.Match[str]") -> str:
    parts = re.findall(r'"([^"]*)"', m.group(1))
    return ": " + json.dumps(" ".join(p2.strip() for p2 in parts), ensure_ascii=False)

s2 = pattern.sub(join, s)
p.write_text(s2, encoding="utf-8")
doc = json.loads(s2)
print("valid json now;", len(doc["b003_addendum_checks"]), "checks,", len(doc["additional_observations_b004a"]), "observations")
