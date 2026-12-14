"""Ứng dụng FastAPI: trích xuất số liệu BCTC và trả về JSON.

Chạy local:  uvicorn app:app --host 127.0.0.1 --port 8000
Tài liệu tương tác: /docs  (Swagger)  |  /openapi.json
"""
import logging
import secrets
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

load_dotenv()

from src.api.settings import ApiSettings  # noqa: E402
from src.application.services.pipeline_service import AnalysisPipelineService  # noqa: E402
from src.application.services.serialization import build_extraction_payload  # noqa: E402
from src.infrastructure.pdf.utils import is_image_name, is_pdf_bytes  # noqa: E402

logger = logging.getLogger("financial_health_api")

API_VERSION = "1.0.0"


class ApiError(Exception):
    """Lỗi nghiệp vụ có mã HTTP và mã lỗi ổn định để Front-end xử lý."""

    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def _error_body(code: str, message: str, request_id: Optional[str] = None) -> Dict[str, Any]:
    return {"success": False, "request_id": request_id, "error": {"code": code, "message": message}}


def create_app(
    settings: Optional[ApiSettings] = None,
    pipeline_factory: Optional[Callable[[], AnalysisPipelineService]] = None,
) -> FastAPI:
    """Tạo ứng dụng FastAPI.

    Args:
        settings: Cấu hình (mặc định đọc từ biến môi trường).
        pipeline_factory: Hàm tạo pipeline (mặc định dùng ServiceFactory; truyền vào khi kiểm thử).
    """
    settings = settings or ApiSettings.from_env()

    if pipeline_factory is None:
        def pipeline_factory() -> AnalysisPipelineService:
            from src.infrastructure.factories import ServiceFactory
            return ServiceFactory.create_extraction_pipeline_service()

    state_lock = threading.Lock()
    limiter = threading.BoundedSemaphore(settings.max_concurrent_jobs)
    holder: Dict[str, Optional[AnalysisPipelineService]] = {"pipeline": None}

    def get_pipeline() -> AnalysisPipelineService:
        # Khởi tạo lười + an toàn đa luồng: nạp mô hình OCR tốn thời gian/RAM nên chỉ làm một lần
        if holder["pipeline"] is None:
            with state_lock:
                if holder["pipeline"] is None:
                    holder["pipeline"] = pipeline_factory()
        return holder["pipeline"]  # type: ignore[return-value]

    def _preload_ocr_model() -> None:
        try:
            pipeline = get_pipeline()
            extractor = pipeline._get_extractor() if hasattr(pipeline, "_get_extractor") else getattr(pipeline, "extractor", None)
            paddle_engine = getattr(extractor, "paddle_engine", None)
            if paddle_engine is not None and hasattr(paddle_engine, "warmup"):
                device = paddle_engine.warmup()
                logger.info("Preloaded PaddleOCR engine successfully on device=%s", device)
        except Exception as exc:
            logger.warning("Preload OCR engine failed (will retry on first request): %s", exc)

    def _get_ocr_runtime_status() -> Dict[str, Any]:
        pipeline = holder["pipeline"]
        if pipeline is not None:
            extractor = getattr(pipeline, "extractor", None)
            paddle_engine = getattr(extractor, "paddle_engine", None)
            if paddle_engine is not None and hasattr(paddle_engine, "get_runtime_status"):
                return paddle_engine.get_runtime_status()
        try:
            import paddle
            cuda_ok = bool(getattr(paddle.device, "is_compiled_with_cuda", lambda: False)()) and (
                int(getattr(paddle.device.cuda, "device_count", lambda: 0)()) > 0
            )
            return {
                "ocr_loaded": False,
                "cuda_available": cuda_ok,
                "ocr_device": "gpu:0" if cuda_ok else "cpu",
            }
        except Exception:
            return {"ocr_loaded": False, "cuda_available": False, "ocr_device": "cpu"}

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if not settings.api_keys:
            logger.warning("API_KEYS chưa được đặt: API đang MỞ, không yêu cầu xác thực.")
        if settings.preload_ocr:
            threading.Thread(target=_preload_ocr_model, daemon=True).start()
        yield

    app = FastAPI(
        title="Financial Health System API",
        version=API_VERSION,
        description=(
            "Trích xuất Báo cáo tài chính (PDF/ảnh scan) theo **Thông tư 99/2025/TT-BTC** hoặc "
            "**Thông tư 200/2014/TT-BTC** hoặc **Thông tư 133/2016/TT-BTC** và trả dữ liệu chuẩn hóa dạng JSON. "
            "Backend chịu trách nhiệm kiểm định, tính tỷ số và đánh giá; API extraction không lưu ảnh minh chứng."
        ),
        lifespan=lifespan,
    )
    app.state.settings = settings

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["X-API-Key", "Content-Type"],
        )

    # ---- Xử lý lỗi: luôn trả JSON cùng một dạng ------------------------------------------------
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=_error_body(exc.code, exc.message))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        return JSONResponse(status_code=exc.status_code, content=_error_body("HTTP_ERROR", str(exc.detail)))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        msg = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        return JSONResponse(status_code=422, content=_error_body("INVALID_REQUEST", msg))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        rid = uuid.uuid4().hex
        logger.exception("Unhandled error request_id=%s", rid)
        return JSONResponse(
            status_code=500,
            content=_error_body("INTERNAL_ERROR", "Lỗi hệ thống. Vui lòng thử lại hoặc liên hệ quản trị.", rid),
        )

    # ---- Xác thực ---------------------------------------------------------------------------------
    def require_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> None:
        if not settings.api_keys:
            return
        if not x_api_key or not any(secrets.compare_digest(x_api_key, k) for k in settings.api_keys):
            raise ApiError(401, "UNAUTHORIZED", "Thiếu hoặc sai X-API-Key.")

    # ---- Endpoints --------------------------------------------------------------------------------
    @app.get("/health", tags=["system"], summary="Kiểm tra dịch vụ còn sống")
    def health() -> Dict[str, Any]:
        ocr_status = _get_ocr_runtime_status()
        return {
            "status": "ok",
            "version": API_VERSION,
            "auth_required": bool(settings.api_keys),
            "supported_standards": ["TT99/2025/TT-BTC", "TT200/2014/TT-BTC"],
            "max_upload_mb": settings.max_upload_bytes // (1024 * 1024),
            **ocr_status,
        }

    @app.post(
        "/api/v1/extract",
        tags=["analysis"],
        summary="Trích xuất dữ liệu tài chính từ BCTC thành JSON; không validation/tỷ số/AI",
        dependencies=[Depends(require_api_key)],
    )
    def extract(
        file: UploadFile = File(..., description="BCTC dạng PDF, ảnh scan (png/jpg/tiff/...) hoặc .txt mẫu"),
        store_images: bool = Form(False, description="Lưu ảnh minh chứng (mặc định tắt trong chế độ extraction-only)"),
    ) -> JSONResponse:
        file_name = Path(file.filename or "").name
        if not file_name or not file_name.lower().endswith(settings.allowed_extensions):
            raise ApiError(
                400, "UNSUPPORTED_FILE_TYPE",
                f"Định dạng không hỗ trợ. Chấp nhận: {', '.join(settings.allowed_extensions)}",
            )

        data = file.file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise ApiError(413, "FILE_TOO_LARGE", f"Tệp vượt quá {settings.max_upload_bytes // (1024 * 1024)} MB.")
        if not data:
            raise ApiError(400, "EMPTY_FILE", "Tệp tải lên rỗng.")
        if file_name.lower().endswith(".pdf") and not is_pdf_bytes(data):
            raise ApiError(400, "INVALID_FILE", "Tệp có đuôi .pdf nhưng nội dung không phải PDF.")

        request_id = uuid.uuid4().hex
        if not limiter.acquire(timeout=settings.queue_timeout_seconds):
            raise ApiError(503, "SERVER_BUSY", "Hệ thống đang xử lý nhiều tài liệu, vui lòng thử lại sau.")
        try:
            result = get_pipeline().extract_document(
                file_bytes=data,
                file_name=file_name,
                store_images=store_images,
                request_id=request_id,
            )
        finally:
            limiter.release()

        payload = build_extraction_payload(result)
        status = 200 if payload["success"] else 422
        return JSONResponse(status_code=status, content=payload)

    return app


app = create_app()
