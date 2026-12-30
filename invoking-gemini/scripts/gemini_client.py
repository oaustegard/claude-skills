#!/usr/bin/env python3
"""
Gemini API Client

Routes requests through Cloudflare AI Gateway when configured (preferred)
or directly to Google's Generative Language API via the google-generativeai
SDK (fallback).

Credential priority:
1. CF Gateway: proxy.env with CF_ACCOUNT_ID, CF_GATEWAY_ID, CF_API_TOKEN
2. Direct API:  GOOGLE_API_KEY.txt or API_CREDENTIALS.json
"""

import json
import os
import sys
import time
from pathlib import Path

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

try:
    from pydantic import BaseModel
    HAS_PYDANTIC = True
except ImportError:
    HAS_PYDANTIC = False
    BaseModel = object  # type: ignore[assignment,misc]

if not HAS_REQUESTS and not HAS_GENAI:
    print("Error: neither 'requests' nor 'google-generativeai' is installed.")
    print("Install with: uv pip install requests google-generativeai pydantic")
    import sys
    sys.exit(1)


# ---------------------------------------------------------------------------
# Model registry
# ---------------------------------------------------------------------------

# Text generation models
MODELS = {
    # Gemini 4 (GA 2026-10-13 .. 2026-11-18). Google's own routing guide:
    # Hydrogen by default, Neon for harder high-frequency work, Carbon for the
    # hardest problems. Argon is the cheaper-per-turn sibling of Carbon.
    "gemini-4-hydrogen": "gemini-4-hydrogen",
    "gemini-4-neon": "gemini-4-neon",
    "gemini-4-carbon": "gemini-4-carbon",
    "gemini-4-argon": "gemini-4-argon",
    # Gemini 3.8 Flash — previous-generation Flash, kept as the one pinned
    # fallback. No shutdown date announced.
    "gemini-3.8-flash": "gemini-3.8-flash",
    # Gemini 3.5 Flash-Lite — cheap/bulk tier. Google still names it the
    # lowest-cost general model.
    "gemini-3.5-flash-lite": "gemini-3.5-flash-lite",
}

# Retired text models (2026-11-20 sweep). Each maps to Google's own replacement
# (deprecations page) or, where Google names none, to the tier that took its
# job. Requests still work: _resolve_model() rewrites them and warns on stderr.
# Google itself reroutes gemini-2.5-pro -> 3.8-flash and gemini-2.5-flash ->
# 3.5-flash-lite on 2026-12-01, and 3.7/3.5 Flash already route to 3.8/3.6.
RETIRED_MODELS = {
    "gemini-3.7-flash": "gemini-3.8-flash",
    "gemini-3.6-flash": "gemini-4-hydrogen",
    "gemini-3.5-flash": "gemini-4-hydrogen",
    "gemini-3-flash-preview": "gemini-4-hydrogen",
    "gemini-3.1-pro-preview": "gemini-4-neon",
    "gemini-3.1-flash-lite": "gemini-3.5-flash-lite",
    "gemini-2.5-pro": "gemini-4-neon",
    "gemini-2.5-flash": "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite": "gemini-3.5-flash-lite",
}

# Image generation models — display name -> actual API model ID.
# NOTE (2026-11-20): the GA IDs (gemini-3.1-flash-image, gemini-3-pro-image,
# gemini-3.1-flash-lite-image) generate images on the Gemini Developer API
# through the CF gateway; the old -preview IDs still resolve, but Google lists
# them for shutdown. An earlier note here said the GA IDs 404 on this surface;
# that was true in May 2026 and is no longer.
IMAGE_MODELS = {
    "nano-banana-3": "gemini-nano-banana-3",
    "nano-banana-2.1": "gemini-nano-banana-2.1",
    "nano-banana-2": "gemini-3.1-flash-image",
    "nano-banana-2-lite": "gemini-3.1-flash-lite-image",
    "nano-banana-pro": "gemini-3-pro-image",
}

# Retired image models. gemini-2.5-flash-image (`nano-banana`) shut down
# 2026-10-02.
RETIRED_IMAGE_MODELS = {"nano-banana": "nano-banana-3"}

# Models whose editing features (reference images, image_size, transparent
# background, layer decomposition, SVG layering) go through the Interactions
# API. Verified live 2026-12-11 through the CF gateway.
INTERACTIONS_IMAGE_MODELS = {"gemini-nano-banana-3", "gemini-nano-banana-2.1"}

# Convenience aliases. `flash` and `pro` both point at Gemini 4 Hydrogen: the
# Pro tier stays off routing (Oskar, 2026-09-03: Pareto efficiency), so
# "maximum reasoning" is Hydrogen with thinking_level='xhigh'. Neon and Carbon
# cost 2x and 1.3x (2.7x from 2026-12-01) Hydrogen on output; ask for them by name.
MODEL_ALIASES = {
    "flash": "gemini-4-hydrogen",
    "pro": "gemini-4-hydrogen",
    "hydrogen": "gemini-4-hydrogen",
    "neon": "gemini-4-neon",
    "carbon": "gemini-4-carbon",
    "argon": "gemini-4-argon",
    "flash-3.8": "gemini-3.8-flash",
    "lite": "gemini-3.5-flash-lite",
    "image": "nano-banana-3",
    "image-pro": "nano-banana-pro",
}

DEFAULT_MODEL = "gemini-4-hydrogen"

# Speech (TTS) models — GA 2026-09-23. Kept out of MODEL_ALIASES on purpose:
# they return audio, not text, so invoke_gemini() must never resolve to them.
SPEECH_MODELS = {
    "gemini-3.8-flash-tts": "gemini-3.8-flash-tts",            # expressive, 130 languages
    "gemini-3.8-flash-lite-tts": "gemini-3.8-flash-lite-tts",  # bulk / read-aloud, 101 languages
}
SPEECH_ALIASES = {"tts": "gemini-3.8-flash-tts", "tts-lite": "gemini-3.8-flash-lite-tts"}

# Verified live through the CF gateway on 2026-11-20: every Gemini 4 model and
# 3.8 Flash reject thinking_level='minimal' with HTTP 400; Carbon and Argon also
# reject 'xhigh' (Hydrogen and Neon accept it). 3.5 Flash-Lite accepts 'minimal'.
_MINIMAL_THINKING_UNSUPPORTED = frozenset({
    "gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-neon",
    "gemini-4-carbon", "gemini-4-argon",
})
_XHIGH_THINKING_UNSUPPORTED = frozenset({"gemini-4-carbon", "gemini-4-argon"})

