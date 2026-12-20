FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/dim
WORKDIR /opt/dim
ADD --checksum=sha256:398cffd1442b5db8d06b50d51723d5b5368a51444aac440b302e3f451e79d548 https://codeload.github.com/dimpart/station-py/tar.gz/6595256b572f3ef5adfb5b72ebe96704a8ba7ff1 /tmp/station.tgz
RUN tar xzf /tmp/station.tgz --strip-components=1 && rm /tmp/station.tgz
RUN pip install --no-cache-dir -r requirements.txt && pip check
COPY health.py .
USER 10001:10001
CMD ["python", "station/start.py", "--config=/etc/dim/config.ini"]
