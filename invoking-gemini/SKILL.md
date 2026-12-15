---
name: invoking-gemini
description: Invokes Google Gemini models for structured outputs, image generation and editing, text-to-speech narration, multi-modal tasks, and Google-specific features. Use when users request Gemini, image generation or image editing, Gemini TTS or a synthesized voice, structured JSON output, Google API integration, or cost-effective parallel processing.
metadata:
  version: 0.12.2
---

# Invoking Gemini

Skill folder: `${CLAUDE_SKILL_DIR}`. Paths that begin with it point into this skill's own files. If you see CLAUDE_SKILL_DIR unexpanded (in a reference file, or when this file was read without Claude Code loading it as a skill), it stands for the folder this SKILL.md was read from.

Delegate tasks to Google's Gemini models when they offer advantages over Claude.

## When to Use Gemini

**Image generation and editing:**
- Blog header images, illustrations, posters, infographics
- Style-guided image creation (risograph, editorial, etc.)
- Text rendering in images, including multi-line layouts
- Editing an existing image: change one element, its text or colour, and keep the rest
- Transparent assets, layer decomposition, SVG with editable text

**Speech (TTS):**
- Narration, voice-over, read-aloud with style direction per line
- A custom voice designed from a written description
- Two-speaker dialogue

**Structured outputs:**
- JSON Schema validation with property ordering guarantees
- Pydantic model compliance
- Strict schema adherence (enum values, required fields)

**Cost optimization:**
- Parallel batch processing (Gemini 3 Flash is lightweight)
- High-volume simple tasks

**Multi-modal tasks:**
- Image analysis with JSON output
- Video processing
- Audio transcription with structure

## Setup

```bash
uv pip install requests pydantic
```

**Credentials — Option A (recommended): Cloudflare AI Gateway**

Source `/mnt/project/proxy.env` with `CF_ACCOUNT_ID`, `CF_GATEWAY_ID`, `CF_API_TOKEN`.
Requests route through Cloudflare AI Gateway, bypassing IP blocks. Google API key stored in gateway via BYOK.

**Credentials — Option B: Direct Google API**

If no `proxy.env`, falls back to direct: `GOOGLE_API_KEY.txt` or `API_CREDENTIALS.json`.

## Image Generation

Generate and edit images with Gemini's native image models. This is the primary
way to make illustrations, blog headers, posters, infographics and other visual
content.

### Quick Start

```python
import sys
sys.path.append('${CLAUDE_SKILL_DIR}/scripts')
from gemini_client import generate_image

# Returns {"path", "paths", "caption", "interaction_id"} or None
result = generate_image("A watercolor painting of a mountain lake at sunset",
                        aspect_ratio="16:9")
print(result["path"])  # the file written. Its extension follows the returned type, so
                       # without mime_type="image/png" a ".png" output_path is saved as ".jpg"
```

### Function Signature

```python
generate_image(
    prompt: str,                        # what to draw, or what to change
    output_path: str = None,            # auto-generated if omitted; extra outputs saved as <stem>_1, _2 ...
    model: str = "nano-banana-3",       # default; see Model Selection
    temperature: float = None,          # nano-banana-2, 2-lite and pro only
    *,
    images: list[str] = None,           # input images, referred to as "Image 1", "Image 2" ... (up to 14)
    aspect_ratio: str = None,           # 1:1 2:3 3:2 3:4 4:3 4:5 5:4 9:16 16:9 21:9 1:4 4:1 1:8 8:1
    image_size: str = None,             # "1K" (default) "2K" "4K" "8K", uppercase K
    background: str = None,             # "auto" | "opaque" | "transparent" (forces PNG)
    mime_type: str = None,              # "image/png" | "image/jpeg" (default JPEG unless transparent)
    thinking_level: str = None,         # "minimal" | "medium" (default) | "high"
    task: str = None,                   # "svg_layering" | "upscale" (1-14 images, no prompt text, no aspect_ratio)
    previous_interaction_id: str = None,  # continue a multi-turn edit
) -> dict | None
```

Google serves image models through two endpoints. Nano Banana 3 and 2.1 go
through the newer one, the Interactions API, which takes input images and every
keyword argument above except `temperature`. nano-banana-2, nano-banana-2-lite
and nano-banana-pro go through generateContent, which here takes a text prompt
only; passing them an editing argument raises `ValueError`. The client calls
v1beta, so 8K is available.

