import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from src.api.routes import router
from src.config import DATABASE, MODEL, ROOT
from src.database.repository import Repository
from src.engines.ml_engine import Classifier
from src.engines.rule_engine import Rules
from src.services.audit_service import Auditor
from src.services.batch_processor import BatchProcessor


def create_app(database=DATABASE, model_path=MODEL):
    @asynccontextmanager
    async def lifespan(app):
        rules = Rules()
        try:
            classifier = Classifier(model_path)
        except Exception as error:
            logging.getLogger(__name__).warning("Classifier could not be loaded (%s)", type(error).__name__)
            classifier = None
        app.state.rules = rules
        app.state.model_version = classifier.version if classifier else None
        app.state.repository = Repository(database, rules)
        processor = BatchProcessor(Auditor(rules, classifier), app.state.repository)
        app.state.processor = processor
        try:
            yield
        finally:
            processor.close()

    app = FastAPI(title="VoiceGuard AI", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "Invalid request payload. See /docs for the schema."})

    app.include_router(router)
    dist = ROOT / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
    return app


app = create_app()
