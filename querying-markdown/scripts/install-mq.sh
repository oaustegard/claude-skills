#!/usr/bin/env bash
# Idempotent installer for `mq`, the jq-for-Markdown CLI (https://github.com/harehare/mq).
# Fetches the static x86_64-linux binary into /usr/local/bin. Safe to re-run — exits
# early if mq is already on PATH. No build step; mq is a single self-contained binary.
set -euo pipefail

MQ_VERSION="${MQ_VERSION:-v0.5.31}"
DEST="${MQ_DEST:-/usr/local/bin/mq}"
ASSET="mq-x86_64-unknown-linux-gnu"

if command -v mq >/dev/null 2>&1; then
  echo "mq already installed: $(mq --version 2>/dev/null) ($(command -v mq))"
  exit 0
fi

echo "Installing mq ${MQ_VERSION} -> ${DEST}"
tmp="$(mktemp)"

# gh carries GH_TOKEN auth, sidestepping shared-container-IP rate limits. When gh
# is absent or its download fails (no login, API rate limit), use the plain URL.
if ! { command -v gh >/dev/null 2>&1 &&
       gh release download "${MQ_VERSION}" --repo harehare/mq \
          --pattern "${ASSET}" --output "${tmp}" --clobber; }; then
  curl -fsSL "https://github.com/harehare/mq/releases/download/${MQ_VERSION}/${ASSET}" -o "${tmp}"
fi

chmod +x "${tmp}"
# /usr/local/bin is typically root-owned; fall back to sudo if a plain mv is denied.
mv "${tmp}" "${DEST}" 2>/dev/null || sudo mv "${tmp}" "${DEST}"

# Run the file just written: MQ_DEST may be outside PATH.
[[ "${DEST}" == */* ]] || DEST="./${DEST}"
echo "Installed: $("${DEST}" --version)"
if ! command -v mq >/dev/null 2>&1; then
  echo "note: mq is not on PATH; call it as ${DEST}"
fi
