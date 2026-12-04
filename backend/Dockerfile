FROM python:3.13-slim-trixie AS engine
ARG TARGETARCH
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && \
    case "${TARGETARCH:-$(dpkg --print-architecture)}" in amd64) arch=x86-64; sha=9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f;; arm64) arch=arm64; sha=fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01;; *) exit 1;; esac && \
    curl -fsSL "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-$arch-universal.tar.gz" -o sf.tgz && echo "$sha  sf.tgz" | sha256sum -c - && tar xzf sf.tgz && cp "stockfish/stockfish-linux-$arch-universal" /build/engine
FROM python:3.13-slim-trixie
ARG CHESSVISION_SOURCE
LABEL org.opencontainers.image.source="${CHESSVISION_SOURCE}"
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 DATA_DIR=/data
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home studio && install -d -o studio /data
COPY --from=engine /build/engine /usr/local/bin/stockfish
COPY --from=engine /build/stockfish/Copying.txt /usr/share/doc/stockfish/COPYING
COPY chessvision ./chessvision
COPY backend ./backend
USER studio
CMD ["uvicorn","backend.app:app","--host","0.0.0.0","--port","8000","--no-proxy-headers","--limit-concurrency","48"]
