"""
src/api/main.py
FastAPI REST API -- 16 endpoints for Nifty 100 Financial Intelligence Platform.
Usage: uvicorn src.api.main:app --port 8000 --reload   OR:  make api
"""
import logging, os, sys, time
sys.path.insert(0, ".")

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from src.api.routers import health, companies, screener, sectors, peers, valuation, portfolio, documents

logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.start_time = time.time()
    logger.info("Nifty 100 API v1.0 ready")
    yield

app = FastAPI(
    title="Nifty 100 Financial Intelligence Platform",
    description="Production-grade REST API . 92 companies . 50+ KPIs . [!] Market cap data SIMULATED",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

@app.middleware("http")
async def log_req(request: Request, call_next):
    t0 = time.time()
    resp = await call_next(request)
    logger.info("%s %s -> %d (%.0fms)", request.method, request.url.path,
                resp.status_code, (time.time()-t0)*1000)
    return resp

PREFIX = "/api/v1"
app.include_router(health.router,     prefix=PREFIX, tags=["Health"])
app.include_router(companies.router,  prefix=PREFIX, tags=["Companies"])
app.include_router(screener.router,   prefix=PREFIX, tags=["Screener"])
app.include_router(sectors.router,    prefix=PREFIX, tags=["Sectors"])
app.include_router(peers.router,      prefix=PREFIX, tags=["Peers"])
app.include_router(valuation.router,  prefix=PREFIX, tags=["Valuation"])
app.include_router(portfolio.router,  prefix=PREFIX, tags=["Portfolio"])
app.include_router(documents.router,  prefix=PREFIX, tags=["Documents"])

@app.get("/", include_in_schema=False)
def root(): return {"message": "Nifty 100 API v1.0 -- see /docs"}
