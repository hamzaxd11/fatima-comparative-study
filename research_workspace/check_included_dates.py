import json
from pathlib import Path

items = json.loads(Path("research_workspace/metadata/included_studies.json").read_text(encoding="utf-8"))
for index, item in enumerate(items, 1):
    print(f"{index}. {item.get('publication_date')} | {item.get('title')}")