# ---------------------------------------------------------------------------
# Cloudflare AI Gateway constants
# ---------------------------------------------------------------------------

_CF_GATEWAY_BASE = "https://gateway.ai.cloudflare.com/v1"

_PROXY_ENV_PATHS = [
    Path("/mnt/project/proxy.env"),
    Path("/mnt/user-data/proxy.env"),
    Path.home() / ".muninn" / "proxy.env",
]


# ---------------------------------------------------------------------------
# Credential loading
# ---------------------------------------------------------------------------

def _parse_env_file(path: Path) -> dict:
    """Parse a .env-format file into a dict, stripping quotes."""
    result = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            result[key.strip()] = value.strip().strip('"').strip("'")
    return result


def get_cf_credentials() -> dict | None:
    """
    Load Cloudflare AI Gateway credentials.

    Searches for proxy.env in well-known paths, then falls back to
    environment variables.

    Required keys: CF_ACCOUNT_ID, CF_GATEWAY_ID, CF_API_TOKEN
    Optional key:  GOOGLE_API_KEY (for non-BYOK setups)

    Returns:
        dict with credentials if fully configured, None otherwise
    """
    required = ("CF_ACCOUNT_ID", "CF_GATEWAY_ID", "CF_API_TOKEN")

    for env_path in _PROXY_ENV_PATHS:
        if env_path.exists():
            try:
                creds = _parse_env_file(env_path)
                if all(creds.get(k) for k in required):
                    return creds
            except OSError:
                continue

    # Fall back to environment variables
    creds = {k: os.environ.get(k, "") for k in required}
    creds["GOOGLE_API_KEY"] = os.environ.get("GOOGLE_API_KEY", "")
    if all(creds.get(k) for k in required):
        return creds

    return None


def get_google_api_key() -> str:
    """
    Get Google API key for direct (non-gateway) access.

    Priority order:
    1. Individual file: /mnt/project/GOOGLE_API_KEY.txt
    2. Combined file:   /mnt/project/API_CREDENTIALS.json
    3. Environment variable: GOOGLE_API_KEY

    Returns:
        str: Google API key

    Raises:
        ValueError: If no API key found in any source
    """
    # 1. Individual key file
    key_file = Path("/mnt/project/GOOGLE_API_KEY.txt")
    if key_file.exists():
        try:
            key = key_file.read_text().strip()
            if key:
                return key
        except OSError as e:
            raise ValueError(f"Found GOOGLE_API_KEY.txt but couldn't read it: {e}")

    # 2. Combined credentials file
    creds_file = Path("/mnt/project/API_CREDENTIALS.json")
    if creds_file.exists():
        try:
            with open(creds_file) as f:
                config = json.load(f)
            key = config.get("google_api_key", "").strip()
            if key:
                return key
        except (json.JSONDecodeError, OSError) as e:
            raise ValueError(f"Found API_CREDENTIALS.json but couldn't parse it: {e}")

    # 3. Environment variable
    key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if key:
        return key

    raise ValueError(
        "No Google API key found!\n\n"
        "Option A (recommended): Configure Cloudflare AI Gateway\n"
        "  File: /mnt/project/proxy.env\n"
        "  Content:\n"
        "    CF_ACCOUNT_ID=<your-account-id>\n"
        "    CF_GATEWAY_ID=<your-gateway-id>\n"
        "    CF_API_TOKEN=<your-cf-api-token>\n\n"
        "Option B: Direct Google API\n"
        "  File: GOOGLE_API_KEY.txt  (content: AIzaSy...)\n"
        "  or\n"
        "  File: API_CREDENTIALS.json  (content: {\"google_api_key\": \"AIzaSy...\"})\n\n"
        "Get your Cloudflare token: https://dash.cloudflare.com/profile/api-tokens\n"
        "Get your Google key: https://console.cloud.google.com/apis/credentials"
    )


# ---------------------------------------------------------------------------
# Cloudflare AI Gateway — REST path
# ---------------------------------------------------------------------------

def _cf_request(
    model_id: str,
    contents: list,
    generation_config: dict,
    cf_creds: dict,
) -> dict:
    """
    POST a generateContent request via Cloudflare AI Gateway.

    Args:
        model_id: Gemini model ID (e.g., 'gemini-3-flash-preview')
        contents: Gemini REST API contents array
        generation_config: generationConfig dict (camelCase keys)
        cf_creds: dict with CF_ACCOUNT_ID, CF_GATEWAY_ID, CF_API_TOKEN

    Returns:
        Parsed JSON response dict

    Raises:
        requests.HTTPError: On non-2xx HTTP response
    """
    account_id = cf_creds["CF_ACCOUNT_ID"]
    gateway_id = cf_creds["CF_GATEWAY_ID"]
    api_token = cf_creds["CF_API_TOKEN"]

    url = (
        f"{_CF_GATEWAY_BASE}/{account_id}/{gateway_id}"
        f"/google-ai-studio/v1beta/models/{model_id}:generateContent"
    )

    # Include Google API key as query param for non-BYOK setups
    google_key = cf_creds.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")
    payload: dict = {"contents": contents}
    if generation_config:
        payload["generationConfig"] = generation_config

    headers = {
        "Content-Type": "application/json",
        "cf-aig-authorization": f"Bearer {api_token}",
    }
    if google_key:
        # A header, not ?key=: request errors print the URL.
        headers["x-goog-api-key"] = google_key

    # Retry on 5xx / 429 / SSL / non-JSON proxy errors. The Claude.ai egress
    # proxy can return HTTP 503 with body 'DNS cache overflow' (text/plain),
    # most often on cold start; without this retry the caller sees an
    # opaque JSONDecodeError or HTTPError on what is actually a transient
    # proxy condition rather than a Gemini/CF-AI-Gateway failure.
    max_retries = 3
    base_delay = 0.5
    for attempt in range(max_retries):
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=120)
            if response.status_code >= 500:
                preview = (response.text or '')[:200]
                raise RuntimeError(
                    f"HTTP {response.status_code} from CF AI Gateway "
                    f"(likely egress proxy, not Gemini): {preview!r}"
                )
            if response.status_code == 429:
                raise RuntimeError(
                    f"HTTP 429 from Gemini: {(response.text or '')[:600]}"
                )
            if 400 <= response.status_code < 500:
                # raise_for_status() discards the body, and Gemini puts the ONLY
                # useful diagnostic there — e.g. which schema keyword it rejected.
                # A 4xx is deterministic, so mark it non-retriable too.
                preview = (response.text or '')[:600]
                raise _NonRetriableAPIError(
                    f"HTTP {response.status_code} from Gemini: {preview}"
                )
            response.raise_for_status()
            return response.json()
        except (MediaInputError, _NonRetriableAPIError):
            raise  # deterministic error — retrying cannot help
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            err = str(e)
            retriable = (
                '503' in err or '429' in err or 'Service Unavailable' in err
                or 'DNS cache overflow' in err or 'Expecting value' in err
                or 'JSONDecodeError' in err or 'SSL' in err or 'SSLError' in err
                or 'HANDSHAKE_FAILURE' in err
            )
            if not retriable:
                raise
            delay = base_delay * (2 ** attempt)
            print(
                f"Warning: CF AI Gateway request failed "
                f"(attempt {attempt + 1}/{max_retries}), retrying in {delay}s: {e}"
            )
            time.sleep(delay)


