import csv
import io
import json
from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Query, Request
from pydantic import TypeAdapter, ValidationError
from starlette.concurrency import run_in_threadpool

from src.config import MAX_BATCH, ROOT
from src.database.models import Call
from src.database.repository import DuplicateConflict

router = APIRouter()
Batch = Annotated[list[Call], Body(min_length=1, max_length=MAX_BATCH)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]
MAX_UPLOAD = 4 * 1024 * 1024


def process(request, calls):
    try:
        return request.app.state.processor.process(calls)
    except DuplicateConflict as error:
        raise HTTPException(409, "Call ID already exists with different content") from error


@router.post("/audit")
def audit(request: Request, call: Call):
    return process(request, [call])[0]


@router.post("/audit/batch")
def audit_batch(request: Request, calls: Batch):
    return process(request, calls)


@router.post("/audit/upload")
async def audit_upload(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_UPLOAD:
            raise HTTPException(413, "Upload exceeds 4 MiB")
    try:
        content = body.decode("utf-8-sig")
        content_type = request.headers.get("content-type", "").split(";")[0]
        if content_type == "text/csv":
            reader = csv.DictReader(io.StringIO(content), strict=True)
            if not {"call_id", "conversation"} <= set(reader.fieldnames or []):
                raise ValueError("Missing columns")
            data = []
            for row in reader:
                data.append({"call_id": row["call_id"], "conversation": json.loads(row["conversation"])})
                if len(data) > MAX_BATCH:
                    raise ValueError("Batch limit exceeded")
        elif content_type == "application/json":
            data = json.loads(content)
        else:
            raise HTTPException(415, "Expected text/csv or application/json")
        if not isinstance(data, list) or not 1 <= len(data) <= MAX_BATCH:
            raise ValueError("Invalid batch length")
        calls = TypeAdapter(list[Call]).validate_python(data)
    except (csv.Error, ValueError, TypeError, ValidationError) as error:
        raise HTTPException(422, "Invalid upload. Check the file format, required columns and batch limits.") from error
    return await run_in_threadpool(process, request, calls)


@router.get("/calls")
def calls(request: Request, limit: Limit = 25, offset: Offset = 0):
    return request.app.state.repository.list_calls(limit, offset)


@router.get("/calls/{call_id}")
def call_details(request: Request, call_id: str):
    result = request.app.state.repository.get(call_id)
    if result is None:
        raise HTTPException(404, "Audit not found")
    return result


@router.get("/violations")
def violations(request: Request, limit: Limit = 25, offset: Offset = 0):
    return request.app.state.repository.list_violations(limit, offset)


@router.get("/statistics")
def statistics(request: Request):
    return request.app.state.repository.statistics()


@router.get("/policies")
def policies(request: Request):
    rules = request.app.state.rules
    return {"version": rules.version, "digest": rules.digest, "policies": list(rules.catalog.values())}


@router.get("/performance")
def performance():
    path = ROOT / "reports/benchmark_results.json"
    if not path.exists():
        raise HTTPException(404, "Benchmark results are unavailable")
    return json.loads(path.read_text())


@router.get("/health")
def health(request: Request):
    from contextlib import closing

    with closing(request.app.state.repository.connect()) as db:
        db.execute("SELECT 1")
    version = request.app.state.model_version
    return {"status": "ok" if version else "degraded", "model_version": version}
