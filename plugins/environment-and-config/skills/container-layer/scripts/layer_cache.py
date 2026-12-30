"""
Layer cache: snapshot filesystem paths into a tarball and store/retrieve
via GitHub Releases on a designated repo.

Cache key = SHA-256 of Containerfile contents, used as the release tag.
"""

import json
import os
import subprocess
import urllib.error
import urllib.request
from datetime import UTC, datetime

TARBALL_NAME = "layer.tar.gz"


def _gh_api(
    endpoint: str,
    token: str,
    method: str = "GET",
    data: bytes | None = None,
    content_type: str = "application/json",
    timeout: int = 30,
) -> dict | None:
    """Make a GitHub API request."""
    url = f"https://api.github.com{endpoint}" if endpoint.startswith("/") else endpoint
    
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }
    if data and content_type:
        headers["Content-Type"] = content_type
    
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def _find_release(repo: str, tag: str, token: str) -> dict | None:
    """Find a release by tag."""
    return _gh_api(f"/repos/{repo}/releases/tags/{tag}", token)


def _create_release(repo: str, tag: str, token: str) -> dict:
    """Create a release (or return existing one)."""
    existing = _find_release(repo, tag, token)
    if existing:
        return existing
    
    payload = json.dumps({
        "tag_name": tag,
        "name": f"Container Layer {datetime.now(UTC).strftime('%Y-%m-%dT%H%M%SZ')} {tag}",
        "body": "Auto-generated container layer cache. Safe to delete.",
        "draft": False,
        "prerelease": True,
    }).encode()
    
    result = _gh_api(f"/repos/{repo}/releases", token, method="POST", data=payload)
    if not result:
        raise RuntimeError(f"Failed to create release {tag} on {repo}")
    return result


def _upload_asset(upload_url: str, filepath: str, token: str):
    """Upload a release asset."""
    # upload_url has {?name,label} template suffix — strip it
    upload_url = upload_url.split("{")[0]
    upload_url += f"?name={TARBALL_NAME}"
    
    with open(filepath, "rb") as f:
        data = f.read()
    
    size_mb = len(data) / (1024 * 1024)
    print(f"  Uploading {size_mb:.1f} MB...")
    
    headers = {
        "Authorization": f"token {token}",
        "Content-Type": "application/gzip",
        "Content-Length": str(len(data)),
    }
    
    req = urllib.request.Request(upload_url, data=data, headers=headers, method="POST")
    
    with urllib.request.urlopen(req, timeout=120) as resp:
        result = json.loads(resp.read())
        print(f"  Uploaded: {result.get('browser_download_url', 'ok')}")


def _find_asset_url(release: dict) -> str | None:
    """Find the layer tarball asset URL in a release."""
    for asset in release.get("assets", []):
        if asset["name"] == TARBALL_NAME:
            return asset["url"]  # API URL (needs Accept header for download)
    return None


