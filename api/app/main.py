"""FastAPI application entrypoint."""

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import (
    get_analyze_rate_limit,
    get_cors_origins,
    get_job_store_backend,
    get_max_active_jobs,
)
from app.jobs import JobStore
from app.pipeline import PipelineSteps, run_job
from app.schemas import AnalyzeRequest, JobResult
from app.security import validate_public_url


def create_app(steps=None, store=None) -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(title="Predict-Label API")

    application.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_methods=["GET", "POST"],
        allow_credentials=False,
    )

    if steps is None:
        steps = PipelineSteps()
    if store is None:
        if get_job_store_backend() == "postgres":
            from app.db.store import PostgresJobStore

            store = PostgresJobStore()
        else:
            store = JobStore()

    application.state.steps = steps
    application.state.store = store

    # Rate limiter — fresh per app so tests don't share counters.
    limiter = Limiter(
        key_func=get_remote_address,
        headers_enabled=False,
    )
    application.state.limiter = limiter

    application.add_exception_handler(
        RateLimitExceeded,
        lambda request, exc: JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Try again later."},
        ),
    )

    @application.get("/health")
    def health():
        return {"status": "ok"}

    @application.post("/analyze", status_code=202)
    @limiter.limit(get_analyze_rate_limit())
    def analyze(
        body: AnalyzeRequest,
        background_tasks: BackgroundTasks,
        request: Request,
    ):
        try:
            validate_public_url(str(body.url))
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"detail": str(exc)})

        job_store: JobStore = request.app.state.store
        pipeline_steps: PipelineSteps = request.app.state.steps

        job_id = job_store.try_create(get_max_active_jobs(), str(body.url))
        if job_id is None:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        "Too many analyses are running. "
                        "Try again in a few minutes."
                    )
                },
            )

        background_tasks.add_task(
            run_job, job_id, str(body.url), body.language, job_store, pipeline_steps,
        )
        return {"job_id": job_id}

    @application.get("/result/{job_id}/report.pdf")
    def get_report_pdf(job_id: str, request: Request):
        job_store: JobStore = request.app.state.store
        result = job_store.get(job_id)
        if result is None:
            return JSONResponse(status_code=404, content={"detail": "Job not found"})
        if result.report is None:
            return JSONResponse(
                status_code=409,
                content={"detail": "Report is not available until the analysis is complete."},
            )

        from app.report.pdf import render_report_pdf

        pdf = render_report_pdf(result.report.report_text, result.report.language)
        return Response(
            content=pdf,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="accessibility-report.pdf"'},
        )

    @application.get("/result/{job_id}", response_model=JobResult)
    def get_result(job_id: str, request: Request):
        job_store: JobStore = request.app.state.store
        result = job_store.get(job_id)
        if result is None:
            return JSONResponse(status_code=404, content={"detail": "Job not found"})
        return result

    return application


app = create_app()