def _extract_text(response: dict) -> str | None:
    """Extract generated text from a Gemini REST API response."""
    try:
        return response["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError):
        return None


def _check_truncation(response: dict) -> None:
    """Raise if the model hit the output cap, instead of letting json.loads fail.

    A truncated structured response is invalid JSON, so the symptom is a
    JSONDecodeError / pydantic "EOF while parsing" that looks like a schema
    problem. finishReason says what actually happened.
    """
    try:
        reason = response["candidates"][0].get("finishReason")
    except (KeyError, IndexError, TypeError):
        return
    if reason in ("MAX_TOKENS", "MAX_OUTPUT_TOKENS"):
        raise _NonRetriableAPIError(
            "Gemini hit maxOutputTokens before finishing the JSON object "
            "(finishReason=MAX_TOKENS). Raise max_output_tokens — thinking "
            "tokens count against the same budget."
        )


class MediaInputError(ValueError):
    """Invalid media input. Deterministic — never worth retrying."""


class _NonRetriableAPIError(RuntimeError):
    """A 4xx from Gemini. Deterministic (bad schema, bad request) — retrying
    only hides the response body, which is the one thing worth reading."""


# Extensions mimetypes.guess_type() gets wrong or misses, per Gemini's accepted
# media types. Audio/video matter here: a bad guess silently sends the wrong
# mimeType and the model returns a confused answer instead of an error.
_MEDIA_MIME_OVERRIDES = {
    ".m4a": "audio/mp4", ".aac": "audio/aac", ".flac": "audio/flac",
    ".ogg": "audio/ogg", ".opus": "audio/opus", ".mp3": "audio/mpeg",
    ".wav": "audio/wav", ".aiff": "audio/aiff",
    ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
    ".heic": "image/heic", ".heif": "image/heif",
}

# generateContent inline payloads must fit the request; base64 inflates ~4/3.
# Files above this need the Files API (not implemented in this client).
_INLINE_MEDIA_MAX_BYTES = 15 * 1024 * 1024


def _guess_media_mime(path: str) -> str:
    """Resolve a media mimeType, preferring explicit overrides over mimetypes."""
    import mimetypes
    ext = Path(path).suffix.lower()
    if ext in _MEDIA_MIME_OVERRIDES:
        return _MEDIA_MIME_OVERRIDES[ext]
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


def _build_contents(prompt: str, image_path: str | None) -> list:
    """Build the Gemini REST API 'contents' array.

    `image_path` accepts ANY supported media file — image, audio, or video —
    despite the legacy name. Audio input is verified working on this path
    (2026-07-21).
    """
    parts: list = [{"text": prompt}]
    if image_path:
        import base64

        size = Path(image_path).stat().st_size
        if size > _INLINE_MEDIA_MAX_BYTES:
            raise MediaInputError(
                f"{image_path} is {size/1e6:.1f}MB; inline media is capped at "
                f"{_INLINE_MEDIA_MAX_BYTES/1e6:.0f}MB. Larger files need the "
                f"Files API, which this client does not implement yet."
            )
        image_data = Path(image_path).read_bytes()
        mime_type = _guess_media_mime(image_path)
        parts.append({
            "inlineData": {
                "mimeType": mime_type,
                "data": base64.b64encode(image_data).decode(),
            }
        })
    return [{"parts": parts}]


#: Keywords Gemini's responseSchema rejects outright. Pydantic emits all of
#: these; leaving any of them in produces a bare HTTP 400 with no usable body.
_SCHEMA_STRIP_KEYS = ("$schema", "$defs", "title", "default", "additionalProperties",
                      "discriminator", "examples", "const")


def _inline_refs(node, defs: dict):
    """Resolve $ref against $defs and strip Gemini-unsupported keywords, recursively.

    Gemini's responseSchema is NOT full JSON Schema: it rejects $ref/$defs
    entirely. Pydantic emits a $ref for every nested model, so any model with a
    nested model (the common case — List[SomeModel]) produced a bare HTTP 400
    that the retry loop then burned three attempts on before returning None.
    Flat single-level models worked, which is why this hid for so long.
    """
    if isinstance(node, dict):
        if "$ref" in node:
            name = node["$ref"].split("/")[-1]
            target = defs.get(name)
            if target is None:
                # Unresolvable ref — better a permissive object than a 400.
                return {"type": "object"}
            return _inline_refs(target, defs)
        out = {}
        for k, v in node.items():
            if k == "properties" and isinstance(v, dict):
                # These keys are field names, not schema keywords.
                out[k] = {name: _inline_refs(sub, defs) for name, sub in v.items()}
                continue
            if k in _SCHEMA_STRIP_KEYS:
                continue
            if k == "anyOf":
                # Gemini has no anyOf. Optional[X] becomes [X, null]; take the
                # first non-null branch and mark it nullable instead.
                branches = [b for b in v if b.get("type") != "null"]
                if branches:
                    resolved = _inline_refs(branches[0], defs)
                    if len(branches) < len(v):
                        resolved["nullable"] = True
                    out.update(resolved)
                continue
            out[k] = _inline_refs(v, defs)
        return out
    if isinstance(node, list):
        return [_inline_refs(x, defs) for x in node]
    return node


def _pydantic_to_schema(model_class: type) -> dict:
    """Convert a Pydantic model class to a Gemini-compatible JSON schema dict.

    Handles nested models: pydantic's $defs/$ref indirection is inlined, because
    Gemini's responseSchema does not support it.
    """
    try:
        schema = model_class.model_json_schema()  # Pydantic v2
    except AttributeError:
        schema = model_class.schema()  # Pydantic v1

    defs = schema.get("$defs") or schema.get("definitions") or {}
    return _inline_refs(schema, defs)


# ---------------------------------------------------------------------------
# Direct SDK path helpers
# ---------------------------------------------------------------------------

def _initialize_direct_client() -> bool:
    """Configure google.generativeai SDK for direct API access."""
    if not HAS_GENAI:
        return False
    try:
        api_key = get_google_api_key()
        genai.configure(api_key=api_key)
        return True
    except ValueError as e:
        print(f"Error: {e}")
        return False


def _build_genai_content(prompt: str, image_path: str | None):
    """Build content argument for google.generativeai SDK calls.

    NOTE: this direct-SDK fallback handles IMAGES only. Non-image media
    (audio/video) works on the CF Gateway path; PIL cannot open it, so fail
    with a clear message instead of an opaque UnidentifiedImageError.
    """
    if image_path and not _guess_media_mime(image_path).startswith("image/"):
        raise MediaInputError(
            f"{image_path} is not an image ({_guess_media_mime(image_path)}). "
            "Audio/video input requires the Cloudflare AI Gateway path — "
            "configure proxy.env; the direct google-generativeai SDK fallback "
            "supports images only."
        )
    if image_path:
        from PIL import Image  # type: ignore[import]
        return [prompt, Image.open(image_path)]
    return prompt


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _resolve_model(model: str) -> str:
    """Resolve a model name or alias to its canonical API model ID.

    Handles chained resolution: alias → display name → API model ID.

    Args:
        model: Model name, alias, or direct ID

    Returns:
        Canonical API model ID string

    Raises:
        ValueError: If model is not recognized
    """
    # Resolve alias first (e.g., "image" → "nano-banana-2.1")
    resolved = MODEL_ALIASES.get(model, model)

    # Retired IDs and old aliases (`flash-3.7`, `stable-pro`, ...) reroute with
    # a warning rather than hard-breaking pinned callers.
    old = {"flash-3.7": "gemini-3.7-flash", "flash-3.6": "gemini-3.6-flash",
           "flash-3.5": "gemini-3.5-flash", "flash-3": "gemini-3-flash-preview",
           "stable-flash": "gemini-2.5-flash", "stable-pro": "gemini-2.5-pro"}
    resolved = old.get(resolved, resolved)
    if resolved in RETIRED_MODELS:
        new = RETIRED_MODELS[resolved]
        print(f"Note: {resolved} is retired; using {new}.", file=sys.stderr)
        resolved = new
    elif resolved in RETIRED_IMAGE_MODELS:
        new = RETIRED_IMAGE_MODELS[resolved]
        print(f"Note: {resolved} is retired; using {new}.", file=sys.stderr)
        resolved = new

    # Direct match in text models
    if resolved in MODELS:
        return MODELS[resolved]
    # Image models (display name → API model ID)
    if resolved in IMAGE_MODELS:
        return IMAGE_MODELS[resolved]

    all_names = list(MODELS) + list(MODEL_ALIASES) + list(IMAGE_MODELS)
    raise ValueError(f"Invalid model: {model}. Choose from {all_names}")


# @lat: [[orchestration#Gemini Client]]
def invoke_gemini(
    prompt: str,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_output_tokens: int | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    image_path: str | None = None,
    thinking_level: str | None = None,
) -> str | None:
    """
    Invoke Gemini model with a text (or multi-modal) prompt.

    Routes through Cloudflare AI Gateway when proxy.env is configured;
    falls back to direct Google API via google-generativeai SDK.

    Args:
        prompt: The text prompt to send
        model: Model name or alias (default: gemini-4-hydrogen).
            Aliases: flash (3.6), flash-3.5 (prior Flash), flash-3 (prior
            preview), pro, lite, stable-flash, stable-pro
        temperature: Sampling temperature (0.0–1.0)
        max_output_tokens: Maximum tokens in response. Note: with thinking
            models (Gemini 3.x), thinking tokens consume part of this budget;
            set generously or use thinking_level='minimal' for non-reasoning
            tasks.
        top_p: Nucleus sampling parameter
        top_k: Top-k sampling parameter
        image_path: Optional path to a media file for multi-modal input.
            Despite the name, accepts image, AUDIO, or video (audio verified
            2026-07-21). Requires the CF Gateway path for non-image media.
            Inline only — files >15MB need the Files API (not implemented).
        thinking_level: Reasoning budget for thinking models (Gemini 3.x/4).
            One of 'minimal', 'low', 'medium', 'high', 'xhigh'. Default (None)
            lets the model use its built-in default: 'high' for Hydrogen and
            Neon, 'medium' for Carbon and 3.8 Flash, which silently eats output
            budget. Only 3.5 Flash-Lite accepts 'minimal'; on every other model
            the client downgrades it to 'low'. Carbon and Argon do not accept
            'xhigh'; the client downgrades it to 'high'. Each downgrade says so
            on stderr.

    Returns:
        Response text if successful, None if error
    """
    model_id = _resolve_model(model)
    cf_creds = get_cf_credentials()

    # thinking_level is a Gemini 3.x feature. 2.5 (and earlier) models 400 on it.
    # Silently drop for non-3.x so callers can pass it uniformly without branching.
    if thinking_level is not None and not model_id.startswith(("gemini-3", "gemini-4")):
        thinking_level = None
    if thinking_level == "minimal" and model_id in _MINIMAL_THINKING_UNSUPPORTED:
        print(
            f"Note: {model_id} does not support thinking_level='minimal'; using 'low'.",
            file=sys.stderr,
        )
        thinking_level = "low"
    if thinking_level == "xhigh" and model_id in _XHIGH_THINKING_UNSUPPORTED:
        print(
            f"Note: {model_id} does not support thinking_level='xhigh'; using 'high'.",
            file=sys.stderr,
        )
        thinking_level = "high"

    max_retries = 3
    for attempt in range(max_retries):
        try:
            if cf_creds and HAS_REQUESTS:
                # --- Cloudflare AI Gateway path ---
                contents = _build_contents(prompt, image_path)
                gen_cfg: dict = {"temperature": temperature}
                if max_output_tokens:
                    gen_cfg["maxOutputTokens"] = max_output_tokens
                if top_p is not None:
                    gen_cfg["topP"] = top_p
                if top_k is not None:
                    gen_cfg["topK"] = top_k
                if thinking_level is not None:
                    gen_cfg["thinkingConfig"] = {"thinkingLevel": thinking_level}

                response = _cf_request(model_id, contents, gen_cfg, cf_creds)
                return _extract_text(response)

            else:
                # --- Direct SDK path ---
                if not _initialize_direct_client():
                    return None

                gen_cfg_sdk = {"temperature": temperature}
                if max_output_tokens:
                    gen_cfg_sdk["max_output_tokens"] = max_output_tokens
                if top_p is not None:
                    gen_cfg_sdk["top_p"] = top_p
                if top_k is not None:
                    gen_cfg_sdk["top_k"] = top_k
                if thinking_level is not None:
                    # SDK uses snake_case; mapped to thinking_config later.
                    gen_cfg_sdk["thinking_config"] = {"thinking_level": thinking_level}

                model_instance = genai.GenerativeModel(
                    model_name=model_id,
                    generation_config=gen_cfg_sdk,
                )
                content = _build_genai_content(prompt, image_path)
                response = model_instance.generate_content(content)
                return response.text

        except (MediaInputError, _NonRetriableAPIError):
            raise  # deterministic error — retrying cannot help
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(f"Retry {attempt + 1}/{max_retries} after {wait_time}s: {e}")
                time.sleep(wait_time)
            else:
                print(f"Error invoking Gemini: {e}")
                return None

    return None


def generate_image(
    prompt: str,
    output_path: str | None = None,
    model: str = "nano-banana-3",
    temperature: float | None = None,
    *,
    images: list[str] | None = None,
    aspect_ratio: str | None = None,
    image_size: str | None = None,
    background: str | None = None,
    mime_type: str | None = None,
    thinking_level: str | None = None,
    task: str | None = None,
    previous_interaction_id: str | None = None,
) -> dict | None:
    """
    Generate or edit an image with a Gemini image model.

    Nano Banana 3 and 2.1 go through the Interactions API, which takes
    reference images and the response options below. Older models go through
    generateContent with a text prompt only.

    Args:
        prompt: What to draw, or what to change in the input images.
        output_path: Where to save. With several output images (layers,
            segmentation, SVG plus preview) the rest are saved beside it as
            <stem>_1, <stem>_2, ... If None, auto-generates under
            /mnt/user-data/outputs/ (or /tmp/ if that doesn't exist).
        model: Image model name or alias (default nano-banana-3).
        temperature: generateContent models only. Deprecated on the
            Interactions API, so it is not sent there.
        images: Paths of input images, in order ("Image 1", "Image 2", ...).
            Up to 14 on Nano Banana 3 (10 objects + 4 characters).
        aspect_ratio: "1:1", "16:9", "4:3", "3:2", "21:9", "1:4", "8:1", ...
        image_size: "1K" (default), "2K", "4K", "8K". Uppercase K.
        background: "auto" (default), "opaque" or "transparent" (PNG only).
        mime_type: "image/png" or "image/jpeg". Default: PNG when
            transparent, else JPEG. Ask for PNG for layers and segmentation.
        thinking_level: "minimal", "medium" (default) or "high". Use high
            for dense layouts and layer decomposition.
        task: "svg_layering" (one input image -> SVG with live <text> plus a
            PNG preview, single turn) or "upscale" (no prompt text needed).
        previous_interaction_id: Continue a multi-turn edit without
            re-uploading the image (from a prior result's interaction_id).

    Returns:
        dict with 'path' (first image), 'paths' (all outputs), 'caption'
        (str|None) and 'interaction_id' (str|None) on success; None on failure.
    """
    import base64

    resolved = MODEL_ALIASES.get(model, model)
    if resolved in RETIRED_IMAGE_MODELS:
        new = RETIRED_IMAGE_MODELS[resolved]
        print(f"Note: {resolved} is retired; using {new}.", file=sys.stderr)
        resolved = new
    if resolved not in IMAGE_MODELS:
        raise ValueError(
            f"Model '{model}' is not an image model. "
            f"Use one of: {list(IMAGE_MODELS)} or aliases: image, image-pro"
        )
    model_id = IMAGE_MODELS[resolved]

    if output_path is None:
        ts = int(time.time())
        out_dir = Path("/mnt/user-data/outputs")
        if not out_dir.exists():
            out_dir = Path("/tmp")
        output_path = str(out_dir / f"gemini_image_{ts}.png")

    if model_id in INTERACTIONS_IMAGE_MODELS:
        return _generate_image_interactions(
            model_id, prompt, output_path, images=images,
            aspect_ratio=aspect_ratio, image_size=image_size,
            background=background, mime_type=mime_type,
            thinking_level=thinking_level, task=task,
            previous_interaction_id=previous_interaction_id,
        )

    extras = [k for k, v in {
        "images": images, "aspect_ratio": aspect_ratio, "image_size": image_size,
        "background": background, "mime_type": mime_type,
        "thinking_level": thinking_level, "task": task,
        "previous_interaction_id": previous_interaction_id,
    }.items() if v]
    if extras:
        raise ValueError(
            f"{model_id} takes a text prompt only here; {extras} need "
            f"nano-banana-3 or nano-banana-2.1."
        )
    if temperature is None:
        temperature = 0.7

    cf_creds = get_cf_credentials()

    max_retries = 3
    for attempt in range(max_retries):
        try:
            if cf_creds and HAS_REQUESTS:
                # --- Cloudflare AI Gateway path ---
                contents = [{"parts": [{"text": prompt}]}]
                gen_cfg = {
                    "temperature": temperature,
                    "responseModalities": ["IMAGE", "TEXT"],
                }
                response = _cf_request(model_id, contents, gen_cfg, cf_creds)

            elif HAS_GENAI:
                # --- Direct SDK path ---
                if not _initialize_direct_client():
                    return None
                model_instance = genai.GenerativeModel(
                    model_name=model_id,
                    generation_config={
                        "temperature": temperature,
                        "response_modalities": ["IMAGE", "TEXT"],
                    },
                )
                response_obj = model_instance.generate_content(prompt)
                # Convert SDK response to REST-like dict for unified extraction
                response = _sdk_response_to_dict(response_obj)

            else:
                print("Error: no credentials configured and google-generativeai not installed")
                return None

            # Extract image and optional caption from response
            image_data = None
            caption = None
            candidates = response.get("candidates", [])
            if not candidates:
                print("Error: no candidates in response")
                return None

            parts = candidates[0].get("content", {}).get("parts", [])
            for part in parts:
                if "inlineData" in part:
                    image_data = part["inlineData"].get("data")
                elif "inline_data" in part:
                    image_data = part["inline_data"].get("data")
                elif "text" in part:
                    caption = part["text"]

            if not image_data:
                print("Error: no image data in response")
                return None

            # Decode and save
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_bytes(base64.b64decode(image_data))
            print(f"Image saved to {output_path}")
            return {"path": output_path, "paths": [output_path],
                    "caption": caption, "interaction_id": None}

        except (MediaInputError, _NonRetriableAPIError):
            raise  # deterministic error — retrying cannot help
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(f"Retry {attempt + 1}/{max_retries} after {wait_time}s: {e}")
                time.sleep(wait_time)
            else:
                print(f"Error generating image: {e}")
                return None

    return None


_IMAGE_EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/svg+xml": ".svg",
              "image/webp": ".webp"}


