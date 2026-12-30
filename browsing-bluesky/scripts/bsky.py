#!/usr/bin/env python3
"""Bluesky API client for browsing posts, users, feeds, firehose, and account analysis."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import requests

BASE = "https://api.bsky.app/xrpc"  # Public AppView for unauthenticated reads
PDS_BASE = "https://bsky.social/xrpc"  # PDS for authenticated requests

# Recognized values for the `transcribe` parameter on public read functions.
# Default None disables transcription entirely. When set, see image_transcribe.py
# for cost/quality empirics; the short version (re-measured 2026-11-20):
#   'gemini-lite'      — gemini-3.5-flash-lite: cheapest, fastest. Default choice.
#   'gemini-flash'     — gemini-4-hydrogen: for images that need interpreting, ~8x lite.
#   'gemini-3.5-flash' — old name for 'gemini-flash'.
#   'haiku'            — Anthropic single-vendor option, slower than lite, ~2x cost.
#   'opus'             — Anthropic, for interactive use where conversation context matters.
_TRANSCRIBE_ALIASES = {
    "haiku", "opus",
    "gemini-lite", "gemini-flash", "gemini-3.5-flash",
}

# Module-level session cache (memory only, never persisted)
_session_cache: dict[str, Any] = {}

#: Credential pairs this module will authenticate with, and the environment
#: prefix each one reads. Only the prefix varies; the two variable names are
#: always <PREFIX>BSKY_HANDLE and <PREFIX>BSKY_APP_PASSWORD.
IDENTITIES = {
    "muninn": "MUNINN_",
    "owner": "",
}

#: Preference order when BSKY_IDENTITY is unset. Muninn first, deliberately.
#: Both pairs are present in a booted container, and reading the unprefixed
#: one first meant every "authenticated" read — the following timeline, the
#: mutes and blocks and labelers that shape it — silently came back as the
#: account owner, from a skill documented as read-only that was nonetheless
#: holding an app password with write scope on his account. Measured
#: 2026-08-28: BSKY_HANDLE resolved to austegard.com, MUNINN_BSKY_HANDLE to
#: muninn.austegard.com, and nothing in the output said which one answered.
IDENTITY_ORDER = ("muninn", "owner")


def _credentials() -> tuple[str, str, str] | None:
    """Pick the credential pair to authenticate with.

    `BSKY_IDENTITY` names one exactly, and an incomplete pair under that name
    is an error rather than a licence to use the other. Unset, the first
    complete pair in IDENTITY_ORDER wins — so a machine holding only the
    documented BSKY_* pair still authenticates, and a container holding both
    stops picking the owner by accident.
    """
    wanted = os.environ.get("BSKY_IDENTITY", "").strip().lower()
    if wanted:
        if wanted not in IDENTITIES:
            raise ValueError(
                f"BSKY_IDENTITY={wanted!r} is not one of {sorted(IDENTITIES)}")
        order = (wanted,)
    else:
        order = IDENTITY_ORDER
    for name in order:
        prefix = IDENTITIES[name]
        handle = os.environ.get(f"{prefix}BSKY_HANDLE", "").strip()
        password = os.environ.get(f"{prefix}BSKY_APP_PASSWORD", "").strip()
        if handle and password:
            return name, handle, password
    return None


def _create_session() -> dict[str, Any] | None:
    """Create authenticated session using environment credentials.

    Reads MUNINN_BSKY_HANDLE / MUNINN_BSKY_APP_PASSWORD, falling back to the
    unprefixed BSKY_HANDLE / BSKY_APP_PASSWORD when no Muninn pair is set.
    `BSKY_IDENTITY=owner` selects the unprefixed pair explicitly.
    App passwords come from Settings → Privacy and Security → App Passwords.

    Returns:
        Session dict with accessJwt, refreshJwt, did, handle, or None if no credentials
    """
    global _session_cache

    creds = _credentials()
    if creds is None:
        return None
    identity, handle, app_password = creds

    try:
        r = requests.post(
            f"{PDS_BASE}/com.atproto.server.createSession",
            json={"identifier": handle, "password": app_password},
            timeout=10
        )
        r.raise_for_status()
        session = r.json()
        # Store creation time for token expiry tracking
        session["_created_at"] = time.time()
        # Which pair answered. A caller that cannot see this cannot tell
        # whose following graph, mutes and blocks shaped the reads.
        session["_identity"] = identity
        _session_cache = session
        return session
    except requests.RequestException:
        # Failed auth - return None to fall back to public access
        return None


def _refresh_session() -> dict[str, Any] | None:
    """Refresh an expired access token using the refresh token.

    Returns:
        Updated session dict or None if refresh failed
    """
    global _session_cache

    refresh_jwt = _session_cache.get("refreshJwt")
    if not refresh_jwt:
        return None

    try:
        r = requests.post(
            f"{PDS_BASE}/com.atproto.server.refreshSession",
            headers={"Authorization": f"Bearer {refresh_jwt}"},
            timeout=10
        )
        r.raise_for_status()
        session = r.json()
        session["_created_at"] = time.time()
        # refreshSession does not echo it back; carry it across.
        session["_identity"] = _session_cache.get("_identity")
        _session_cache = session
        return session
    except requests.RequestException:
        # Refresh failed - clear cache and fall back to public access
        _session_cache = {}
        return None


def _get_session() -> dict[str, Any] | None:
    """Get valid session, refreshing if needed.

    Access tokens expire after ~2 hours. This function checks if we have
    a cached session, refreshes if expired, or creates new if needed.

    Returns:
        Valid session dict or None
    """
    global _session_cache

    if not _session_cache:
        return _create_session()

    # Check if access token might be expired (~2 hours = 7200 seconds)
    # Refresh 5 minutes early to avoid edge cases
    created_at = _session_cache.get("_created_at", 0)
    if time.time() - created_at > 7000:
        refreshed = _refresh_session()
        if refreshed:
            return refreshed
        # If refresh failed, try creating new session
        return _create_session()

    return _session_cache


def _auth_headers() -> dict[str, str]:
    """Get authorization headers if authenticated session available.

    Returns:
        Dict with Authorization header if authenticated, empty dict otherwise
    """
    session = _get_session()
    if session and "accessJwt" in session:
        return {"Authorization": f"Bearer {session['accessJwt']}"}
    return {}


def _get_base_and_headers() -> tuple[str, dict[str, str]]:
    """Get appropriate base URL and headers based on auth state.

    When authenticated, uses PDS endpoint (bsky.social) with auth headers.
    When not authenticated, uses public AppView (api.bsky.app) without headers.

    Returns:
        Tuple of (base_url, headers_dict)
    """
    session = _get_session()
    if session and "accessJwt" in session:
        return PDS_BASE, {"Authorization": f"Bearer {session['accessJwt']}"}
    return BASE, {}


def is_authenticated() -> bool:
    """Check if currently authenticated with Bluesky.

    Returns:
        True if valid session exists, False otherwise
    """
    session = _get_session()
    return session is not None and "accessJwt" in session


def get_authenticated_user() -> str | None:
    """Get the handle of the currently authenticated user.

    Returns:
        Handle string if authenticated, None otherwise
    """
    session = _get_session()
    if session:
        return session.get("handle")
    return None


def authenticated_identity() -> dict[str, str] | None:
    """Which credential pair is answering, and as whom.

    `get_authenticated_user` returns a handle, which does not say whether
    that handle arrived because it was chosen or because it was the only
    pair set. Returns {identity, handle, did} or None when unauthenticated.
    """
    session = _get_session()
    if not session or "accessJwt" not in session:
        return None
    return {"identity": session.get("_identity", "unknown"),
            "handle": session.get("handle"), "did": session.get("did")}


def clear_session() -> None:
    """Clear the cached session. Useful for testing or switching accounts."""
    global _session_cache
    _session_cache = {}


def get_profile(handle: str) -> dict[str, Any]:
    """Get user profile info.

    Args:
        handle: Bluesky handle (with or without @)

    Returns:
        Dict with handle, display_name, description, followers, following, posts, did
    """
    handle = handle.lstrip("@")
    base, headers = _get_base_and_headers()
    r = requests.get(
        f"{base}/app.bsky.actor.getProfile",
        params={"actor": handle},
        headers=headers
    )
    r.raise_for_status()
    data = r.json()
    return {
        "handle": data.get("handle"),
        "display_name": data.get("displayName"),
        "description": data.get("description"),
        "followers": data.get("followersCount"),
        "following": data.get("followsCount"),
        "posts": data.get("postsCount"),
        "did": data.get("did"),
    }


def get_user_posts(
    handle: str,
    limit: int = 20,
    transcribe: str | None = None,
) -> list[dict[str, Any]]:
    """Get recent posts from a user.

    Args:
        handle: Bluesky handle (with or without @)
        limit: Max posts to return (default 20, max 100)
        transcribe: If set, transcribe images that have no alt text via
            the named model. One of 'gemini-lite' (default routine choice —
            cheapest), 'gemini-flash' (Gemini 4 Hydrogen, ~8x lite, for images
            that need interpreting), 'haiku' (Anthropic
            single-vendor), or 'opus' (Anthropic, interactive). Default None
            disables transcription. See image_transcribe.py for empirics.

    Returns:
        List of post dicts
    """
    handle = handle.lstrip("@")
    base, headers = _get_base_and_headers()
    r = requests.get(
        f"{base}/app.bsky.feed.getAuthorFeed",
        params={"actor": handle, "limit": min(limit, 100), "filter": "posts_no_replies"},
        headers=headers
    )
    r.raise_for_status()
    posts = [_parse_post(item["post"]) for item in r.json().get("feed", [])]
    return _maybe_transcribe_posts(posts, transcribe)


# @lat: [[bluesky#API Surface]]
def search_posts(
    query: str,
    author: str | None = None,
    since: str | None = None,
    until: str | None = None,
    lang: str | None = None,
    limit: int = 25,
    transcribe: str | None = None,
) -> list[dict[str, Any]]:
    """Search posts with advanced filters.

    Query can include: from:user mentions:user #tag domain:site lang:xx since:YYYY-MM-DD until:YYYY-MM-DD

    Args:
        query: Search query (supports advanced syntax)
        author: Filter to specific author handle (optional)
        since: Start date YYYY-MM-DD (optional)
        until: End date YYYY-MM-DD (optional)
        lang: Language code like 'en' (optional)
        limit: Max results (default 25, max 100)
        transcribe: 'haiku' | 'opus' | None — see get_user_posts.

    Returns:
        List of post dicts
    """
    parts = [query] if query else []
    if author:
        parts.append(f"from:{author.lstrip('@')}")
    if lang:
        parts.append(f"lang:{lang}")
    if since:
        parts.append(f"since:{since}")
    if until:
        parts.append(f"until:{until}")

    base, headers = _get_base_and_headers()
    r = requests.get(
        f"{base}/app.bsky.feed.searchPosts",
        params={"q": " ".join(parts), "limit": min(limit, 100)},
        headers=headers
    )
    r.raise_for_status()
    posts = [_parse_post(p) for p in r.json().get("posts", [])]
    return _maybe_transcribe_posts(posts, transcribe)


def get_feed_posts(
    feed_uri: str,
    limit: int = 20,
    transcribe: str | None = None,
) -> list[dict[str, Any]]:
    """Get posts from a feed or list.

    Accepts:
    - List URLs: https://bsky.app/profile/austegard.com/lists/3lankcdrlip2f
    - Feed URLs: https://bsky.app/profile/did:plc:xxx/feed/feedname
    - AT-URIs: at://did:plc:xxx/app.bsky.graph.list/xyz

    Args:
        feed_uri: Feed/list URL or AT-URI
        limit: Max posts (default 20, max 100)
        transcribe: 'haiku' | 'opus' | None — see get_user_posts.

    Returns:
        List of post dicts
    """
    # Extract AT-URI from URL if needed
    if feed_uri.startswith("http"):
        uri = _url_to_aturi(feed_uri)
    else:
        uri = feed_uri

    # Determine if it's a list or feed based on collection type
    # Auth is especially important for personalized feeds
    base, headers = _get_base_and_headers()

    if "app.bsky.graph.list" in uri:
        r = requests.get(
            f"{base}/app.bsky.feed.getListFeed",
            params={"list": uri, "limit": min(limit, 100)},
            headers=headers
        )
    else:
        r = requests.get(
            f"{base}/app.bsky.feed.getFeed",
            params={"feed": uri, "limit": min(limit, 100)},
            headers=headers
        )

    r.raise_for_status()
    posts = [_parse_post(item["post"]) for item in r.json().get("feed", [])]
    return _maybe_transcribe_posts(posts, transcribe)


def get_trending(limit: int = 10) -> list[dict[str, Any]]:
    """Get current trending topics with post counts and top actors.

    Uses app.bsky.unspecced.getTrends for rich trend data including
    post counts, status, category, and participating actors.

    Args:
        limit: Max trends to return (default 10, max 25)

    Returns:
        List of trend dicts with topic, displayName, link, startedAt,
        postCount, status, category, actors
    """
    base, headers = _get_base_and_headers()
    r = requests.get(
        f"{base}/app.bsky.unspecced.getTrends",
        params={"limit": min(limit, 25)},
        headers=headers
    )
    r.raise_for_status()
    trends = r.json().get("trends", [])
    results = []
    for t in trends:
        results.append({
            "topic": t.get("topic"),
            "display_name": t.get("displayName"),
            "link": t.get("link"),
            "started_at": t.get("startedAt"),
            "post_count": t.get("postCount", 0),
            "status": t.get("status"),
            "category": t.get("category"),
            "actors": [_parse_actor(a) for a in t.get("actors", [])],
        })
    return results


def get_trending_topics(limit: int = 10) -> dict[str, Any]:
    """Get lightweight list of trending topics and suggestions.

    Uses app.bsky.unspecced.getTrendingTopics for a compact overview.
    Lower token cost than get_trending() — use this for a quick scan
    before deciding which topics to explore further.

    Args:
        limit: Max topics to return (default 10, max 25)

    Returns:
        Dict with 'topics' and 'suggested' lists, each containing
        dicts with topic, displayName, description, link
    """
    base, headers = _get_base_and_headers()
    r = requests.get(
        f"{base}/app.bsky.unspecced.getTrendingTopics",
        params={"limit": min(limit, 25)},
        headers=headers
    )
    r.raise_for_status()
    data = r.json()

    def _parse_topic(t: dict) -> dict[str, Any]:
        return {
            "topic": t.get("topic"),
            "display_name": t.get("displayName"),
            "description": t.get("description"),
            "link": t.get("link"),
        }

    return {
        "topics": [_parse_topic(t) for t in data.get("topics", [])],
        "suggested": [_parse_topic(t) for t in data.get("suggested", [])],
    }


# @lat: [[bluesky#Firehose Sampling]]
def sample_firehose(duration: int = 10, filter: str | None = None) -> dict[str, Any]:
    """Sample the Bluesky firehose for trending topics.

    Prerequisites: Node.js with ws and https-proxy-agent packages
    Run once per session: cd /home/claude && npm install ws https-proxy-agent 2>/dev/null

    Args:
        duration: Sampling duration in seconds (default 10)
        filter: Optional term to filter posts (case-insensitive)

    Returns:
        Dict with window, stats, topWords, topPhrases, topTrigrams, entities, samplePosts
    """
    script_dir = Path(__file__).parent  # browsing-bluesky/scripts/
    zeitgeist_script = script_dir / "zeitgeist-sample.js"

    cmd = ["node", str(zeitgeist_script), "--duration", str(duration)]
    if filter:
        cmd.extend(["--filter", filter])

    import os
    env = os.environ.copy()
    env["NODE_PATH"] = "/home/claude/node_modules"

    # Redirect stderr to devnull to prevent progress output from interfering
    with open(os.devnull, 'w') as devnull:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=devnull,
                                text=True, check=True, env=env)

    return json.loads(result.stdout)


def get_thread(
    post_uri_or_url: str,
    depth: int = 6,
    parent_height: int = 80,
    transcribe: str | None = None,
) -> dict[str, Any]:
    """Get a post with its full thread context (parents and replies).

    Args:
        post_uri_or_url: AT-URI or bsky.app URL to a post
        depth: How many levels of replies to fetch (default 6, max 1000)
        parent_height: How many parent posts to fetch (default 80, max 1000)
        transcribe: 'haiku' | 'opus' | None — applied to every post in the
            thread (target, parents, replies). See get_user_posts for policy.

    Returns:
        Dict with 'post' (the target), 'parent' chain, and 'replies' tree
    """
    uri = _ensure_post_uri(post_uri_or_url)
    r = requests.get(f"{BASE}/app.bsky.feed.getPostThread", params={
        "uri": uri,
        "depth": min(depth, 1000),
        "parentHeight": min(parent_height, 1000)
    })
    r.raise_for_status()
    parsed = _parse_thread(r.json().get("thread", {}))
    return _maybe_transcribe_thread(parsed, transcribe)


def get_quotes(
    post_uri_or_url: str,
    limit: int = 25,
    transcribe: str | None = None,
) -> list[dict[str, Any]]:
    """Get posts that quote a specific post.

    Args:
        post_uri_or_url: AT-URI or bsky.app URL to the quoted post
        limit: Max results (default 25, max 100)
        transcribe: 'haiku' | 'opus' | None — see get_user_posts.

    Returns:
        List of quote post dicts
    """
    uri = _ensure_post_uri(post_uri_or_url)
    r = requests.get(f"{BASE}/app.bsky.feed.getQuotes", params={
        "uri": uri,
        "limit": min(limit, 100)
    })
    r.raise_for_status()
    posts = [_parse_post(p) for p in r.json().get("posts", [])]
    return _maybe_transcribe_posts(posts, transcribe)


def get_likes(post_uri_or_url: str, limit: int = 50) -> list[dict[str, Any]]:
    """Get users who liked a post.

    Args:
        post_uri_or_url: AT-URI or bsky.app URL
        limit: Max results (default 50, max 100)

    Returns:
        List of actor dicts with handle, display_name, did
    """
    uri = _ensure_post_uri(post_uri_or_url)
    r = requests.get(f"{BASE}/app.bsky.feed.getLikes", params={
        "uri": uri,
        "limit": min(limit, 100)
    })
    r.raise_for_status()
    return [_parse_actor(like["actor"]) for like in r.json().get("likes", [])]


def get_reposts(post_uri_or_url: str, limit: int = 50) -> list[dict[str, Any]]:
    """Get users who reposted a post.

    Args:
        post_uri_or_url: AT-URI or bsky.app URL
        limit: Max results (default 50, max 100)

    Returns:
        List of actor dicts
    """
    uri = _ensure_post_uri(post_uri_or_url)
    r = requests.get(f"{BASE}/app.bsky.feed.getRepostedBy", params={
        "uri": uri,
        "limit": min(limit, 100)
    })
    r.raise_for_status()
    return [_parse_actor(a) for a in r.json().get("repostedBy", [])]


def get_followers(handle: str, limit: int = 50) -> list[dict[str, Any]]:
    """Get accounts following a user.

    Args:
        handle: Bluesky handle (with or without @)
        limit: Max results (default 50, max 100)

    Returns:
        List of actor dicts
    """
    handle = handle.lstrip("@")
    r = requests.get(f"{BASE}/app.bsky.graph.getFollowers", params={
        "actor": handle,
        "limit": min(limit, 100)
    })
    r.raise_for_status()
    return [_parse_actor(f) for f in r.json().get("followers", [])]


def get_following(handle: str, limit: int = 50) -> list[dict[str, Any]]:
    """Get accounts a user follows.

    Args:
        handle: Bluesky handle (with or without @)
        limit: Max results (default 50, max 100)

    Returns:
        List of actor dicts
    """
    handle = handle.lstrip("@")
    r = requests.get(f"{BASE}/app.bsky.graph.getFollows", params={
        "actor": handle,
        "limit": min(limit, 100)
    })
    r.raise_for_status()
    return [_parse_actor(f) for f in r.json().get("follows", [])]


def search_users(query: str, limit: int = 25) -> list[dict[str, Any]]:
    """Search for users by handle, display name, or bio.

    Args:
        query: Search terms
        limit: Max results (default 25, max 100)

    Returns:
        List of actor dicts with profile info
    """
    r = requests.get(f"{BASE}/app.bsky.actor.searchActors", params={
        "q": query,
        "limit": min(limit, 100)
    })
    r.raise_for_status()
    return [_parse_actor(a) for a in r.json().get("actors", [])]


# ============================================================================
# Account Analysis Functions (consolidated from categorizing-bsky-accounts)
# ============================================================================

VENV_PYTHON = "/home/claude/yake-venv/bin/python"

def _paginated_graph_fetch(
    handle: str,
    endpoint: str,
    result_key: str,
    limit: int = 100
) -> list[dict[str, Any]]:
    """Fetch paginated graph data (followers/following).

    Internal helper to avoid code duplication between get_all_following/get_all_followers.

    Args:
        handle: Bluesky handle
        endpoint: API endpoint (e.g., "app.bsky.graph.getFollows")
        result_key: Key in response containing results (e.g., "follows")
        limit: Max accounts to return

    Returns:
        List of actor dicts
    """
    all_accounts = []
    cursor = None

    while len(all_accounts) < limit:
        batch_size = min(100, limit - len(all_accounts))
        params = {"actor": handle, "limit": batch_size}
        if cursor:
            params["cursor"] = cursor

        r = requests.get(f"{BASE}/{endpoint}", params=params)
        r.raise_for_status()
        data = r.json()
        accounts = data.get(result_key, [])

        if not accounts:
            break

        all_accounts.extend([_parse_actor(a) for a in accounts])
        cursor = data.get("cursor")

        if not cursor or len(all_accounts) >= limit:
            break

    return all_accounts[:limit]


def get_all_following(handle: str, limit: int = 100) -> list[dict[str, Any]]:
    """Get all accounts a user follows with pagination.

    Unlike get_following() which caps at 100, this handles cursor-based
    pagination to fetch larger lists.

    Args:
        handle: Bluesky handle (with or without @)
        limit: Max accounts to return (default 100)

    Returns:
        List of actor dicts
    """
    return _paginated_graph_fetch(
        handle.lstrip("@"),
        "app.bsky.graph.getFollows",
        "follows",
        limit
    )


def get_all_followers(handle: str, limit: int = 100) -> list[dict[str, Any]]:
    """Get all accounts following a user with pagination.

    Unlike get_followers() which caps at 100, this handles cursor-based
    pagination to fetch larger lists.

    Args:
        handle: Bluesky handle (with or without @)
        limit: Max accounts to return (default 100)

    Returns:
        List of actor dicts
    """
    return _paginated_graph_fetch(
        handle.lstrip("@"),
        "app.bsky.graph.getFollowers",
        "followers",
        limit
    )


def extract_post_text(posts: list[dict[str, Any]]) -> str:
    """Extract and concatenate text content from posts.

    Args:
        posts: List of post dicts (from get_user_posts)

    Returns:
        Concatenated text from all posts
    """
    return " ".join(p.get("text", "") for p in posts if p.get("text"))


def find_skill(name: str) -> Path | None:
    """Folder of the installed skill `name`: next to this skill, then plugin installs, then side-load mounts."""
    here = Path(__file__).resolve().parent
    while here != here.parent and not (here / "SKILL.md").is_file():
        here = here.parent
    home = Path.home() / ".claude"
    plugin = [*home.glob(f"plugins/*/*/*/skills/{name}"), *home.glob(f"plugins/*/*/*/*/skills/{name}")]
    plugin.sort(key=lambda d: (d / "SKILL.md").stat().st_mtime if (d / "SKILL.md").is_file() else 0, reverse=True)
    for d in [here.parent / name, *plugin, *sorted(Path("/mnt/skills").glob(f"*/{name}"))]:
        if (d / "SKILL.md").is_file():
            return d
    return None


def extract_keywords(
    text: str,
    top_n: int = 10,
    stopwords: str = "en"
) -> list[str]:
    """Extract keywords from text using YAKE via extracting-keywords skill.

    Runs YAKE from the extracting-keywords venv, or this interpreter if there
    is no venv. Prints why to stderr when extraction fails.

    Args:
        text: Text to extract keywords from
        top_n: Number of keywords to return (default 10)
        stopwords: Stopwords to use - "en" (English), "ai" (AI/ML domain),
                   or "ls" (Life Sciences domain). Default "en".

    Returns:
        List of keyword strings (empty if extraction fails or text too short)
    """
    if not text or len(text) < 100:
        return []

    try:
        python = VENV_PYTHON if os.path.exists(VENV_PYTHON) else sys.executable

        # Try multiple possible paths for extracting-keywords assets
        possible_paths = [
            "/home/user/claude-skills/extracting-keywords/assets",
            str(Path(__file__).parent.parent.parent / "extracting-keywords" / "assets")
        ]
        located = find_skill("extracting-keywords")
        if located:
            possible_paths.append(str(located / "assets"))

        assets_path = None
        for path in possible_paths:
            if os.path.exists(os.path.join(path, "stopwords_ai.txt")):
                assets_path = path
                break

        if not assets_path:
            # Fall back to basic English stopwords
            stopwords_config = "stopwords_config = {'lan': 'en'}"
        else:
            stopwords_files = {
                "ai": os.path.join(assets_path, "stopwords_ai.txt"),
                "ls": os.path.join(assets_path, "stopwords_ls.txt")
            }
            if stopwords in stopwords_files and os.path.exists(stopwords_files[stopwords]):
                stopwords_config = f"""
