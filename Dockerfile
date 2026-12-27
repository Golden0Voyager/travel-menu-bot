FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# 安装 uv
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /usr/local/bin/

# 先复制依赖清单，利用层缓存
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

# 再复制源码、子包与运行时资源
COPY *.py ./
COPY auth/ ./auth/
COPY models/ ./models/
COPY routers/ ./routers/
COPY services/ ./services/
COPY data/ ./data/
COPY web/ ./web/

# 把 .venv 的 bin 放进 PATH
ENV PATH="/app/.venv/bin:${PATH}"

EXPOSE 8000

# 默认命令启动 API（使用 FastAPI BackgroundTasks 处理图片异步任务，无需独立 worker）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
