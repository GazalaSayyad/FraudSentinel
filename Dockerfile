# Dockerfile (backend — Python FastMCP server)
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all application modules
COPY mcp_elastic_server/ ./mcp_elastic_server/
COPY shared/             ./shared/
COPY analyst_chat/       ./analyst_chat/
COPY agents/             ./agents/
COPY orchestrator/       ./orchestrator/
COPY a2a/                ./a2a/

# Cloud Run injects PORT env var — bind to it
CMD uvicorn mcp_elastic_server.server:app --host 0.0.0.0 --port $PORT --log-level info