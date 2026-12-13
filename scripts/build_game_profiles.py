"""Extract publisher-described mechanics and minimum PC specs from the frozen archive."""
import csv
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "data/processed/game_profiles.csv"
UNKNOWN = -1
MECHANICS = {
    "story_focus": r"story[- ]driven|story[- ]rich|storytelling|storyline|narrative|visual novel|unfolding story|follow the story",
    "branching_story": r"branching (?:narratives?|paths?|storylines?|stories|dialogue)|multiple endings|alternate endings|different endings|choices (?:matter|shape|influence|affect|determine)|decisions (?:matter|shape|influence|affect|determine)",
    "exploration": r"explor(?:e|es|ing|ation)|free[- ]roam(?:ing)?",
    "open_world": r"open[- ]world",
    "lore": r"lore|world[- ]?building|environmental storytelling|history of (?:the|this|a) (?:world|kingdom|realm|land|civilization)",
    "side_quests": r"side[- ]?quests?|optional (?:quests?|missions?)|side missions?",
}
DESIGN = list(MECHANICS) + ["single_player", "coop", "multiplayer", "controller"]
SPECS = ["ram_gb", "storage_gb", "vram_gb", "cpu_cores", "dedicated_gpu"]
CAPACITY = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*([mgt]b)\b", re.I)
UNITS = {"mb": 1 / 1024, "gb": 1, "tb": 1024}


def plain(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split()).lower()


def minimum_fields(markup):
    fields = {}
    for block in re.split(r"<(?:br\s*/?|/?li(?:\s[^>]*)?)>", markup, flags=re.I):
        name, sep, value = plain(block).partition(":")
        if sep:
            fields[name.strip(" *")] = value.strip()
    return fields


def capacity(text, limit):
    # Some graphics fields list alternative cards. Only an explicit numeric capacity counts.
    quantities = []
    for number, unit in CAPACITY.findall(text):
        if "," in number and len(number.split(",")[1]) == 3:
            number = number.replace(",", "")
        amount = float(number.replace(",", ".")) * UNITS[unit.lower()]
        if 0 < amount <= limit:
            quantities.append(amount)
    return min(quantities, default=UNKNOWN)


def core_count(processor):
    words = {"dual": 2, "quad": 4, "hexa": 6, "octa": 8}
    counts = []
    for token in re.findall(r"\b(\d{1,2}|dual|quad|hexa|octa)[ -]*cores?\b", processor):
        value = int(token) if token.isdigit() else words[token]
        if value > 0:
            counts.append(value)
    return min(counts, default=UNKNOWN)


def gpu_type(graphics):
    integrated = re.search(r"\b(?:integrated|onboard|intel.{0,18}(?:hd|uhd|iris)|radeon vega\s*\d+)\b", graphics)
    discrete = re.search(r"\b(?:dedicated|discrete|gt[xs]\s*\d|rtx\s*\d|geforce\s+(?:gt\s*)?\d|radeon\s+(?:rx|r[579]|hd)\s*[- ]?\d)", graphics)
    if integrated and discrete:
        return 0 if re.search(r"\bor\b|/", graphics) else UNKNOWN
    if integrated:
        return 0
    return 1 if discrete else UNKNOWN


def profile(data):
    description = plain(" ".join(data.get(k) or "" for k in ("short_description", "about_the_game")))
    features = {key: int(bool(re.search(r"\b(?:" + pattern + r")\b", description)))
                for key, pattern in MECHANICS.items()}
    categories = {item["id"] for item in data.get("categories") or []}
    features.update(single_player=int(2 in categories), coop=int(bool(categories & {9, 38, 39})),
                    multiplayer=int(bool(categories & {1, 9, 36, 37, 38, 39, 49})),
                    controller=int(bool(data.get("controller_support") or categories & {18, 28})))
    requirements = data.get("pc_requirements")
    fields = minimum_fields(requirements.get("minimum", "") if isinstance(requirements, dict) else "")
    graphics = fields.get("graphics", "")
    features.update(ram_gb=capacity(fields.get("memory", ""), 256),
                    storage_gb=capacity(fields.get("storage", ""), 2048),
                    vram_gb=capacity(graphics, 64), cpu_cores=core_count(fields.get("processor", "")),
                    dedicated_gpu=gpu_type(graphics))
    return features


def main():
    with (TARGET.parent / "steam_indie_dataset.csv").open(encoding="utf-8", newline="") as f:
        included = {int(row["appid"]) for row in csv.DictReader(f)}
    rows = {}
    with (ROOT / "data/raw/appdetails.jsonl").open(encoding="utf-8") as f:
        for line in f:
            record = json.loads(line)
            appid = record["appid"]
            if appid in included and record.get("success") and record.get("data"):
                rows[appid] = profile(record["data"])
    if set(rows) != included:
        raise ValueError("The archive is missing game profiles from the frozen dataset.")
    with TARGET.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, ["appid", *DESIGN, *SPECS])
        writer.writeheader()
        for appid in sorted(rows):
            writer.writerow({"appid": appid, **rows[appid]})
    print(f"{len(rows)} profiles -> {TARGET}")


if __name__ == "__main__":
    main()
