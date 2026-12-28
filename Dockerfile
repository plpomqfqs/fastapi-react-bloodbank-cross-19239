FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY workspace/frontend/package.json workspace/frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY workspace/frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY workspace/backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY workspace/backend/ ./backend/
COPY --from=frontend /build/dist ./frontend/dist
EXPOSE 8000
CMD ["uvicorn", "main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
