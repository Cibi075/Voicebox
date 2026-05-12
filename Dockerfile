# ============================================================
# Voicebox — Local TTS Server with Web UI (CPU)
# 3-stage build: Frontend → Python deps → Runtime
# ============================================================

# === Stage 1: Build frontend ===
FROM harbor.int.taqniat.ae/oven/bun:1 AS frontend

WORKDIR /build

# Copy workspace config and frontend source
COPY package.json bun.lock CHANGELOG.md ./
COPY app/ ./app/
COPY web/ ./web/

# Strip workspaces not needed for web build (drop tauri + landing).
# Uses bun for proper JSON parsing — avoids sed/CRLF + trailing-comma fragility.
RUN bun -e 'const fs=require("fs");const o=JSON.parse(fs.readFileSync("package.json","utf8"));o.workspaces=o.workspaces.filter(w=>!["tauri","landing"].includes(w));fs.writeFileSync("package.json",JSON.stringify(o,null,2)+"\n")'
RUN bun install --no-save
# bun install normalizes package.json into JSONC (with trailing commas — see bun.lock
# format). esbuild's JSON parser is strict, so strip trailing commas via pure text
# regex (no JSON round-trip — Bun's JSON.stringify itself may emit JSONC).
RUN bun -e 'const fs=require("fs");const c=fs.readFileSync("package.json","utf8").replace(/,(\s*[\]}])/g,"$1");fs.writeFileSync("package.json",c)'
# Diagnostic: print the file state vite is about to read.
RUN echo "===== package.json BEFORE vite build =====" && cat package.json && echo "===== END package.json ====="
# Build frontend (skip tsc — upstream has pre-existing type errors)
RUN cd web && bunx --bun vite build


# === Stage 2: Build Python dependencies ===
FROM harbor.int.taqniat.ae/library/python:3.11 AS backend-builder

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --upgrade pip

COPY backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
RUN pip install --no-cache-dir --prefix=/install --no-deps chatterbox-tts
RUN pip install --no-cache-dir --prefix=/install --no-deps hume-tada
RUN pip install --no-cache-dir --prefix=/install \
    git+https://github.com/QwenLM/Qwen3-TTS.git


# === Stage 3: Runtime ===
FROM harbor.int.taqniat.ae/library/python:3.11

# Create non-root user for security
RUN groupadd -r voicebox && \
    useradd -r -g voicebox -m -s /bin/bash voicebox

WORKDIR /app

# Install only runtime system dependencies
# gosu lets the entrypoint drop privileges from root → voicebox after fixing
# ownership of mounted cache volumes (named volumes preserve root ownership
# across rebuilds, so an in-Dockerfile chown isn't enough on its own).
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    gosu \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from builder stage
COPY --from=backend-builder /install /usr/local

# Copy backend application code
COPY --chown=voicebox:voicebox backend/ /app/backend/

# Copy built frontend from frontend stage
COPY --from=frontend --chown=voicebox:voicebox /build/web/dist /app/frontend/

# Create data directories owned by non-root user
RUN mkdir -p /app/data/generations /app/data/profiles /app/data/cache \
    && chown -R voicebox:voicebox /app/data

# Pre-create cache dirs so named volumes inherit voicebox ownership on first mount
RUN mkdir -p /home/voicebox/.cache/huggingface/hub /home/voicebox/.cache/torch \
    && chown -R voicebox:voicebox /home/voicebox/.cache

# Stay root so the inline entrypoint can chown mounted cache volumes at runtime
# (named Docker volumes preserve their original ownership across rebuilds, so
# pre-chown in the image is not enough). gosu then drops to the voicebox user
# before launching uvicorn, with proper PID-1 signal handling.

# Expose the API port
EXPOSE 17493

# Health check — auto-restart if the server hangs
HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=60s \
    CMD curl -f http://localhost:17493/health || exit 1

# Start the FastAPI server. ENTRYPOINT chowns mounted volumes only the first
# time (sentinel file in the volume itself), then drops to voicebox via gosu.
# Subsequent restarts skip the chown — a microsecond stat() instead of a
# multi-GB recursive walk over the HuggingFace cache.
ENTRYPOINT ["bash", "-c", "[ -e /home/voicebox/.cache/.perms_ok ] || { chown -R voicebox:voicebox /home/voicebox/.cache /app/data && touch /home/voicebox/.cache/.perms_ok; }; exec gosu voicebox \"$0\" \"$@\""]
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "17493"]
