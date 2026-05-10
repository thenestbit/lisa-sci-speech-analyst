from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import settings
from app.schemas import AnalysisResult, HealthResponse, StrictnessType
from app.services.analyzer import AnalysisError, AnalyzerService
from app.services.document_parser import DocumentParseError, parse_document
from app.services.gigachat_client import GigaChatClient

app = FastAPI(title="KMY LISA AI Expert API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = GigaChatClient()
analyzer = AnalyzerService(client=client)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", mode="mock" if client.is_mock_mode else "gigachat")


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze_report(
    file: UploadFile = File(...),
    speaker_name: str = Form(default=""),
    report_title: str = Form(default=""),
    extra_context: str = Form(default=""),
    strictness: StrictnessType = Form(default="normal"),
) -> AnalysisResult:
    suffix = Path(file.filename or "").suffix.lower()
    if not suffix:
        raise HTTPException(status_code=400, detail="Не удалось определить тип загруженного файла.")

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = Path(tmp.name)

        _, chunks = parse_document(tmp_path, max_chars_per_chunk=settings.max_chars_per_chunk)
        return analyzer.analyze(
            speaker_name=speaker_name.strip(),
            report_title=report_title.strip(),
            extra_context=extra_context.strip(),
            strictness=strictness,
            chunks=chunks,
        )
    except DocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AnalysisError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail="Внутренняя ошибка анализа документа.") from exc
    finally:
        await file.close()
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


@app.post("/api/analyze/stream")
async def analyze_report_stream(
    file: UploadFile = File(...),
    speaker_name: str = Form(default=""),
    report_title: str = Form(default=""),
    extra_context: str = Form(default=""),
    strictness: StrictnessType = Form(default="normal"),
) -> StreamingResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if not suffix:
        raise HTTPException(status_code=400, detail="Не удалось определить тип загруженного файла.")

    content = await file.read()
    await file.close()

    async def generate():
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(content)
                tmp_path = Path(tmp.name)

            yield _sse("progress", {"message": "Извлечение текста из документа...", "percent": 5})
            await asyncio.sleep(0)

            _, chunks = parse_document(tmp_path, max_chars_per_chunk=settings.max_chars_per_chunk)
            chunk_count = len(chunks)
            yield _sse("progress", {"message": f"Документ разбит на {chunk_count} {'часть' if chunk_count == 1 else 'части' if chunk_count < 5 else 'частей'}.", "percent": 10})
            await asyncio.sleep(0)

            queue: asyncio.Queue = asyncio.Queue()

            def on_progress(message: str, percent: int) -> None:
                queue.put_nowait(("progress", {"message": message, "percent": percent}))

            loop = asyncio.get_event_loop()
            future = loop.run_in_executor(
                None,
                lambda: analyzer.analyze(
                    speaker_name=speaker_name.strip(),
                    report_title=report_title.strip(),
                    extra_context=extra_context.strip(),
                    strictness=strictness,
                    chunks=chunks,
                    on_progress=on_progress,
                ),
            )

            while not future.done():
                try:
                    event, data = queue.get_nowait()
                    yield _sse(event, data)
                    await asyncio.sleep(0)
                except asyncio.QueueEmpty:
                    await asyncio.sleep(0.3)

            # drain remaining progress events
            while not queue.empty():
                event, data = queue.get_nowait()
                yield _sse(event, data)

            result: AnalysisResult = future.result()
            yield _sse("result", result.model_dump())

        except DocumentParseError as exc:
            yield _sse("error", {"detail": str(exc)})
        except AnalysisError as exc:
            yield _sse("error", {"detail": str(exc)})
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"detail": "Внутренняя ошибка анализа документа."})
        finally:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    return StreamingResponse(generate(), media_type="text/event-stream")