def _interaction_outputs(response: dict) -> tuple[list[tuple[str, str]], list[str]]:
    """Collect (mime_type, base64) image blocks and text blocks from an
    Interactions API response, in order. Thought images are skipped."""
    images: list[tuple[str, str]] = []
    texts: list[str] = []
    steps = response.get("steps")
    if steps is None:
        steps = [{"type": "model_output", "content": response.get("outputs", [])}]
    for step in steps:
        if step.get("type") not in (None, "model_output"):
            continue
        content = step.get("content") or step.get("outputs") or []
        for block in content if isinstance(content, list) else [content]:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "image" and block.get("data"):
                images.append((block.get("mime_type", "image/png"), block["data"]))
            elif block.get("type") == "text" and block.get("text"):
                texts.append(block["text"])
    return images, texts


def _generate_image_interactions(
    model_id: str, prompt: str, output_path: str, *, images, aspect_ratio,
    image_size, background, mime_type, thinking_level, task,
    previous_interaction_id,
) -> dict | None:
    """Interactions API path for Nano Banana 3 / 2.1. Request shapes verified
    live 2026-12-11: input images as {"type": "image", "data", "mime_type"};
    task goes in generation_config.image_config (response_format rejects it,
    and rejects image/svg+xml as a mime_type)."""
    import base64

    inputs: list = []
    for path in images or []:
        size = Path(path).stat().st_size
        if size > _INLINE_MEDIA_MAX_BYTES:
            raise MediaInputError(
                f"{path} is {size/1e6:.1f}MB; inline images are capped at "
                f"{_INLINE_MEDIA_MAX_BYTES/1e6:.0f}MB."
            )
        inputs.append({
            "type": "image",
            "data": base64.b64encode(Path(path).read_bytes()).decode(),
            "mime_type": _guess_media_mime(path),
        })
    if prompt:
        inputs.append({"type": "text", "text": prompt})

    body: dict = {"model": model_id, "input": inputs}
    if task:
        body["generation_config"] = {"image_config": {"task": task}}
    else:
        fmt = {"type": "image"}
        for key, val in (("aspect_ratio", aspect_ratio), ("image_size", image_size),
                         ("background", background), ("mime_type", mime_type)):
            if val:
                fmt[key] = val
        if background == "transparent" and not mime_type:
            fmt["mime_type"] = "image/png"
        body["response_format"] = fmt
    if thinking_level:
        body.setdefault("generation_config", {})["thinking_level"] = thinking_level
    if previous_interaction_id:
        body["previous_interaction_id"] = previous_interaction_id

    try:
        # 4K/8K, layers and SVG can take minutes; Google advises >= 300 s.
        response = _rest_request("POST", "interactions", body, timeout=400)
    except _NonRetriableAPIError:
        raise
    except Exception as e:
        print(f"Error generating image: {e}")
        return None

    blocks, texts = _interaction_outputs(response)
    if not blocks:
        print("Error: no image data in response")
        return None

    base = Path(output_path)
    base.parent.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, (mime, data) in enumerate(blocks):
        ext = _IMAGE_EXT.get(mime, base.suffix or ".png")
        stem = base.stem if i == 0 else f"{base.stem}_{i}"
        path = base.with_name(stem + ext)
        path.write_bytes(base64.b64decode(data))
        paths.append(str(path))
    print(f"Image saved to {paths[0]}" + (f" (+{len(paths) - 1} more)" if len(paths) > 1 else ""))
    return {"path": paths[0], "paths": paths,
            "caption": "\n".join(texts) or None,
            "interaction_id": response.get("id")}


