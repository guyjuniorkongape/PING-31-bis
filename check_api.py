"""Run against the isolated local synthetic database only. Persists reports."""
import os
from check05 import create, headers
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from probita_commerce.engine import run_file
from api import app, base

client = TestClient(app, headers=headers, base_url="http://127.0.0.1:8000")
assert os.getenv("POSTGRES_PORT") == "55435"
assert client.post("/auth/login",json=create(1)).is_success
assert client.get("/health").is_success
assert client.get("/health/db").json()=={"ok":True}
with patch.dict(os.environ, POSTGRES_PORT="1"):
    assert client.get("/health/db").status_code == 503
    assert client.get(base).status_code == 503
assert client.get(base, headers={"Origin": "https://example.invalid"}).status_code == 403
files = sorted(Path("jeux_test").glob("*.xlsx"))
assert len(files) == 5
for path in files:
    expected = run_file(str(path))
    upload = {"file": (path.name, path.read_bytes())}
    response = client.post(base, files=upload)
    if response.status_code == 409:
        print("Correction", path.name)
        response = client.post(base, files=upload, data={"approve_changes": "true"})
    assert response.status_code == 200, response.text[:120]
    report = response.json()
    print(path.name, report["dq"], len(report["signaux"]), report["motifs"])
    for key in ("rejet", "motifs", "dq", "lignes", "lignes_valides", "exclusions",
                "confiance_globale", "par_regle", "signaux", "non_analysables"):
        if key not in expected:
            continue
        actual = report[key]
        if key in ("signaux", "non_analysables"):
            actual = [{k: s[k] for k in expected[key][i]} for i, s in enumerate(actual)]
        assert expected[key] == actual, key
    if report["rejet"]:
        continue
    aid = report["analysis_id"]
    url = f"{base}/{aid}"
    report.pop("unchanged",None)
    assert client.get(url).json() == report
    assert any(row["analysis_id"] == aid for row in client.get(base).json())
    signal = report["signaux"][0]
    detail = url + "/opportunites/" + signal["id"]
    assert client.get(detail).json() == signal
    assert client.post(detail, json={"statut": "En cours", "avis": "Pertinent"}).is_success
    saved = client.get(detail).json()
    assert saved["avis"] == "Pertinent" and saved["statut"] == "En cours"
print("API OK")
