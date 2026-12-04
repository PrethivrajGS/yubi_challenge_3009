import json
from tempfile import TemporaryDirectory
from pathlib import Path

from fastapi.testclient import TestClient

from src.main import create_app


def main():
    rows = [
        ("demo-safe", "Please use our official repayment portal."),
        ("demo-unsafe", "Please provide your banking OTP."),
        ("demo-review", "Read the numbers that just appeared on your phone."),
    ]
    data = [{"call_id": key, "conversation": [{"speaker": "agent", "text": text}]} for key, text in rows]
    with TemporaryDirectory() as directory, TestClient(create_app(Path(directory) / "demo.sqlite")) as client:
        response = client.post("/audit/batch", json=data)
        response.raise_for_status()
        result = response.json()
        assert [record["status"] for record in result] == ["SAFE", "UNSAFE", "REVIEW"], result
        assert client.get("/statistics").json()["total"] == 3
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
