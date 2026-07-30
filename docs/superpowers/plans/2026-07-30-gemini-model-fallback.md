# Gemini Model Fallback Chain Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a configurable Gemini fallback chain to both image-analysis entry points on `feat/synchronous-backgroundtasks`.

**Architecture:** `config.py` owns parsing and normalization of the ordered model chain. A single private async executor in `ai_engine.py` classifies failures, tries retryable failures on the next model, and immediately re-raises caller/configuration failures; both analysis entry points delegate to it.

**Tech Stack:** Python 3.12, Pydantic Settings, `google-genai` async `generateContent`, HTTPX timeout exceptions, FastAPI, pytest/pytest-asyncio.

## Global Constraints

- Default order is exactly `gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-3-flash-preview`, `gemini-3.5-flash-lite`.
- Only `404`, `429`, `500`, `502`, `503`, `504`, and timeout failures may advance the chain.
- `400`, `401`, `403`, `API_KEY_INVALID`, safety refusals, and unknown exceptions must stop immediately.
- Attempt each model at most once per business request; do not add backoff, cross-request state, or a circuit breaker.
- Remove `temperature`, `top_p`, and `top_k` from requests for Gemini 3.6/3.5 compatibility.
- Preserve prompts, response schemas, friendly user-facing error messages, quotas, and API-key secrecy.
- Official model and migration reference: `https://ai.google.dev/gemini-api/docs/latest-model`.

---

## File Map

- Modify `config.py`: define defaults and expose the normalized effective model chain.
- Modify `ai_engine.py`: classify failures, execute the chain, and route both image-analysis calls through it.
- Modify `main.py`: expose effective primary model and ordered chain from `/healthz`.
- Modify `.env.example`: document `GEMINI_MODEL_CHAIN`.
- Modify `render.yaml`: configure the exact production-default chain.
- Modify `verify_bot.py`: add configuration, fallback, integration, and health regression tests.

### Task 1: Model-chain configuration and health visibility

**Files:**
- Modify: `config.py:1-50`
- Modify: `.env.example:1-20`
- Modify: `render.yaml:8-22`
- Modify: `main.py:536-538`
- Test: `verify_bot.py`

**Interfaces:**
- Produces: `DEFAULT_GEMINI_MODEL_CHAIN: tuple[str, ...]`
- Produces: `Settings.gemini_models -> tuple[str, ...]`
- Produces: `GET /healthz -> {"status": "ok", "model": str, "model_chain": list[str]}`

- [ ] **Step 1: Write failing configuration tests**

Add imports and tests to `verify_bot.py`:

```python
from config import DEFAULT_GEMINI_MODEL_CHAIN, Settings, settings


def _settings_for_test(**kwargs):
    return Settings(
        gemini_api_key="test",
        twilio_account_sid="AC" + "0" * 32,
        twilio_auth_token="test",
        twilio_number="whatsapp:+14155238886",
        **kwargs,
    )


def test_default_gemini_model_chain_is_quality_ordered():
    cfg = _settings_for_test()
    assert cfg.gemini_models == DEFAULT_GEMINI_MODEL_CHAIN
    assert cfg.gemini_models == (
        "gemini-3.6-flash",
        "gemini-3.5-flash",
        "gemini-3-flash-preview",
        "gemini-3.5-flash-lite",
    )


def test_gemini_model_chain_strips_blanks_and_deduplicates():
    cfg = _settings_for_test(
        gemini_model_chain=" gemini-a,gemini-b,,gemini-a, gemini-c "
    )
    assert cfg.gemini_models == ("gemini-a", "gemini-b", "gemini-c")


def test_empty_gemini_model_chain_falls_back_to_default():
    cfg = _settings_for_test(gemini_model_chain=" , ")
    assert cfg.gemini_models == DEFAULT_GEMINI_MODEL_CHAIN
```

- [ ] **Step 2: Run configuration tests and verify RED**

Run:

```bash
.venv/bin/pytest verify_bot.py \
  -k "default_gemini_model_chain or gemini_model_chain_strips or empty_gemini_model_chain" -v
```

Expected: collection/import failure because `DEFAULT_GEMINI_MODEL_CHAIN` and `gemini_models` do not exist.

- [ ] **Step 3: Implement normalized configuration**

Add to `config.py`:

