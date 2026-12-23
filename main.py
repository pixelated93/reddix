
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pathlib import Path

from reddit import RedditError, subreddit_posts, search_posts, post_comments

ROOT = Path(__file__).resolve().parent

app = FastAPI(
    title="Reddix",
    version="1.0.0",
    docs_url=None,
    redoc_url=None
)


@app.get("/health")
async def health():
    return {"status": "ok", "app": "Reddix"}


@app.get("/api/subreddit/{name}")
async def get_subreddit(
    name: str,
    sort: str = "hot",
    limit: int = Query(25, ge=1, le=50)
):
    try:
        return await subreddit_posts(name, sort, limit)
    except RedditError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/search")
async def search(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(25, ge=1, le=50)
):
    try:
        return await search_posts(q, limit)
    except RedditError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/post/{post_id}")
async def get_post(post_id: str):
    try:
        return await post_comments(post_id)
    except RedditError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/")
async def index():
    return FileResponse(ROOT / "index.html")


@app.get("/styles.css")
async def styles():
    return FileResponse(ROOT / "styles.css", media_type="text/css")


@app.get("/app.js")
async def javascript():
    return FileResponse(ROOT / "app.js", media_type="application/javascript")
