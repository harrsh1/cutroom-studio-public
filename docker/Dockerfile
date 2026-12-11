FROM node:22-bookworm-slim AS web
WORKDIR /opt/cutroom/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM debian:bookworm-slim AS local-engines
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git ninja-build ca-certificates libssl-dev
RUN git clone --depth 1 -b b13145 https://github.com/ggml-org/llama.cpp /src/llama \
    && cmake -S /src/llama -B /build/llama -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_BUILD_TESTS=OFF \
    && cmake --build /build/llama --target llama-server -j2
RUN git clone --depth 1 -b master-1218-1f84309 --recurse-submodules --shallow-submodules https://github.com/leejet/stable-diffusion.cpp /src/sd \
    && cmake -S /src/sd -B /build/sd -G Ninja -DCMAKE_BUILD_TYPE=Release -DSD_OPENSSL=OFF -DSD_WEBP=OFF -DSD_WEBM=OFF -DGGML_NATIVE=OFF \
    && cmake --build /build/sd --target sd-cli -j2

FROM python:3.11-slim-bookworm AS studio
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CHROME_BINARY=/usr/bin/chromium
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg chromium fonts-dejavu-core ca-certificates tini \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 studio
COPY --from=web /usr/local/bin/node /usr/local/bin/node
WORKDIR /opt/cutroom
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt
COPY --from=web --chown=studio:studio /opt/cutroom/frontend ./frontend
COPY backend ./backend
COPY video_engine ./video_engine
COPY migrations ./migrations
COPY alembic.ini .
USER studio
ENTRYPOINT ["/usr/bin/tini","--"]
CMD ["uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8080","--no-access-log"]

FROM studio AS free-studio
USER root
COPY --from=local-engines /build/llama/bin/llama-server /usr/local/bin/llama-server
COPY --from=local-engines /build/sd/bin/sd-cli /usr/local/bin/sd-cli
COPY requirements-local.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libsndfile1 espeak-ng \
    && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements-local.txt -c constraints.txt
USER studio