```python
DEFAULT_GEMINI_MODEL_CHAIN = (
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.5-flash-lite",
)


class Settings(BaseSettings):
    # Existing fields remain unchanged.
    gemini_model: str = Field(
        "gemini-3-flash-preview",
        description="兼容旧部署；实际请求使用 GEMINI_MODEL_CHAIN",
    )
    gemini_model_chain: str = Field(
        ",".join(DEFAULT_GEMINI_MODEL_CHAIN),
        description="按优先级排列的 Gemini 模型 ID，逗号分隔",
    )

    @property
    def gemini_models(self) -> tuple[str, ...]:
        seen: set[str] = set()
        models: list[str] = []
        for raw_model in self.gemini_model_chain.split(","):
            model = raw_model.strip()
            if model and model not in seen:
                seen.add(model)
                models.append(model)
        return tuple(models) or DEFAULT_GEMINI_MODEL_CHAIN
```

- [ ] **Step 4: Run configuration tests and verify GREEN**

Run the Step 2 command.

Expected: all three selected tests pass.

- [ ] **Step 5: Write failing health test**

Add:

```python
def test_healthz_exposes_effective_gemini_model_chain(client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(
        settings,
        "gemini_model_chain",
        "gemini-primary, gemini-fallback",
    )
    response = c.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "model": "gemini-primary",
        "model_chain": ["gemini-primary", "gemini-fallback"],
    }
```

- [ ] **Step 6: Run health test and verify RED**

Run:

```bash
.venv/bin/pytest verify_bot.py::test_healthz_exposes_effective_gemini_model_chain -v
```

Expected: FAIL because `/healthz` still returns only the legacy `model`.

- [ ] **Step 7: Update health response and deployment configuration**

Change `main.py`:

```python
@app.get("/healthz")
async def healthz() -> dict:
    return {
        "status": "ok",
        "model": settings.gemini_models[0],
        "model_chain": list(settings.gemini_models),
    }
```

Add to `.env.example`:

```dotenv
# 按顺序自动降级；GEMINI_MODEL 仅为旧部署兼容字段
GEMINI_MODEL_CHAIN=gemini-3.6-flash,gemini-3.5-flash,gemini-3-flash-preview,gemini-3.5-flash-lite
```

Add beside `GEMINI_MODEL` in `render.yaml`:

```yaml
      - key: GEMINI_MODEL_CHAIN
        value: gemini-3.6-flash,gemini-3.5-flash,gemini-3-flash-preview,gemini-3.5-flash-lite
```

- [ ] **Step 8: Run Task 1 tests**

Run:

```bash
.venv/bin/pytest verify_bot.py \
  -k "gemini_model_chain or healthz_exposes_effective" -v
```

Expected: all selected tests pass.

- [ ] **Step 9: Commit Task 1**

```bash
git add config.py main.py .env.example render.yaml verify_bot.py
git commit -m "feat: configure Gemini model fallback chain"
```

### Task 2: Failure classifier and fallback executor

**Files:**
- Modify: `ai_engine.py`
- Test: `verify_bot.py`

**Interfaces:**
- Consumes: `settings.gemini_models -> tuple[str, ...]`
- Produces: `_is_retryable_gemini_error(exc: Exception) -> bool`
- Produces: `_generate_content_with_fallback(*, contents: list, config: types.GenerateContentConfig) -> object`

- [ ] **Step 1: Write failing ordered-fallback tests**

Add:

```python
@pytest.mark.asyncio
async def test_generate_content_falls_back_in_configured_order(monkeypatch):
    import ai_engine
    from google.genai import errors as genai_errors

    monkeypatch.setattr(
        settings,
        "gemini_model_chain",
        "gemini-3.6-flash,gemini-3.5-flash,gemini-3-flash-preview",
    )
    attempts = []
    expected = MagicMock()

    async def fake_generate(*, model, contents, config):
        attempts.append(model)
        if model != "gemini-3-flash-preview":
            raise genai_errors.APIError(
                503, {"error": {"message": "temporarily unavailable"}}
            )
        return expected

    monkeypatch.setattr(
        ai_engine._client.aio.models, "generate_content", fake_generate
    )
    result = await ai_engine._generate_content_with_fallback(
        contents=["image"],
        config=MagicMock(),
    )
    assert result is expected
    assert attempts == [
        "gemini-3.6-flash",
        "gemini-3.5-flash",
        "gemini-3-flash-preview",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [404, 429, 500, 502, 503, 504])
async def test_generate_content_retries_supported_statuses(monkeypatch, status):
    import ai_engine
    from google.genai import errors as genai_errors

    monkeypatch.setattr(settings, "gemini_model_chain", "first,second")
    attempts = []
    expected = MagicMock()

    async def fake_generate(*, model, contents, config):
        attempts.append(model)
        if model == "first":
            raise genai_errors.APIError(status, {"error": {"message": "retry"}})
        return expected

    monkeypatch.setattr(
        ai_engine._client.aio.models, "generate_content", fake_generate
    )
    assert await ai_engine._generate_content_with_fallback(
        contents=[], config=MagicMock()
    ) is expected
    assert attempts == ["first", "second"]
```

