from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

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