def try_restore(repo: str, tag: str, token: str) -> bool:
    """
    Try to restore a cached layer from GitHub Releases.
    Returns True if successfully restored, False if cache miss.
    """
    print(f"  Checking cache: {repo} @ {tag}")
    
    release = _find_release(repo, tag, token)
    if not release:
        print("  Cache miss: no release found")
        return False
    
    asset_url = _find_asset_url(release)
    if not asset_url:
        print("  Cache miss: release exists but no tarball asset")
        return False
    
    # Download the asset
    print("  Cache hit — downloading layer...")

    tarball = "/tmp/_layer_restore.tar.gz"

    # Stream via urllib so the token stays in request headers, never in argv.
    # The previous implementation shelled out to curl with the token interpolated
    # into the command string; on TimeoutExpired, Python's exception __str__
    # echoed the full cmd (including the token) into stderr/logs/transcripts.
    # urllib keeps the secret in the Request object and out of any error message.
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/octet-stream",
    }
    req = urllib.request.Request(asset_url, headers=headers)

    try:
        # Per-read timeout, not wall-clock — multi-hundred-MB layers on slow
        # links won't trip the old hardcoded 120s ceiling.
        with urllib.request.urlopen(req, timeout=60) as resp, open(tarball, "wb") as out:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"  Download failed: {type(e).__name__}: {e}")
        if os.path.exists(tarball):
            os.remove(tarball)
        return False

    if not os.path.exists(tarball):
        print("  Download failed: no file written")
        return False
    
    size_mb = os.path.getsize(tarball) / (1024 * 1024)
    print(f"  Downloaded {size_mb:.1f} MB — extracting...")
    
    # Extract from root to restore absolute paths
    result = subprocess.run(
        f'tar -xzf "{tarball}" -C / 2>&1',
        shell=True, capture_output=True, text=True, timeout=120,
    )
    
    os.remove(tarball)
    
    if result.returncode != 0:
        # Some permission errors are expected and harmless
        errors = [l for l in result.stderr.splitlines() if "Cannot" not in l]
        if errors:
            print(f"  Extraction warnings: {'; '.join(errors[:3])}")
    
    print("  Layer restored")
    return True


def build_and_push(
    snapshot_paths: list[str],
    repo: str,
    tag: str,
    token: str,
) -> bool:
    """
    Create a tarball from snapshot_paths and upload as a GitHub Release asset.
    Returns False if there was something to cache and it was not saved.
    """
    if not snapshot_paths:
        print("  No paths to snapshot")
        return True
    
    # Filter to existing paths
    existing = [p for p in snapshot_paths if os.path.exists(p)]
    if not existing:
        print("  No existing paths to snapshot")
        return True
    
    print("  Paths to snapshot:")
    for p in existing:
        # Get size
        size = subprocess.run(
            f'du -sh "{p}" 2>/dev/null | cut -f1',
            shell=True, capture_output=True, text=True,
        ).stdout.strip()
        print(f"    {p} ({size})")
    
    tarball = "/tmp/_layer_build.tar.gz"
    
    # Build tarball with absolute paths (rooted at /). Feed the path list to
    # tar via a NUL-delimited -T file rather than the command line: a large
    # snapshot (thousands of individual files) overflows the single argv string
    # passed to `/bin/sh -c`, raising OSError [Errno 7] "Argument list too long"
    # at exec — which aborts the layer build entirely. -T reads names from a
    # file, so argv stays tiny regardless of how many paths are snapshotted.
    # --null pairs with NUL separators so paths with spaces need no quoting.
    filelist = "/tmp/_layer_build_files.txt"
    with open(filelist, "wb") as fh:
        fh.write(b"\0".join(os.fsencode(p) for p in existing))
    cmd = f'tar -czf "{tarball}" --null -T "{filelist}" 2>&1'

    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=300)

    try:
        os.remove(filelist)
    except OSError:
        pass

    if not os.path.exists(tarball):
        print(f"  Tarball creation failed: {result.stdout.strip()}")
        return False
    
    size_mb = os.path.getsize(tarball) / (1024 * 1024)
    print(f"  Layer tarball: {size_mb:.1f} MB")
    
    if size_mb > 2000:
        print(f"  WARNING: tarball is {size_mb:.0f} MB — GitHub release assets max at 2GB")
        os.remove(tarball)
        return False
    
    # Create release and upload
    try:
        # Delete existing release if present (to replace the asset)
        existing_release = _find_release(repo, tag, token)
        if existing_release:
            _gh_api(
                f"/repos/{repo}/releases/{existing_release['id']}",
                token, method="DELETE",
            )
            print("  Replaced existing cache entry")
        
        release = _create_release(repo, tag, token)
        _upload_asset(release["upload_url"], tarball, token)
        print(f"  ✓ Layer cached as {repo} release: {tag}")
        return True
    except Exception as e:
        print(f"  Cache push failed: {e}")
        return False
    finally:
        if os.path.exists(tarball):
            os.remove(tarball)