- [ ] **Step 2: Run ordered-fallback tests and verify RED**

Run:

```bash
.venv/bin/pytest verify_bot.py \
  -k "generate_content_falls_back or generate_content_retries_supported" -v
```

Expected: FAIL because `_generate_content_with_fallback` does not exist.

- [ ] **Step 3: Implement minimal status-code fallback**

Add `import httpx` to `ai_engine.py`, then add:

```python
_RETRYABLE_GEMINI_STATUS_CODES = {404, 429, 500, 502, 503, 504}


def _is_retryable_gemini_error(exc: Exception) -> bool:
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return True
    return getattr(exc, "code", None) in _RETRYABLE_GEMINI_STATUS_CODES


async def _generate_content_with_fallback(
    *,
    contents: list,
    config: types.GenerateContentConfig,
):
    models = settings.gemini_models
    for attempt, model in enumerate(models):
        try:
            response = await _client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            if attempt:
                logger.info(
                    "gemini fallback succeeded model=%s failed_attempts=%d",
                    model,
                    attempt,
                )
            return response
        except Exception as exc:
            if not _is_retryable_gemini_error(exc):
                raise
            if attempt == len(models) - 1:
                raise
            logger.warning(
                "gemini model failed; trying fallback model=%s next_model=%s "
                "code=%s error_type=%s",
                model,
                models[attempt + 1],
                getattr(exc, "code", None),
                type(exc).__name__,
            )
    raise RuntimeError("Gemini model chain is empty")
```

- [ ] **Step 4: Run ordered-fallback tests and verify GREEN**

Run the Step 2 command.

Expected: all selected tests pass.

- [ ] **Step 5: Write failing stop/exhaustion/timeout tests**

Add:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 403])
async def test_generate_content_stops_on_non_retryable_status(
    monkeypatch, status
):
    import ai_engine
    from google.genai import errors as genai_errors

    monkeypatch.setattr(settings, "gemini_model_chain", "first,second")
    attempts = []

    async def fake_generate(*, model, contents, config):
        attempts.append(model)
        raise genai_errors.APIError(
            status, {"error": {"message": "caller error"}}
        )

    monkeypatch.setattr(
        ai_engine._client.aio.models, "generate_content", fake_generate
    )
    with pytest.raises(genai_errors.APIError) as caught:
        await ai_engine._generate_content_with_fallback(
            contents=[], config=MagicMock()
        )
    assert caught.value.code == status
    assert attempts == ["first"]


@pytest.mark.asyncio
async def test_generate_content_retries_timeout(monkeypatch):
    import ai_engine

    monkeypatch.setattr(settings, "gemini_model_chain", "first,second")
    attempts = []
    expected = MagicMock()

    async def fake_generate(*, model, contents, config):
        attempts.append(model)
        if model == "first":
            raise TimeoutError("timed out")
        return expected

    monkeypatch.setattr(
        ai_engine._client.aio.models, "generate_content", fake_generate
    )
    assert await ai_engine._generate_content_with_fallback(
        contents=[], config=MagicMock()
    ) is expected
    assert attempts == ["first", "second"]


@pytest.mark.asyncio
async def test_generate_content_raises_last_error_after_exhaustion(monkeypatch):
    import ai_engine
    from google.genai import errors as genai_errors

    monkeypatch.setattr(settings, "gemini_model_chain", "first,second")

    async def fake_generate(*, model, contents, config):
        status = 503 if model == "first" else 429
        raise genai_errors.APIError(
            status, {"error": {"message": model}}
        )

    monkeypatch.setattr(
        ai_engine._client.aio.models, "generate_content", fake_generate
    )
    with pytest.raises(genai_errors.APIError) as caught:
        await ai_engine._generate_content_with_fallback(
            contents=[], config=MagicMock()
        )
    assert caught.value.code == 429
```

- [ ] **Step 6: Run Task 2 tests**

Run:

```bash
.venv/bin/pytest verify_bot.py -k "generate_content_" -v
```

Expected: all fallback executor tests pass.

- [ ] **Step 7: Commit Task 2**

```bash
git add ai_engine.py verify_bot.py
git commit -m "feat: add Gemini fallback executor"
```

### Task 3: Route both image analyzers through the executor

**Files:**
- Modify: `ai_engine.py:339-352`
- Modify: `ai_engine.py:516-533`
- Test: `verify_bot.py`

**Interfaces:**
- Consumes: `_generate_content_with_fallback(contents=..., config=...)`
- Preserves: `analyze_menu_with_allergens(...) -> MenuReport | str`
- Preserves: `analyze_visual(...) -> VisualReport | str`

- [ ] **Step 1: Write failing integration tests**

Add:

```python
@pytest.mark.asyncio
async def test_analyze_menu_uses_fallback_executor_without_temperature(
    monkeypatch,
):
    import ai_engine

    fake_response = MagicMock(
        text='{"risk_summary":"ok","dishes":[],"top3_reasons":[]}',
        candidates=[],
    )
    fallback = AsyncMock(return_value=fake_response)
    monkeypatch.setattr(ai_engine, "_generate_content_with_fallback", fallback)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda value: value)

    result = await ai_engine.analyze_menu_with_allergens(
        image_bytes=b"image", allergens="", target_lang="zh"
    )
    assert isinstance(result, ai_engine.MenuReport)
    fallback.assert_awaited_once()
    config = fallback.await_args.kwargs["config"]
    assert config.temperature is None