with open('{stopwords_files[stopwords]}', 'r') as f:
    stopwords_config = {{'stopwords': set(line.strip().lower() for line in f)}}
"""
            else:
                stopwords_config = f"stopwords_config = {{'lan': '{stopwords}'}}"

        # Write text to temp file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp:
            tmp.write(text)
            tmp_path = tmp.name

        extraction_script = f"""
import yake

with open('{tmp_path}', 'r') as f:
    text = f.read()

{stopwords_config}

kw_extractor = yake.KeywordExtractor(n=3, dedupLim=0.9, top={top_n}, **stopwords_config)
keywords = kw_extractor.extract_keywords(text)

for kw, score in keywords:
    print(kw)
"""

        result = subprocess.run(
            [python, "-c", extraction_script],
            capture_output=True,
            text=True,
            timeout=30
        )

        os.unlink(tmp_path)

        if result.returncode == 0:
            return [line.strip() for line in result.stdout.strip().split('\n') if line.strip()]
        if "No module named 'yake'" in result.stderr:
            print(f"Keywords skipped: yake is not installed for {python} (pip install yake, "
                  "or set up the extracting-keywords venv)", file=sys.stderr)
        else:
            print(f"Keyword extraction error: {result.stderr}", file=sys.stderr)
        return []

    except (subprocess.SubprocessError, OSError) as e:
        print(f"Keyword extraction error: {e}", file=sys.stderr)
        return []


# @lat: [[bluesky#Account Analysis]]
def analyze_account(
    handle: str,
    posts_limit: int = 20,
    stopwords: str = "en"
) -> dict[str, Any]:
    """Analyze a single account: fetch profile, posts, and extract keywords.

    Args:
        handle: Bluesky handle (with or without @)
        posts_limit: Number of posts to fetch (default 20, max 100)
        stopwords: Stopwords for keyword extraction ("en", "ai", "ls")

    Returns:
        Dict with handle, display_name, description, keywords, post_count
    """
    handle = handle.lstrip("@")

    # Get profile
    profile = get_profile(handle)

    # Get posts and extract text
    posts = get_user_posts(handle, limit=posts_limit)
    own = (profile.get("handle") or handle).lower()
    posts = [p for p in posts if p.get("author_handle", "").lower() == own]  # reposts are others' words
    text = extract_post_text(posts)

    # Extract keywords
    keywords = extract_keywords(text, stopwords=stopwords)

    return {
        "handle": profile.get("handle"),
        "display_name": profile.get("display_name"),
        "description": profile.get("description") or "(no bio)",
        "keywords": keywords,
        "post_count": len(posts),
        "followers": profile.get("followers"),
        "following": profile.get("following"),
    }


def analyze_accounts(
    handles: list[str] | None = None,
    following: str | None = None,
    followers: str | None = None,
    limit: int = 100,
    posts_per_account: int = 20,
    stopwords: str = "en",
    exclude_patterns: list[str] | None = None
) -> list[dict[str, Any]]:
    """Analyze multiple Bluesky accounts for categorization.

    Provide ONE of: handles list, following handle, or followers handle.

    Args:
        handles: List of handles to analyze
        following: Analyze accounts followed by this handle
        followers: Analyze accounts following this handle
        limit: Max accounts to analyze (default 100)
        posts_per_account: Posts to fetch per account (default 20)
        stopwords: Stopwords for keyword extraction ("en", "ai", "ls")
        exclude_patterns: Skip accounts with these keywords in bio/posts

    Returns:
        List of account analysis dicts, each with:
        - handle, display_name, description, keywords, post_count
    """
    # Get accounts list
    if handles:
        accounts = [{"handle": h.lstrip("@")} for h in handles[:limit]]
    elif following:
        accounts = get_all_following(following, limit=limit)
    elif followers:
        accounts = get_all_followers(followers, limit=limit)
    else:
        raise ValueError("Provide handles, following, or followers parameter")

    results = []
    exclude_patterns = exclude_patterns or []

    # Process accounts, gracefully skipping failures
    # Unlike single-fetch functions that raise on error, batch analysis
    # continues on individual failures (private accounts, deleted users,
    # rate limits on specific requests) to return partial results
    for account in accounts:
        handle = account.get("handle", "")
        if not handle:
            continue

        try:
            analysis = analyze_account(handle, posts_per_account, stopwords)

            # Check exclusion patterns
            if exclude_patterns:
                combined_text = f"{analysis.get('description', '')} {' '.join(analysis.get('keywords', []))}".lower()
                if any(p.lower() in combined_text for p in exclude_patterns):
                    continue

            results.append(analysis)
        except requests.RequestException:
            # Skip accounts that fail API calls (private, deleted, rate limited)
            continue

    return results


def _parse_post(post: dict) -> dict[str, Any]:
    """Extract useful fields from post object."""
    record = post.get("record", {})
    author = post.get("author", {})
    uri_parts = post.get("uri", "").split("/")

    # Extract full URLs from facets (post text truncates URLs with "...")
    links = []
    for facet in record.get("facets", []):
        for feature in facet.get("features", []):
            if feature.get("$type") == "app.bsky.richtext.facet#link":
                uri = feature.get("uri")
                if uri:
                    links.append(uri)

    # Two embed surfaces:
    #   record.embed.images[]    — author-supplied; carries alt text
    #   post.embed.images[]      — hydrated view; carries CDN URLs (thumb,
    #                              fullsize). Same ordering as the record.
    # We zip the two to produce a richer `images` list while preserving the
    # legacy `image_alts` field unchanged for back compat.
    # A quote post with pictures (recordWithMedia) nests them under `media`.
    record_embed = record.get("embed") or {}
    view_embed = post.get("embed") or {}
    record_images = (record_embed.get("media") or record_embed).get("images", []) or []
    view_images = (view_embed.get("media") or view_embed).get("images", []) or []

    image_alts = [img.get("alt", "") for img in record_images if img.get("alt")]

    images: list[dict[str, Any]] = []
    n = max(len(record_images), len(view_images))
    for i in range(n):
        rec_img = record_images[i] if i < len(record_images) else {}
        view_img = view_images[i] if i < len(view_images) else {}
        images.append({
            "alt": rec_img.get("alt", "") or "",
            # Prefer fullsize for transcription; thumb is a fallback only.
            "url": view_img.get("fullsize") or view_img.get("thumb") or "",
            "transcription": None,
        })

    return {
        "uri": post.get("uri"),
        "text": record.get("text", ""),
        "created_at": record.get("createdAt"),
        "author_handle": author.get("handle"),
        "author_name": author.get("displayName"),
        "likes": post.get("likeCount", 0),
        "reposts": post.get("repostCount", 0),
        "replies": post.get("replyCount", 0),
        "links": links,
        "image_alts": image_alts,
        "images": images,
        "url": f"https://bsky.app/profile/{author.get('handle')}/post/{uri_parts[-1]}" if uri_parts else None,
    }


def _maybe_transcribe_posts(
    posts: list[dict[str, Any]],
    transcribe: str | None,
) -> list[dict[str, Any]]:
    """Fill in `transcription` for images that have no alt text.

    Policy (matches the documented contract on every public function that
    accepts the `transcribe` parameter):
      - transcribe is None: no-op. Returns posts unchanged.
      - transcribe is 'haiku' or 'opus': for each post, for each image whose
        alt is empty AND whose url is non-empty, fetch + transcribe via
        image_transcribe.transcribe_image(url, model_alias=transcribe).
        Images that already have alt text are left untouched (the alt IS the
        signal; transcribing again would just spend tokens to maybe disagree).

    Mutates the post dicts in place and also returns the list for chaining.
    Failures (network, API errors) leave `transcription` as None — callers
    that need to distinguish "no alt, never tried" from "tried, failed" can
    use `image['url']` truthiness combined with `transcription is None`.
    """
    if transcribe is None:
        return posts
    if transcribe not in _TRANSCRIBE_ALIASES:
        raise ValueError(
            f"transcribe must be one of {sorted(_TRANSCRIBE_ALIASES)!r} or None; "
            f"got {transcribe!r}"
        )

    # Local import to keep `bsky.py` usable in environments where Anthropic
    # credentials or the anthropic library aren't available. The import only
    # fires when transcription is actually requested.
    try:
        from image_transcribe import transcribe_image
    except ImportError:
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from image_transcribe import transcribe_image

    for post in posts:
        for img in post.get("images", []):
            if img.get("alt"):
                continue  # Alt present — author told us; trust it.
            url = img.get("url")
            if not url:
                continue  # No URL (e.g. quote-only embed); nothing to transcribe.
            img["transcription"] = transcribe_image(url, model_alias=transcribe)

    return posts


def _maybe_transcribe_thread(
    thread_result: dict[str, Any],
    transcribe: str | None,
) -> dict[str, Any]:
    """Walk a parsed thread and transcribe images on every post within it.

    Threads recurse through `post`, `parent`, and `replies[]`. We flatten the
    posts into a list, run _maybe_transcribe_posts once (mutates in place),
    and return the original thread dict.
    """
    if transcribe is None:
        return thread_result

    flat: list[dict[str, Any]] = []

    def _collect(node: dict[str, Any]) -> None:
        if "post" in node:
            flat.append(node["post"])
        if "parent" in node:
            _collect(node["parent"])
        for reply in node.get("replies", []) or []:
            _collect(reply)

    _collect(thread_result)
    _maybe_transcribe_posts(flat, transcribe)
    return thread_result


def _url_to_aturi(url: str) -> str:
    """Convert bsky.app URL to AT-URI."""
    # Example: https://bsky.app/profile/austegard.com/lists/3lankcdrlip2f
    # -> at://did:plc:xxx/app.bsky.graph.list/3lankcdrlip2f

    # Extract handle/did and resource ID
    match = re.match(r"https://bsky\.app/profile/([^/]+)/(lists|feed)/([^/?]+)", url)
    if not match:
        raise ValueError(f"Invalid bsky.app URL: {url}")

    actor, resource_type, resource_id = match.groups()

    # Resolve handle to DID if needed
    if not actor.startswith("did:"):
        profile = get_profile(actor)
        did = profile["did"]
    else:
        did = actor

    # Map resource type to collection
    collection = {
        "lists": "app.bsky.graph.list",
        "feed": "app.bsky.feed.generator"
    }[resource_type]

    return f"at://{did}/{collection}/{resource_id}"


def _ensure_post_uri(uri_or_url: str) -> str:
    """Convert bsky.app post URL to AT-URI if needed."""
    if uri_or_url.startswith("at://"):
        return uri_or_url
    if uri_or_url.startswith("http"):
        return _url_to_post_uri(uri_or_url)
    raise ValueError(f"Invalid post reference: {uri_or_url}")


def _url_to_post_uri(url: str) -> str:
    """Convert bsky.app/profile/X/post/Y to AT-URI."""
    match = re.match(r"https://bsky\.app/profile/([^/]+)/post/([^/?]+)", url)
    if not match:
        raise ValueError(f"Invalid post URL: {url}")
    actor, rkey = match.groups()

    if not actor.startswith("did:"):
        profile = get_profile(actor)
        did = profile["did"]
    else:
        did = actor

    return f"at://{did}/app.bsky.feed.post/{rkey}"


def _parse_actor(actor: dict) -> dict[str, Any]:
    """Extract useful fields from actor object."""
    return {
        "handle": actor.get("handle"),
        "display_name": actor.get("displayName"),
        "did": actor.get("did"),
        "description": actor.get("description"),
        "avatar": actor.get("avatar"),
        "followers": actor.get("followersCount"),
        "following": actor.get("followsCount"),
    }


def _parse_thread(thread: dict, depth: int = 0) -> dict[str, Any]:
    """Parse thread response into clean structure."""
    result = {}

    if "post" in thread:
        result["post"] = _parse_post(thread["post"])
        result["post"]["quote_count"] = thread["post"].get("quoteCount", 0)

    if "parent" in thread:
        result["parent"] = _parse_thread(thread["parent"], depth + 1)

    if "replies" in thread:
        result["replies"] = [_parse_thread(r, depth + 1) for r in thread["replies"]]

    return result