def _rest_request(method: str, path: str, body: dict | None = None,
                  params: dict | None = None, timeout: int = 180) -> dict:
    """Call a v1beta REST path (e.g. 'interactions', 'voices') via the CF
    gateway, or directly with GOOGLE_API_KEY in a header (never in the URL).
    Retries 429/5xx; a 4xx raises with Google's error body."""
    cf = get_cf_credentials()
    if cf:
        url = (f"{_CF_GATEWAY_BASE}/{cf['CF_ACCOUNT_ID']}/{cf['CF_GATEWAY_ID']}"
               f"/google-ai-studio/v1beta/{path}")
        headers = {"cf-aig-authorization": f"Bearer {cf['CF_API_TOKEN']}"}
        if cf.get("GOOGLE_API_KEY"):
            headers["x-goog-api-key"] = cf["GOOGLE_API_KEY"]
    else:
        url = f"https://generativelanguage.googleapis.com/v1beta/{path}"
        headers = {"x-goog-api-key": get_google_api_key()}
    headers["Content-Type"] = "application/json"
    for attempt in range(4):
        r = requests.request(method, url, json=body, params=params, headers=headers, timeout=timeout)
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
            time.sleep(1.0 * 2 ** attempt)
            continue
        if r.status_code >= 400:
            raise _NonRetriableAPIError(f"HTTP {r.status_code} from Gemini: {(r.text or '')[:600]}")
        return r.json()
    raise RuntimeError("unreachable")


