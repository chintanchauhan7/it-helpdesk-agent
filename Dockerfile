# Interactive CLI agent. Run with:
#   docker build -t it-helpdesk-agent .
#   docker run -it --rm -e ANTHROPIC_API_KEY=sk-ant-... it-helpdesk-agent
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HELPDESK_AUDIT_LOG=/app/logs/audit.log

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY helpdesk/ helpdesk/
COPY tests/ tests/
COPY main.py .

# Run as a non-root user; the audit log is the only thing it writes.
RUN useradd --create-home --uid 10001 agent \
    && mkdir -p /app/logs \
    && chown agent:agent /app/logs
USER agent

CMD ["python", "main.py"]
