"""Reddit public JSON adapter.

This uses Reddit's publicly reachable .json endpoints without user login.
Availability, rate limits and permitted use are controlled by Reddit and can
change. Keep this adapter isolated so an approved API integration can replace it.
"""
from __future__ import annotations

import os
import time
from typing import Any
from urllib.parse import quote

import httpx

BASE = "https://www.reddit.com"
USER_AGENT = os.getenv(
    "REDDIT_USER_AGENT",
    "web:reddix:v1.0 (contact: replace-with-your-contact)",
)
TIMEOUT = httpx.Timeout(15.0, connect=8.0)
_CACHE: dict[str, tuple[float, Any]] = {}
CACHE_SECONDS = 45


class RedditError(Exception):
    pass


def _cached(key: str):
    item = _CACHE.get(key)
    if item and item[0] > time.time():
        return item[1]
    if item:
        _CACHE.pop(key, None)
    return None


def _store(key: str, value: Any):
    _CACHE[key] = (time.time() + CACHE_SECONDS, value)
    # Keep this tiny in-memory cache bounded.
    if len(_CACHE) > 300:
        oldest = sorted(_CACHE, key=lambda k: _CACHE[k][0])[:100]
        for old in oldest:
            _CACHE.pop(old, None)


async def _get_json(path: str, params: dict[str, Any] | None = None):
    url = f"{BASE}{path}"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
            response = await client.get(url, params=params, headers=headers)
        if response.status_code == 429:
            raise RedditError("Reddit is rate-limiting requests. Please wait and try again.")
        if response.status_code in (401, 403):
            raise RedditError("Reddit declined this request. Its access rules or restrictions may have changed.")
        if response.status_code == 404:
            raise RedditError("That Reddit page could not be found.")
        response.raise_for_status()
        return response.json()
    except RedditError:
        raise
    except httpx.TimeoutException as exc:
        raise RedditError("Reddit took too long to respond. Please try again.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise RedditError("Couldn't retrieve data from Reddit right now.") from exc


def _post(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "title": data.get("title") or "(untitled)",
        "subreddit": data.get("subreddit"),
        "author": data.get("author") or "[deleted]",
        "score": data.get("score", 0),
        "num_comments": data.get("num_comments", 0),
        "created_utc": data.get("created_utc"),
        "permalink": data.get("permalink"),
        "url": data.get("url"),
        "selftext": data.get("selftext") or "",
        "is_self": data.get("is_self", False),
        "thumbnail": data.get("thumbnail") if str(data.get("thumbnail", "")).startswith("http") else None,
        "over_18": data.get("over_18", False),
        "link_flair_text": data.get("link_flair_text"),
    }


async def subreddit_posts(name: str, sort: str = "hot", limit: int = 25):
    name = name.strip()
    if not name or len(name) > 21 or not name.replace("_", "").isalnum():
        raise RedditError("Enter a valid subreddit name.")
    if sort not in {"hot", "new", "top", "rising"}:
        sort = "hot"
    limit = max(1, min(limit, 50))
    key = f"sub:{name.lower()}:{sort}:{limit}"
    cached = _cached(key)
    if cached is not None:
        return cached
    payload = await _get_json(f"/r/{quote(name, safe='')}/{sort}.json", {"limit": limit, "raw_json": 1})
    children = payload.get("data", {}).get("children", [])
    result = {
        "kind": "subreddit",
        "subreddit": name,
        "sort": sort,
        "posts": [_post(x.get("data", {})) for x in children],
        "after": payload.get("data", {}).get("after"),
    }
    _store(key, result)
    return result


async def search_posts(query: str, limit: int = 25):
    query = query.strip()
    if not query:
        raise RedditError("Enter something to search for.")
    if len(query) > 200:
        raise RedditError("Search query is too long.")
    limit = max(1, min(limit, 50))
    key = f"search:{query.lower()}:{limit}"
    cached = _cached(key)
    if cached is not None:
        return cached
    payload = await _get_json("/search.json", {
        "q": query, "limit": limit, "sort": "relevance",
        "type": "link", "raw_json": 1,
    })
    children = payload.get("data", {}).get("children", [])
    result = {"kind": "search", "query": query, "posts": [_post(x.get("data", {})) for x in children]}
    _store(key, result)
    return result


async def post_comments(post_id: str):
    if not post_id or len(post_id) > 16 or not post_id.isalnum():
        raise RedditError("Invalid post ID.")
    key = f"comments:{post_id}"
    cached = _cached(key)
    if cached is not None:
        return cached
    payload = await _get_json(f"/comments/{quote(post_id, safe='')}.json", {"raw_json": 1, "limit": 100})
    if not isinstance(payload, list) or len(payload) < 2:
        raise RedditError("Couldn't load this discussion.")
    post_children = payload[0].get("data", {}).get("children", [])
    comment_children = payload[1].get("data", {}).get("children", [])
    post = _post(post_children[0].get("data", {})) if post_children else None

    def flatten(nodes, depth=0):
        output = []
        for node in nodes:
            if node.get("kind") != "t1":
                continue
            d = node.get("data", {})
            output.append({
                "id": d.get("id"),
                "author": d.get("author") or "[deleted]",
                "body": d.get("body") or "[deleted]",
                "score": d.get("score", 0),
                "created_utc": d.get("created_utc"),
                "depth": min(depth, 8),
            })
            replies = d.get("replies")
            if isinstance(replies, dict):
                output.extend(flatten(replies.get("data", {}).get("children", []), depth + 1))
        return output

    result = {"post": post, "comments": flatten(comment_children)}
    _store(key, result)
    return result