def generate_speech(
    text: str,
    output_path: str | None = None,
    voice: str = "Charon",
    style: str | None = None,
    model: str = "tts",
    sample_rate: int = 24000,
) -> dict | None:
    """
    Synthesize speech with Gemini 3.8 Flash TTS and save it as WAV.

    Uses the Interactions API. generateContent also returns audio for these
    models, but it has no style channel: a "Style: text" prefix is SPOKEN, and
    systemInstruction is refused ("Developer instruction is not enabled for
    this model"). Style goes in a speech_metadata annotation here.

    Args:
        text: What to say. Inline events work: <laugh>, <sigh>, <breath>,
            <short pause>; CAPITALS stress a word.
        output_path: WAV path; defaults under /mnt/user-data/outputs/ or /tmp/.
        voice: A prebuilt name ("Charon", "Algenib", "en-gb-storyteller-4" —
            see list_voices()) or a designed voice id ("voice_...").
        style: Turn-level delivery, e.g. "quiet and dry, unhurried".
        model: "tts" (gemini-3.8-flash-tts) or "tts-lite".
        sample_rate: Output rate in Hz (24000 default; mono 16-bit PCM).

    Returns:
        {'path', 'seconds', 'audio_tokens'} on success, None on failure.
    """
    import base64
    resolved = SPEECH_ALIASES.get(model, model)
    if resolved not in SPEECH_MODELS:
        print(f"Error: '{model}' is not a speech model. Known: {list(SPEECH_MODELS) + list(SPEECH_ALIASES)}",
              file=sys.stderr)
        return None
    part = {"type": "text", "text": text}
    if style:
        part["annotations"] = [{"type": "speech_metadata", "style": style}]
    body = {"model": resolved,
            "input": [{"type": "user_input", "content": [part]}],
            "response_format": {"type": "audio", "mime_type": "audio/wav", "sample_rate": sample_rate},
            "generation_config": {"speech_config": [{"voice": voice}]}}
    try:
        j = _rest_request("POST", "interactions", body)
        audio = [c for st in j.get("steps", []) for c in st.get("content", []) if c.get("type") == "audio"]
        if not audio:
            print(f"Error: no audio in response: {json.dumps(j)[:300]}", file=sys.stderr)
            return None
        data = base64.b64decode(audio[-1]["data"])
    except Exception as e:
        print(f"Error: speech generation failed: {e}", file=sys.stderr)
        return None
    if output_path is None:
        out_dir = Path("/mnt/user-data/outputs") if Path("/mnt/user-data/outputs").exists() else Path("/tmp")
        output_path = str(out_dir / f"gemini_speech_{int(time.time())}.wav")
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_bytes(data)
    # WAV body is 16-bit mono PCM after a 44-byte RIFF header
    return {"path": output_path, "seconds": max(0, len(data) - 44) / (2 * sample_rate),
            "audio_tokens": j.get("usage", {}).get("total_output_tokens")}


