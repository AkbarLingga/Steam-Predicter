"""Smoke test a running local studio, including parity with scikit-learn."""
import argparse
import json
import re
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    url = parser.parse_args().url.rstrip("/")
    report = json.loads((ROOT / "artifacts/results.json").read_text(encoding="utf-8"))
    with requests.Session() as client:
        page = client.get(url, timeout=10)
        page.raise_for_status()
        assert "Studio prediksi" in page.text
        # CSRF token is optional (only needed if the form provides one).
        token = re.search(r'name="_token" value="([^"]+)"', page.text)
        headers = {"Accept": "application/json", **({"X-CSRF-TOKEN": token[1]} if token else {})}
        def submit(payload):
            return client.post(url + "/prediksi", data=payload, timeout=10, headers=headers)
        for example in report["parity_examples"]:
            payload = {"genres[]": []}
            for feature, value in zip(report["features"], example["inputs"], strict=True):
                if feature in report["genres"]:
                    if value:
                        payload["genres[]"].append(feature)
                else:
                    payload[feature] = int(value) if float(value).is_integer() else value
            response = submit(payload)
            response.raise_for_status()
            assert abs(response.json()["score"] - example["score"]) < 1e-12
        payload["price_initial_usd"] = -1
        assert submit(payload).status_code == 422
        for asset in ("studio.css", "studio.js", "signal.svg", "bg-west.jpg", "fonts/Rye-Regular.ttf"):
            client.get(url + "/" + asset, timeout=10).raise_for_status()
    print(f"OK: {len(report['parity_examples'])} predictions, validation, page and assets.")


if __name__ == "__main__":
    main()

