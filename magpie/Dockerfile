FROM python:3.11-slim-bookworm AS source
ADD --checksum=sha256:8f7c8baaef684181847c4f81d76b217eef6432bc507fdd961577c42b99480404 https://codeload.github.com/moky/magpie/tar.gz/111478471f43872b0693fc0413831adb6513269e /tmp/magpie.tgz
WORKDIR /src
RUN tar xzf /tmp/magpie.tgz --strip-components=1

FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=source /src/sdk-py/magpie_bridge ./magpie_bridge
COPY --from=source /src/LICENSE .
COPY bridge.ini probe.py ./
USER 10002:10002
CMD ["python", "-m", "magpie_bridge.bridge.run", "--config", "/app/bridge.ini"]