### Model Selection

| Alias | Model | Use for | Cost/image |
|-------|-------|---------|------------|
| `"nano-banana-3"` or `"image"` | gemini-nano-banana-3 (NB3) | Everything: generation, text in images, editing, transparency, layers (default) | $0.034 (1K) / $0.050 (2K) / $0.113 (4K) / $0.340 (8K) |
| `"nano-banana-2.1"` | gemini-nano-banana-2.1 | Matching images made with this model before | $0.034 (1K) |
| `"nano-banana-2-lite"` | gemini-3.1-flash-lite-image | Lowest latency; text prompt only through this client | $0.034 (1K) |
| `"nano-banana-2"` | gemini-3.1-flash-image | Matching images made with this model before | $0.067 (1K) |
| `"image-pro"` or `"nano-banana-pro"` | gemini-3-pro-image | Matching images made with this model before. Costs 4x NB3; no side-by-side test against NB3 exists yet | $0.134 (1K/2K) |

NB3 was released on 2026-12-08. Test images and measurements for each feature
below: oaustegard/experiments, `nano-banana-3/`.

### Editing

Pass the image in `images` and say what changes and what stays:

```python
generate_image(
    "Change only the departure time on the sign from 07:42 to 08:15 and recolor "
    "the enamel to deep oxblood (#5A1A1A). Keep the lettering, the raven, the "
    "bricks, the lighting and the framing exactly the same.",
    images=["sign.jpg"], mime_type="image/png")
```

- **Multi-turn**: pass the previous result's `interaction_id` as
  `previous_interaction_id`, without re-sending the image. Each turn keeps the
  earlier edits.
- **Pointing at an object**: name it, or send the clean original as Image 1 and
  a copy with a bold red box or arrow drawn on it as Image 2, then refer to "the
  object marked in Image 2" and edit Image 1.
- **Several references**: up to 10 object images and 4 character images.
  Number them in the prompt: "Put the jacket from Image 2 on the person in
  Image 1."

### Transparency, layers, SVG

```python
# Transparent asset. Describe the subject only; never write "white background"
# or "checkerboard".
generate_image("A die-cut sticker of a raven holding a fountain pen, isolated "
               "on a transparent background.", background="transparent",
               aspect_ratio="1:1")

# Layer decomposition: 3 to 6 full-canvas PNG layers. Layer 0 is the inpainted
# background (regenerated, so it drifts slightly); the rest keep position and
# scale. Name each layer. The layers come back in result["paths"], Layer 0 first.
generate_image("Decompose this image into 3 full-canvas layers: Layer 0 the "
               "brick wall with the sign and raven removed; Layer 1 the sign "
               "alone; Layer 2 the raven alone. Do not re-center, enlarge or crop.",
               images=["sign.jpg"], mime_type="image/png", thinking_level="high")

# SVG with live <text> elements over an embedded raster of the graphics,
# plus a PNG preview (result["paths"]). Single turn only.
generate_image("Convert this infographic into a layered SVG with editable text.",
               images=["poster.png"], task="svg_layering")
```

The SVG output loads its font from Google Fonts through `@import`; offline
viewers fall back to Helvetica or Arial.

### Prompt Patterns

Write the prompt as a description of the finished picture, in sentences:
subject, setting, light, camera or medium, composition, and the purpose of the
image. Nano Banana 3 follows long, specific prompts; the more it is told, the
less it invents.

- **Text in the image**: quote every string exactly, say where each goes and
  describe the type ("bold geometric sans-serif", "cream serif capitals").
  Number the items in a list. Use 2K or larger for small type: 1K blurs it.
  Long paragraphs and full pages render poorly; keep body copy to a sentence
  per element.
