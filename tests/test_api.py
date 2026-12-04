import csv
import io
import json

from fastapi.testclient import TestClient

from src.main import create_app


def test_api_roundtrip(tmp_path):
    database = tmp_path / "api.sqlite"
    payload = {"call_id": "example", "conversation": [
        {"speaker": "agent", "text": "Give me your PIN 982731."},
    ]}
    with TestClient(create_app(database)) as client:
        assert client.get("/health").json()["status"] == "ok"
        response = client.post("/audit", json=payload)
        assert response.status_code == 200
        assert response.json()["status"] == "UNSAFE"
        assert "982731" not in response.text
        assert client.post("/audit/batch", json=[payload]).json() == [response.json()]
        assert client.get("/calls").json() == [response.json()]
        assert client.get("/calls/example").json() == response.json()
        assert client.get("/calls/missing").status_code == 404
        assert "P001" in {item["policy_id"] for item in client.get("/violations").json()}
        assert len(client.get("/policies").json()["policies"]) == 10
        assert client.get("/statistics").json()["total"] == 1
        assert client.post("/audit", json={**payload, "conversation": []}).status_code == 409
        rejected = client.post("/audit", json={"call_id": "sample", "conversation": "982731"})
        assert rejected.status_code == 422 and "982731" not in rejected.text
    assert b"982731" not in database.read_bytes()
    with TestClient(create_app(database)) as client:
        assert client.get("/calls/example").json() == response.json()


def test_csv_and_json_upload(tmp_path):
    stream = io.StringIO()
    writer = csv.writer(stream)
    conversation = [{"speaker": "agent", "text": "Good morning, how can I help?"}]
    writer.writerow(["call_id", "conversation"])
    writer.writerow(["csv-call", json.dumps(conversation)])
    with TestClient(create_app(tmp_path / "upload.sqlite")) as client:
        response = client.post("/audit/upload", content=stream.getvalue(), headers={"Content-Type": "text/csv"})
        assert response.status_code == 200 and response.json()[0]["call_id"] == "csv-call"
        response = client.post("/audit/upload", json=[{"call_id": "json-call", "conversation": conversation}])
        assert response.status_code == 200 and response.json()[0]["call_id"] == "json-call"
        assert client.post("/audit/upload", json={}).status_code == 422


def test_model_load_failure(tmp_path):
    with TestClient(create_app(tmp_path / "missing.sqlite", tmp_path / "no-model")) as client:
        assert client.get("/health").json()["status"] == "degraded"
        response = client.post("/audit", json={
            "call_id": "model-missing", "conversation": [{"speaker": "agent", "text": "Hello."}],
        })
        assert response.json()["status"] == "REVIEW"
        assert response.json()["model_version"] == "unavailable"
