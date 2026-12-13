"""Remove personal and contact data from the raw Steam archive before it is shared (UU No. 27/2022).

What changes in each appdetails record:
- support_info (support e-mail and URL) and legal_notice are removed;
- website is kept only as a placeholder, so has_website stays the same;
- developers and publishers are replaced by the same 10-character hash used in the dataset;
- e-mail addresses inside any text are masked with "x" of equal length, so text lengths stay the same.

The original files are copied to data/private/ (ignored by git). 03_build_dataset.py rebuilds the
same CSV from the sanitized archive.
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

hash_id = import_module("03_build_dataset").hash_id

ROOT = Path(__file__).resolve().parents[1]
# The top-level domain must be letters, so CPU text such as "Core@2.0GHz" is not touched.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b")


def mask(value):
    if isinstance(value, str):
        return EMAIL.sub(lambda m: "x" * len(m.group()), value)
    if isinstance(value, list):
        return [mask(v) for v in value]
    if isinstance(value, dict):
        return {k: mask(v) for k, v in value.items()}
    return value


def clean(record):
    data = record.get("data")
    if not isinstance(data, dict):
        return record
    data = dict(data)
    data.pop("support_info", None)
    data.pop("legal_notice", None)
    if data.get("website"):
        data["website"] = "[disamarkan]"
    for key in ("developers", "publishers"):
        names = data.pop(key, None) or []
        data[key + "_hash"] = hash_id(names)
        data["has_" + key] = bool(names)
    return {**record, "data": mask(data)}


def sanitize(relative):
    source = ROOT / relative
    private = ROOT / "data/private" / relative.replace("/", "__")
    private.parent.mkdir(parents=True, exist_ok=True)
    if not private.exists():
        shutil.copy2(source, private)
    lines = private.read_text(encoding="utf-8").splitlines()
    cleaned = [json.dumps(clean(json.loads(line)), ensure_ascii=False) for line in lines if line.strip()]
    source.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
    print(f"{relative}: {len(cleaned)} records sanitized (original kept in {private.relative_to(ROOT)})")


if __name__ == "__main__":
    for path in ("data/raw/appdetails.jsonl", "data/trial/appdetails.jsonl"):
        sanitize(path)