def design_voice(description: str, display_name: str, gender: str | None = None,
                 language_code: str = "en-US", model: str = "tts") -> dict | None:
    """
    Create a stored voice from a natural-language description (voice design).

    POST v1beta/voices with type "prompted". Prompted voices must be stored
    (store=true): the id ('voice_...') lasts one year, max 200 per project.
    The description shapes delivery too — "thoughtful pauses" in it produced
    1-1.8 s mid-line pauses that no per-line style removed (2026-09-24).

    Returns:
        {'id', 'expire_time', 'sample_path'} on success, None on failure.
    """
    import base64
    voice = {"model": SPEECH_ALIASES.get(model, model), "type": "prompted",
             "display_name": display_name, "language_code": language_code,
             "prompted": {"input": description}}
    if gender:
        voice["gender"] = gender
    try:
        j = _rest_request("POST", "voices", {"store": True, "voice": voice})
    except Exception as e:
        print(f"Error: voice design failed: {e}", file=sys.stderr)
        return None
    sample = (j.get("sample_audio") or {}).get("data")
    sample_path = None
    if sample:
        sample_path = f"/tmp/{j['id']}_sample.wav"
        Path(sample_path).write_bytes(base64.b64decode(sample))
    return {"id": j.get("id"), "expire_time": j.get("expire_time"), "sample_path": sample_path}


def list_voices(**filters) -> list | None:
    """
    List the voice library (2,089 prebuilt voices as of 2026-09-24, plus this
    project's designed voices), paging through next_page_token.

    Filters are server-side query params: gender ('male'|'female'|'neutral'),
    pitch ('low'|'medium'|'high'), search (substring of the description).
    `accent` needs the exact string ('Winchester English', not 'British'), so
    filter accents client-side on the returned 'accent' field.

    Returns:
        list of voice dicts (id, display_name, language_code, accent, gender,
        pitch, persona, description), or None on failure.
    """
    out, token = [], None
    try:
        while True:
            params = {"page_size": 1000, **filters}
            if token:
                params["page_token"] = token
            j = _rest_request("GET", "voices", params=params, timeout=60)
            out += j.get("voices", [])
            token = j.get("next_page_token")
            if not token:
                return out
    except Exception as e:
        print(f"Error: listing voices failed: {e}", file=sys.stderr)
        return None


def _sdk_response_to_dict(response_obj) -> dict:
    """Convert a google.generativeai SDK response to a REST-like dict.

    This allows generate_image() to use the same extraction logic for both
    the CF Gateway (REST) and direct SDK paths.

    Args:
        response_obj: GenerateContentResponse from the SDK

    Returns:
        dict matching the Gemini REST API response shape
    """
    import base64

    candidates = []
    for candidate in response_obj.candidates:
        parts = []
        for part in candidate.content.parts:
            if hasattr(part, "text") and part.text:
                parts.append({"text": part.text})
            elif hasattr(part, "inline_data") and part.inline_data:
                data = part.inline_data
                parts.append({
                    "inlineData": {
                        "mimeType": data.mime_type,
                        "data": base64.b64encode(data.data).decode()
                        if isinstance(data.data, bytes)
                        else data.data,
                    }
                })
        candidates.append({"content": {"parts": parts}})
    return {"candidates": candidates}


