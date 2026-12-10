import json
from pathlib import Path

import schemathesis
from fastapi.testclient import TestClient

from app.main import app

SNAPSHOT_PATH = Path(__file__).resolve().parent / "openapi_snapshot.json"


def _extract_contract_summary(schema: dict) -> dict[str, list[str]]:
    return {
        path: sorted(methods.keys()) for path, methods in sorted(schema.get("paths", {}).items())
    }


def test_openapi_schema_matches_snapshot() -> None:
    current = _extract_contract_summary(app.openapi())
    if not SNAPSHOT_PATH.exists():
        SNAPSHOT_PATH.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    expected = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    assert current == expected


def test_schemathesis_safe_public_subset(client: TestClient) -> None:
    schema = schemathesis.openapi.from_dict(app.openapi())
    safe_paths = ["/health", "/ready", "/api/standards", "/api/prs/trends"]
    for path in safe_paths:
        op = schema[path]["GET"]
        case = op.Case()
        res = client.request(case.method, case.formatted_path)
        assert res.status_code < 500