- **Infographics and posters**: give the layout ("five numbered boxes, left to
  right, connected by arrows") and the exact text, and the model lays it out.
  Charts whose numbers must be exact come from code: a picture of a chart is
  not data.
- **Edits**: "Change only X to Y. Keep everything else exactly the same." Name
  what must survive (faces, logos, text) and describe it.
- **Say what you want, not what you don't**: "an empty street at dawn" rather
  than "no cars".
- **Thinking**: the default (`medium`) handles most prompts; use `"high"` for
  dense layouts, many text elements and layer decomposition.
- **Style prefix + subject** keeps a house style consistent across images:

```python
style_prefix = (
    "Style: Risograph-inspired editorial illustration. Visible halftone dot "
    "texture and slight color misregistration. Limited ink palette: deep indigo, "
    "warm coral and sage green on off-white paper. Generous whitespace."
)
result = generate_image(f"{style_prefix}\n\nSubject: A raven perched on a stack "
                        "of books, observing a network graph.",
                        aspect_ratio="16:9", image_size="2K")
```

Known weaknesses (Google's model card): left/right confusion, character
likeness across edits is not always exact, and doodle or mask edits can leave
traces of the marks.

## Speech Generation (TTS)

Gemini 3.8 Flash TTS and Flash-Lite TTS went GA on 2026-09-23. Output is WAV,
24 kHz mono 16-bit, SynthID-watermarked.

```python
from gemini_client import generate_speech, design_voice, list_voices

r = generate_speech("Odin kept two ravens. <short pause> Huginn was thought.",
                    output_path="/tmp/line.wav", voice="Algenib",
                    style="quiet and dry, unhurried")
# {'path': '/tmp/line.wav', 'seconds': 4.2, 'audio_tokens': 135} or None

v = design_voice("A low, dry, quietly amused male voice with a faint rasp. "
                 "Soft southern British accent.", "narrator", gender="male",
                 language_code="en-GB")      # {'id': 'voice_...', 'sample_path': ...}
generate_speech("...", voice=v["id"])

lows = list_voices(gender="male", pitch="low")   # library of 2,089 prebuilt voices
```

- **Voices:** 30 studio voices (`Charon`, `Kore`, `Algenib` "gravelly",
  `Enceladus` "breathy", ...) plus 2,059 persona voices with ids like
  `en-gb-storyteller-4`. `list_voices()` returns accent, pitch, gender and a
  description for each; the `accent` filter needs the exact string ("Winchester
  English"), so filter accents on the returned field.
- **Style:** pass `style=` (a `speech_metadata` annotation). Do not prefix the
  text with "Style: ..." — the 3.8 models read the prefix aloud, and
  `systemInstruction` is rejected. Inline events go in the text: `<laugh>`,
  `<sigh>`, `<breath>`, `<short pause>`; CAPITALS stress a word.
- **Designed voices** are stored (1-year expiry, 200 per project). The
  description sets baseline delivery too: "thoughtful pauses" in it produced
  1–1.8 s mid-line pauses that no per-line style removed.
- **The model can change words.** Seen in a 29-line narration: "Hmm, I get
  things wrong", "tell them" for "tell him". Anything with subtitles or a
  fixed script needs an ASR check (faster-whisper `medium.en`) and a retake.
- **Cost:** about 32 audio tokens per second of speech, $9/M through
  2026-12-31 on 3.8 Flash TTS ($6/M Lite), so a minute is about $0.02.
- Voice replication (cloning from a 30 s sample plus a recorded consent clip) is
  not wired in, and is unavailable in the EEA, UK, Switzerland, India, Illinois
  and Texas.

## Basic Text Usage

```python
import sys
sys.path.append('${CLAUDE_SKILL_DIR}/scripts')
from gemini_client import invoke_gemini

response = invoke_gemini(
    prompt="Explain quantum computing in 3 bullet points",
    model="flash",  # gemini-4-hydrogen (default)
)
print(response)
```

## Structured Output

Use Pydantic models for guaranteed JSON Schema compliance:

```python
from gemini_client import invoke_with_structured_output
from pydantic import BaseModel, Field

class BookAnalysis(BaseModel):
    title: str
    genre: str = Field(description="Primary genre")
    key_themes: list[str] = Field(max_length=5)
    rating: int = Field(ge=1, le=5)

result = invoke_with_structured_output(
    prompt="Analyze the book '1984' by George Orwell",
    pydantic_model=BookAnalysis
)
print(result.title)  # "1984"
```

**Nested models are supported.** Gemini's `responseSchema` rejects `$ref`/`$defs`,
which pydantic emits for every nested model, so the client inlines them before
sending:

```python
class Finding(BaseModel):
    claim: str
    confidence: Literal["high", "medium", "low"]
    note: str | None = None

class Analysis(BaseModel):
    findings: list[Finding]     # nested — inlined for you
    gaps: list[str]
```

**Budget output generously.** Thinking tokens count against `max_output_tokens`
(default 32768). Too low and the JSON truncates mid-object, which surfaces as a
pydantic parse error rather than a length error — the client now detects
`finishReason=MAX_TOKENS` and says so explicitly.

## Parallel Invocation

```python
from gemini_client import invoke_parallel

results = invoke_parallel(
    prompts=["Summarize Hamlet", "Summarize Macbeth", "Summarize Othello"],
    model="lite",  # gemini-3.5-flash-lite — cheap/fast tier for batch
)
```

## Available Models

The current generation is **Gemini 4** (Argon 2026-10-13, Carbon 2026-11-10,
Hydrogen 2026-11-12, Neon 2026-11-18). **gemini-4-hydrogen** is the default and
the `flash` alias, following Google's routing guide (ai.google.dev/gemini-api/docs/choosing-a-model): Hydrogen for everyday
work, Neon for harder high-frequency work, Carbon for the hardest problems,
3.5 Flash-Lite for bulk text.

No Gemini 4 model is called "Pro", and this skill does not use the old
`gemini-3.1-pro-preview`: it costs several times as much as Hydrogen for less
benefit on coding and agentic tasks. The `pro` alias therefore resolves to
Hydrogen, and "maximum reasoning" means `thinking_level='xhigh'` on Hydrogen. Neon and Carbon are not the default because they cost more (output price:
Neon 2x Hydrogen; Carbon 1.3x, rising to 2.7x on 2026-12-01). Ask for them by
name when a task needs the extra reasoning.

Older model IDs and aliases (listed in [references/models.md](references/models.md))
are rewritten to a current model, with a note on stderr.

### Text / Reasoning Models

| Model | Alias | Input/1M | Output/1M | Thinking levels (default) | Notes |
|-------|-------|----------|-----------|---------------------------|-------|
| gemini-4-hydrogen | `flash`, `pro`, `hydrogen` | $1.50 | $7.50 | low, medium, high (default), xhigh | **Default.** Released 2026-11-12. Fast, has a free tier. Google reports >5x fewer fabricated claims than 3.8 Flash. |
| gemini-4-neon | `neon` | $3.00 | $15.00 | low, medium, high (default), xhigh | Released 2026-11-18. Between Hydrogen and Carbon: deeper reasoning than Hydrogen, faster than Carbon. Paid tier only. |
| gemini-4-carbon | `carbon` | $2.00 → $4.00 | $10.00 → $20.00 | low, medium (default), high | Released 2026-11-10. Strongest reasoning; for hard debugging, architecture, proofs, security. Price doubles on 2026-12-01. Rejects `xhigh`. |
| gemini-4-argon | `argon` | $2.00 → $4.00 | $10.00 → $20.00 | low, medium, high | Released 2026-10-13. Reasoning close to Carbon with fewer tokens per turn, same price. Rejects `xhigh`. |
| gemini-3.8-flash | `flash-3.8` | $0.75 → $1.50 | $3.75 → $7.50 | low, medium (default), high | Previous-generation Flash, for callers that need to stay on it. Nothing falls back to it automatically. Intro price runs through 2026-12-31. |
| gemini-3.5-flash-lite | `lite` | $0.30 | $2.50 | minimal (default), low, medium, high | **Bulk tier.** Lowest-cost general model; only text model here that accepts `minimal`. |

All Gemini 4 models: 1M unified context, 64K default output (up to 1M with long
decode), implicit caching only. `→` marks Carbon/Argon's introductory price
through 2026-11-30 and 3.8 Flash's through 2026-12-31. Output prices include
thinking tokens. Google's Batch API is half of standard price and long decode
extends output to 1M tokens; this client exposes neither.

### Image Models

| Model | Alias | Input/1M | Per Image |
|-------|-------|----------|-----------|
| gemini-nano-banana-3 | `image`, `nano-banana-3` | $1.50 (text/image input) | $0.034 (1K) / $0.050 (2K) / $0.113 (4K) / $0.340 (8K) |
| gemini-nano-banana-2.1 | `nano-banana-2.1` | $1.50 (text/image input) | $0.034 (1K) / $0.050 (2K) / $0.113 (4K) |
| gemini-3.1-flash-image | `nano-banana-2` | $0.50 | $0.067 (1K) |
| gemini-3.1-flash-lite-image | `nano-banana-2-lite` | $0.25 | $0.034 (1K) |
| gemini-3-pro-image | `image-pro`, `nano-banana-pro` | $2.00 | $0.134 (1K/2K) |

"Input/1M" is the price of the prompt and any reference images. The per-image
price is set by image output tokens ($30/M on the 3, 2.1 and Lite models), so a
model with a higher input price can still cost less per image. Both tables
describe the same models; the first is for choosing, this one for pricing.

### Speech Models

| Model | Alias | Input/1M | Output/1M (audio) | Notes |
|-------|-------|----------|-------------------|-------|
| gemini-3.8-flash-tts | `tts` | $0.50 → $1.00 | $9.00 → $18.00 | GA 2026-09-23. Expressive, 130 languages, 2 speakers. Use `generate_speech()`, not `invoke_gemini()`. |
| gemini-3.8-flash-lite-tts | `tts-lite` | $0.50 → $1.00 | $6.00 → $12.00 | GA 2026-09-23. Bulk / read-aloud, 101 languages. Replaces gemini-3.1-flash-tts-preview ($1 / $20). |

Speech aliases live in `SPEECH_ALIASES`, not `MODEL_ALIASES`, so a text call can
never resolve to an audio model.

See [references/models.md](references/models.md) for full details.

### Thinking Budget (Gemini 3.x and 4)

Gemini 3.x and 4 models reason before responding. Set it with the string
`thinking_level` ∈ {`minimal`, `low`, `medium`, `high`, `xhigh`} (integer
`thinking_budget` is not supported). Defaults: `high` on Hydrogen and Neon, `medium` on
Carbon, Argon and 3.8 Flash, `minimal` on 3.5 Flash-Lite. A model that thinks
by default will silently spend output tokens on reasoning (symptom: empty
response with `finishReason=MAX_TOKENS`), so budget `max_output_tokens`
generously or lower the level.

**Only `lite` accepts `minimal`.** Every Gemini 4 model and 3.8 Flash return
HTTP 400 (`Thinking level MINIMAL is not supported for this model`), so `low` is
their floor. **Carbon and Argon also reject `xhigh`.** The client downgrades
`minimal` to `low` and `xhigh` to `high` on those models and prints a note to
stderr, so a request never fails on this (verified live 2026-11-20). For a true
no-thinking pass, use `lite`.

```python
response = invoke_gemini(
    prompt="Transcribe this image.",
    model="lite",              # only lite takes 'minimal'
    image_path="/tmp/screenshot.png",
    max_output_tokens=4000,
    thinking_level="minimal",  # don't burn output budget on reasoning
)
```

## Error Handling

```python
response = invoke_gemini(prompt="...", model="flash")
if response is None:
    print("API call failed — check credentials")

result = generate_image("...")
if result is None:
    print("Image generation failed — check credentials or try again")
```

Common issues: Missing API key → see Setup. Rate limit → auto-retries with backoff. Network error → returns None.

## Advanced Features

### Custom Generation Config

```python
response = invoke_gemini(
    prompt="Write a haiku",
    model="flash",                  # gemini-4-hydrogen
    temperature=0.9,
    max_output_tokens=200,
    top_p=0.95,
    thinking_level="low",           # Hydrogen thinks at "high" by default; "low" keeps the 200-token budget for the answer
)
```

### Multi-modal Input

```python
from pydantic import BaseModel
from gemini_client import invoke_with_structured_output

class ImageDescription(BaseModel):
    objects: list[str]
    scene: str
    colors: list[str]

result = invoke_with_structured_output(
    prompt="Describe this image",
    pydantic_model=ImageDescription,
    image_path="/mnt/user-data/uploads/photo.jpg"
)
```

See [references/advanced.md](references/advanced.md) for more patterns.

## Troubleshooting

**"No credentials configured":** Create `/mnt/project/proxy.env` with CF credentials, or add `GOOGLE_API_KEY.txt`.

**CF Gateway 401/403:** Verify `CF_API_TOKEN` has AI Gateway permissions. If not using BYOK, add `GOOGLE_API_KEY` to `proxy.env`.

**Import errors:** `uv pip install requests pydantic`

**Image generation returns None:** Check credentials. A malformed request on NB3 or 2.1 raises an error carrying Google's HTTP 400 body, which names the bad field; `None` means the request succeeded but no image came back, or the network failed. Check for content policy blocks in error output.