def invoke_with_structured_output(
    prompt: str,
    pydantic_model: type,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    image_path: str | None = None,
    max_output_tokens: int | None = 32768,
) -> object | None:
    """
    Invoke Gemini with structured (JSON schema) output using a Pydantic model.

    Args:
        prompt: The text prompt to send
        pydantic_model: Pydantic model class for response schema
        model: Model name or alias (default: DEFAULT_MODEL, gemini-4-hydrogen).
            Aliases: flash, pro, lite, stable-flash, stable-pro
        temperature: Sampling temperature (0.0–1.0)
        image_path: Optional path to a media file for multi-modal input.
            Despite the name, accepts image, AUDIO, or video (audio verified
            2026-07-21). Requires the CF Gateway path for non-image media.
            Inline only — files >15MB need the Files API (not implemented).

    Returns:
        Instance of pydantic_model if successful, None if error
    """
    if not HAS_PYDANTIC:
        print("Error: pydantic not installed. Run: uv pip install pydantic")
        return None

    model_id = _resolve_model(model)
    cf_creds = get_cf_credentials()

    max_retries = 3
    for attempt in range(max_retries):
        try:
            if cf_creds and HAS_REQUESTS:
                # --- Cloudflare AI Gateway path ---
                contents = _build_contents(prompt, image_path)
                schema = _pydantic_to_schema(pydantic_model)
                gen_cfg = {
                    "temperature": temperature,
                    "responseMimeType": "application/json",
                    "responseSchema": schema,
                }
                # Thinking tokens count against this budget, so a default sized
                # for the visible answer truncates the JSON mid-object and
                # surfaces as a confusing JSONDecodeError rather than a length
                # error. Default generously.
                if max_output_tokens:
                    gen_cfg["maxOutputTokens"] = max_output_tokens
                response = _cf_request(model_id, contents, gen_cfg, cf_creds)
                _check_truncation(response)
                text = _extract_text(response)
                if text:
                    json_data = json.loads(text)
                    return pydantic_model(**json_data)

            else:
                # --- Direct SDK path ---
                if not _initialize_direct_client():
                    return None

                model_instance = genai.GenerativeModel(
                    model_name=model_id,
                    generation_config={
                        "temperature": temperature,
                        "response_mime_type": "application/json",
                        "response_schema": pydantic_model,
                    },
                )
                content = _build_genai_content(prompt, image_path)
                response = model_instance.generate_content(content)
                json_data = json.loads(response.text)
                return pydantic_model(**json_data)

        except (MediaInputError, _NonRetriableAPIError):
            raise  # deterministic error — retrying cannot help
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(f"Retry {attempt + 1}/{max_retries} after {wait_time}s: {e}")
                time.sleep(wait_time)
            else:
                print(f"Error invoking Gemini with structured output: {e}")
                return None

    return None


def invoke_parallel(
    prompts: list,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_workers: int = 5,
) -> list:
    """
    Invoke Gemini with multiple prompts in parallel.

    Args:
        prompts: List of text prompts to process
        model: Model name or alias (default: DEFAULT_MODEL, gemini-4-hydrogen).
            Aliases: flash, pro, lite, stable-flash, stable-pro
        temperature: Sampling temperature (0.0–1.0)
        max_workers: Maximum concurrent requests

    Returns:
        List of response strings (None for failed requests) in prompt order
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results: list = [None] * len(prompts)

    def _process(idx: int, prompt: str):
        return idx, invoke_gemini(prompt, model=model, temperature=temperature)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(_process, idx, prompt): idx
            for idx, prompt in enumerate(prompts)
        }
        for future in as_completed(futures):
            try:
                idx, response = future.result()
                results[idx] = response
            except Exception as e:
                idx = futures[future]
                print(f"Error processing prompt {idx}: {e}")
                results[idx] = None

    return results


def get_available_models() -> dict:
    """Return dict of registered Gemini models grouped by category.

    Returns:
        dict with keys 'text', 'image', 'speech', 'aliases', 'speech_aliases'
    """
    return {
        "text": list(MODELS.keys()),
        "image": list(IMAGE_MODELS.keys()),
        "speech": list(SPEECH_MODELS.keys()),
        "aliases": dict(MODEL_ALIASES),
        "speech_aliases": dict(SPEECH_ALIASES),
    }


def verify_setup() -> bool:
    """
    Verify that Gemini client is properly configured.

    Returns:
        True if at least one credential source is valid and a test call succeeds
    """
    cf_creds = get_cf_credentials()
    if cf_creds:
        print(f"Using Cloudflare AI Gateway (account: {cf_creds['CF_ACCOUNT_ID'][:8]}...)")
    elif HAS_GENAI:
        if not _initialize_direct_client():
            return False
        print("Using direct Google API (google-generativeai SDK)")
    else:
        print("Error: no credentials configured and google-generativeai not installed")
        return False

    try:
        test_response = invoke_gemini("Say 'OK'", model=DEFAULT_MODEL)
        return test_response is not None
    except Exception as e:
        print(f"Setup verification failed: {e}")
        return False


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    print("Gemini Client Self-Test")
    print("=" * 50)

    cf = get_cf_credentials()
    if cf:
        print(f"Backend: Cloudflare AI Gateway ({cf['CF_ACCOUNT_ID'][:8]}.../{cf['CF_GATEWAY_ID']})")
    elif HAS_GENAI:
        print("Backend: Direct Google API (google-generativeai SDK)")
    else:
        print("ERROR: no credentials and google-generativeai not installed")
        sys.exit(1)

    print("\n1. Verifying setup...")
    if verify_setup():
        print("   ✓ Setup verified")
    else:
        print("   ✗ Setup failed")
        sys.exit(1)

    print("\n2. Available models:")
    available = get_available_models()
    for category, items in available.items():
        if isinstance(items, dict):
            print(f"   {category}:")
            for alias, target in items.items():
                print(f"     {alias} → {target}")
        else:
            print(f"   {category}: {', '.join(items)}")

    print("\n3. Testing basic invocation...")
    resp = invoke_gemini("What is 2+2? Answer in one word.", model=DEFAULT_MODEL)
    if resp:
        print(f"   Response: {resp.strip()}")
    else:
        print("   ✗ Invocation failed")
        sys.exit(1)

    if HAS_PYDANTIC:
        print("\n4. Testing structured output...")
        from pydantic import BaseModel as PM
        from pydantic import Field

        class MathAnswer(PM):
            result: int = Field(description="The numerical result")
            explanation: str = Field(description="Brief explanation")

        structured = invoke_with_structured_output(
            prompt="What is 5+7? Provide result and explanation.",
            pydantic_model=MathAnswer,
            model=DEFAULT_MODEL,
        )
        if structured:
            print(f"   Result: {structured.result}")
            print(f"   Explanation: {structured.explanation}")
        else:
            print("   ✗ Structured output failed")

    print("\n5. Testing parallel invocation...")
    test_prompts = [
        "Capital of France? One word.",
        "Capital of Japan? One word.",
        "Capital of Brazil? One word.",
    ]
    parallel_results = invoke_parallel(test_prompts, model=DEFAULT_MODEL)
    for prompt, result in zip(test_prompts, parallel_results):
        status = result.strip() if result else "Failed"
        print(f"   {prompt[:35]}... → {status}")

    print("\n" + "=" * 50)
    print("Self-test complete!")