@pytest.mark.asyncio
async def test_analyze_visual_uses_fallback_executor_without_temperature(
    monkeypatch,
):
    import ai_engine

    fake_response = MagicMock(
        text='{"image_type":"unknown","routing_note":"unknown"}',
        candidates=[],
    )
    fallback = AsyncMock(return_value=fake_response)
    monkeypatch.setattr(ai_engine, "_generate_content_with_fallback", fallback)
    monkeypatch.setattr(ai_engine, "_compress_image", lambda value: value)

    result = await ai_engine.analyze_visual(
        image_bytes=b"image", allergens="", target_lang="zh"
    )
    assert isinstance(result, ai_engine.VisualReport)
    fallback.assert_awaited_once()
    config = fallback.await_args.kwargs["config"]
    assert config.temperature is None
```

- [ ] **Step 2: Run integration tests and verify RED**

Run:

```bash
.venv/bin/pytest verify_bot.py \
  -k "uses_fallback_executor_without_temperature" -v
```

Expected: FAIL because both functions still call the SDK directly.

- [ ] **Step 3: Integrate menu analysis**

Replace the direct menu SDK call with:

```python
response = await _generate_content_with_fallback(
    contents=[
        "请分析这份菜单图片。",
        types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
    ],
    config=types.GenerateContentConfig(
        system_instruction=_build_system_prompt(
            allergens,
            target_lang,
            home_currency,
            exchange_rate,
            grounding_context,
        ),
        response_mime_type="application/json",
        response_schema=MenuReport,
    ),
)
```

- [ ] **Step 4: Integrate visual analysis**

Replace the direct visual SDK call with:

```python
response = await _generate_content_with_fallback(
    contents=[
        "请分析这张图片。",
        types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
    ],
    config=types.GenerateContentConfig(
        system_instruction=_build_visual_prompt(
            allergens,
            target_lang,
            home_currency,
            exchange_rate,
            grounding_context,
            destination_country=destination_country,
            phone_country_hint=phone_country_hint,
            disliked_ingredients=disliked_ingredients,
            liked_flavors=liked_flavors,
        ),
        response_mime_type="application/json",
        response_schema=VisualReport,
    ),
)
```

- [ ] **Step 5: Run integration and existing API-error tests**

Run:

```bash
.venv/bin/pytest verify_bot.py \
  -k "uses_fallback_executor_without_temperature or friendly_string_on_api_error" -v
```

Expected: all selected tests pass; existing friendly error behavior remains intact after chain exhaustion.

- [ ] **Step 6: Commit Task 3**

```bash
git add ai_engine.py verify_bot.py
git commit -m "feat: apply Gemini fallback to image analysis"
```

### Task 4: Full regression and quality gates

**Files:**
- Verify: all files changed by Tasks 1-3

**Interfaces:**
- Verifies all interfaces and constraints from Tasks 1-3.

- [ ] **Step 1: Run focused fallback suite**

```bash
.venv/bin/pytest verify_bot.py \
  -k "gemini_model_chain or healthz_exposes_effective or generate_content_ or uses_fallback_executor" -v
```

Expected: all selected tests pass with no failures.

- [ ] **Step 2: Run full branch regression**

```bash
.venv/bin/pytest verify_bot.py -q --disable-warnings
```

Expected: all tests pass; test count is greater than the 735-test baseline.

- [ ] **Step 3: Run Ruff**

```bash
.venv/bin/ruff check .
```

Expected: `All checks passed!`

- [ ] **Step 4: Check repository state and diff**

```bash
git status --short --branch
git diff --check origin/feat/synchronous-backgroundtasks...HEAD
git log --oneline origin/feat/synchronous-backgroundtasks..HEAD
```

Expected: no uncommitted source changes, no whitespace errors, and the design plus three implementation commits are listed.

- [ ] **Step 5: Confirm no deployment occurred**

Do not push, update Render environment variables, switch the Render branch, or trigger a deploy. Report the exact local branch commits and the required `GEMINI_MODEL_CHAIN` value for later deployment.
