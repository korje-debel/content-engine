# noble (Ubuntu 24.04) ships Python 3.12; jammy tags ship 3.10, below our >=3.11 floor.
FROM mcr.microsoft.com/playwright/python:v1.55.0-noble
WORKDIR /app
COPY . /app
# Install browsers for the exact playwright version pip resolves — the ones
# baked into the base image can belong to an older revision.
RUN pip install --no-cache-dir ".[api,pdf,llm]" && playwright install chromium
ENV CE_HOST=0.0.0.0 CE_PORT=8000
RUN mkdir -p /workspaces
EXPOSE 8000
CMD ["ce-serve"]
