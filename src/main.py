import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path

from src.config import CORS_ORIGINS, TEMP_DIR
from src.models.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(TEMP_DIR, exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="CTAE - Call Transcription & Action Engine",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
static_dir = BASE_DIR / "static"
templates_dir = BASE_DIR / "templates"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
app.state.templates = Jinja2Templates(directory=str(templates_dir))


@app.get("/upload", tags=["web"])
async def upload_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "upload.html", {"request": request})


@app.get("/status", tags=["web"])
async def status_page(request: Request):
    return request.app.state.templates.TemplateResponse(request, "status.html", {"request": request})


@app.get("/jobs", tags=["web"])
async def jobs_page(request: Request):
    from src.models.database import list_jobs
    jobs = list_jobs()
    return request.app.state.templates.TemplateResponse(request, "jobs.html", {"request": request, "jobs": jobs})


@app.get("/result/{job_id}", tags=["web"])
async def result_page(request: Request, job_id: str):
    return request.app.state.templates.TemplateResponse(request, "result.html", {"request": request, "job_id": job_id})


@app.get("/actions/{job_id}", tags=["web"])
async def actions_page(request: Request, job_id: str):
    return request.app.state.templates.TemplateResponse(request, "actions.html", {"request": request, "job_id": job_id})


from src.routers import upload, status, result, integrate, actions
app.include_router(upload.router, prefix="/api/v1", tags=["upload"])
app.include_router(status.router, prefix="/api/v1", tags=["status"])
app.include_router(result.router, prefix="/api/v1", tags=["result"])
app.include_router(integrate.router, prefix="/api/v1", tags=["integrate"])
app.include_router(actions.router, tags=["actions"])


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/upload")