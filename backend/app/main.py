from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, ai, audit, auth, backlinks, competitors, crawls, gsc, keywords, projects, reports
from app.core.config import get_settings
from app.core.database import Base, engine

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Splora360 API",
    description="Splora360 — Search Beyond Limits. Open-source SEO Intelligence Platform.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "Splora360"}


prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(projects.router, prefix=prefix)
app.include_router(crawls.router, prefix=prefix)
app.include_router(audit.router, prefix=prefix)
app.include_router(keywords.router, prefix=prefix)
app.include_router(competitors.router, prefix=prefix)
app.include_router(backlinks.router, prefix=prefix)
app.include_router(gsc.router, prefix=prefix)
app.include_router(ai.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)
app.include_router(admin.router, prefix=prefix)
