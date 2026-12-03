import re, pathlib, sys
p = pathlib.Path(sys.argv[1]) / "packages/engine/src/kimcad/templates.py"
s = p.read_text(encoding="utf-8")
start = s.index("def _build_default_families")
body = s[start:]
names = re.findall(r'TemplateFamily\(\s*\n\s*name="([a-z0-9_]+)"', body)
print("count:", len(names))
for n in names:
    print(n)
