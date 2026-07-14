FROM mcr.microsoft.com/playwright/python:v1.48.0-jammy
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir ".[api,pdf,llm]"
ENV CE_HOST=0.0.0.0 CE_PORT=8000
RUN mkdir -p /workspaces
EXPOSE 8000
CMD ["ce-serve"]
