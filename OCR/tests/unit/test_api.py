"""Kiểm thử REST API: xác thực, kiểm tra tệp, phân tích TT99/TT200 và lưu ảnh bằng chứng."""
from pathlib import Path
from unittest.mock import Mock

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image
import io

from src.api.main import create_app
from src.api.settings import ApiSettings
from src.application.services.ai_service import AIInterpretationService
from src.application.services.evidence_service import EvidenceImageService
from src.application.services.pipeline_service import AnalysisPipelineService
from src.infrastructure.factories import ServiceFactory
from src.infrastructure.storage import LocalImageStorage

SAMPLES = Path("data/samples")


def build_pdf(std: str) -> bytes:
    """PDF số hóa (ASCII, không dấu) mô phỏng BCTC theo TT99 hoặc TT200."""
    t99 = std == "99"
    bs = [
        ("A. TAI SAN NGAN HAN", "100", "600.000", "500.000"),
        ("I. Tien va cac khoan tuong duong tien", "110", "100.000", "80.000"),
        ("IV. Hang ton kho", "140", "220.000", "190.000"),
        ("V. Tai san ngan han khac", "160" if t99 else "150", "30.000", "20.000"),
        ("B. TAI SAN DAI HAN", "200", "400.000", "350.000"),
        ("II. Tai san co dinh", "220", "300.000", "280.000"),
        ("TONG CONG TAI SAN", "280" if t99 else "270", "1.000.000", "850.000"),
        ("C. NO PHAI TRA", "300", "550.000", "500.000"),
        ("I. No ngan han", "310", "400.000", "380.000"),
        ("II. No dai han", "330", "150.000", "120.000"),
        ("D. VON CHU SO HUU", "400", "450.000", "350.000"),
        ("TONG CONG NGUON VON", "440", "1.000.000", "850.000"),
    ]
    fi, fe, ie = ("22", "23", "24") if t99 else ("21", "22", "23")
    is_ = [
        ("1. Doanh thu ban hang va cung cap dich vu", "01", "1.200.000", "1.000.000"),
        ("2. Cac khoan giam tru doanh thu", "02", "20.000", "10.000"),
        ("3. Doanh thu thuan ve ban hang va cung cap dich vu", "10", "1.180.000", "990.000"),
        ("4. Gia von hang ban", "11", "900.000", "760.000"),
        ("5. Loi nhuan gop ve ban hang va cung cap dich vu", "20", "280.000", "230.000"),
        ("6. Doanh thu hoat dong tai chinh", fi, "30.000", "20.000"),
        ("7. Chi phi tai chinh", fe, "25.000", "22.000"),
        ("8. Chi phi ban hang", "25", "60.000", "50.000"),
        ("9. Chi phi quan ly doanh nghiep", "26", "80.000", "70.000"),
        ("10. Loi nhuan thuan tu hoat dong kinh doanh", "30", "145.000", "108.000"),
        ("14. Tong loi nhuan ke toan truoc thue", "50", "145.000", "108.000"),
        ("16. Loi nhuan sau thue thu nhap doanh nghiep", "60", "116.000", "86.000"),
    ]

    cf = [
        ("1. Loi nhuan truoc thue", "01", "145.000", "108.000"),
        ("2. Khau hao TSCD va BDSDT", "02", "40.000", "35.000"),
        ("Luu chuyen tien thuan tu hoat dong kinh doanh", "20", "(86.400)", "(169.520)"),
        ("1. Tien chi de mua sam, xay dung TSCD", "21", "(50.000)", "(40.000)"),
        ("Luu chuyen tien thuan tu hoat dong dau tu", "30", "(637.220)", "426.880"),
        ("Luu chuyen tien thuan tu hoat dong tai chinh", "40", "1.038.930", "(104.980)"),
        ("Luu chuyen tien thuan trong ky", "50", "315.310", "152.390"),
        ("Tien va tuong duong tien dau ky", "60", "1.047.000", "1.408.500"),
        ("Tien va tuong duong tien cuoi ky", "70", "1.362.310", "1.560.890"),
    ]
    bs.insert(2, ("Vay va no thue tai chinh ngan han", "321" if t99 else "320", "90.000", "85.000"))

    doc = pymupdf.open()

    def add_page(title, lines, head, rows):
        p = doc.new_page(width=595, height=842)
        p.insert_text((40, 40), "CONG TY CO PHAN MAU", fontsize=10)
        p.insert_text((180, 90), title, fontsize=13)
        for i, l in enumerate(lines):
            p.insert_text((180, 110 + 13 * i), l, fontsize=9)
        y = 160
        for col_x, txt in zip((40, 330, 380, 470), head):
            p.insert_text((col_x, y), txt, fontsize=8)
        for label, code, cur, prev in rows:
            y += 17
            for col_x, txt in zip((40, 335, 380, 470), (label, code, cur, prev)):
                p.insert_text((col_x, y), txt, fontsize=8)

    add_page(
        "BAO CAO TINH HINH TAI CHINH" if t99 else "BANG CAN DOI KE TOAN",
        ["Mau so B 01 - DN", "Tai ngay 31 thang 12 nam 2026", "Don vi tinh: VND"],
        ("TAI SAN", "Ma so", "So cuoi nam", "So dau nam"), bs,
    )
    add_page(
        "BAO CAO KET QUA HOAT DONG KINH DOANH",
        ["Mau so B 02 - DN", "Cho nam tai chinh ket thuc ngay 31 thang 12 nam 2026", "Don vi tinh: VND"],
        ("CHI TIEU", "Ma so", "Nam 2026", "Nam 2025"), is_,
    )
    add_page(
        "BAO CAO LUU CHUYEN TIEN TE",
        ["Mau so B 03 - DN", "Cho nam tai chinh ket thuc ngay 31 thang 12 nam 2026", "Don vi tinh: VND"],
        ("CHI TIEU", "Ma so", "Nam 2026", "Nam 2025"), cf,
    )
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(autouse=True)
def no_ai_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("QWEN_API_KEY", raising=False)


@pytest.fixture
def storage_dir(tmp_path):
    return tmp_path / "store"


@pytest.fixture
def client(storage_dir):
    def factory():
        return AnalysisPipelineService(
            extractor=ServiceFactory.create_pdf_extractor(),
            ai_service=AIInterpretationService(),
            evidence_service=EvidenceImageService(LocalImageStorage(str(storage_dir))),
        )

    return TestClient(create_app(ApiSettings(api_keys=["k1", "k2"], max_upload_bytes=2 * 1024 * 1024), factory))


H = {"X-API-Key": "k1"}


def post(client, name, data, ctype="application/pdf", headers=H, **form):
    return client.post("/api/v1/extract", headers=headers, files={"file": (name, data, ctype)},
                       data=form)


class TestAuthAndValidation:
    def test_health_is_public(self, client):
        r = client.get("/health")
        assert r.status_code == 200 and r.json()["auth_required"] is True

    def test_missing_or_wrong_key_is_401(self, client):
        assert post(client, "a.pdf", b"%PDF-1", headers={}).status_code == 401
        r = post(client, "a.pdf", b"%PDF-1", headers={"X-API-Key": "nope"})
        assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"

    def test_second_key_accepted(self, client):
        r = post(client, "a.txt", (SAMPLES / "tt99_synthetic_sample.txt").read_bytes(), "text/plain",
                 headers={"X-API-Key": "k2"})
        assert r.status_code == 200

    def test_unsupported_extension(self, client):
        r = post(client, "a.exe", b"abc")
        assert r.status_code == 400 and r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    def test_empty_file(self, client):
        assert post(client, "a.pdf", b"").json()["error"]["code"] == "EMPTY_FILE"

    def test_fake_pdf_rejected(self, client):
        r = post(client, "a.pdf", b"this is not a pdf")
        assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_FILE"

    def test_too_large(self, client):
        r = post(client, "a.pdf", b"%PDF-" + b"0" * (3 * 1024 * 1024))
        assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"

    def test_missing_file_field_is_json_error(self, client):
        r = client.post("/api/v1/extract", headers=H)
        assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_REQUEST"

    def test_no_auth_when_keys_unset(self, storage_dir):
        c = TestClient(create_app(ApiSettings(), lambda: AnalysisPipelineService(extractor=ServiceFactory.create_pdf_extractor())))
        r = post(c, "a.txt", (SAMPLES / "tt99_synthetic_sample.txt").read_bytes(), "text/plain", headers={})
        assert r.status_code == 200


class TestAnalyze:
    def test_tt99_pdf_full_json_and_images(self, client, storage_dir):
        r = post(client, "tt99.pdf", build_pdf("99"), store_images="true")
        j = r.json()
        assert r.status_code == 200 and j["success"] is True and j["error"] is None
        assert j["accounting_standard"]["code"] == "TT99"
        bs = {i["key"]: i for i in j["statements"]["balance_sheet"]["items"]}
        is_ = {i["key"]: i for i in j["statements"]["income_statement"]["items"]}
        assert bs["TOTAL_ASSETS"]["code"] == "280" and bs["TOTAL_ASSETS"]["current"] == 1_000_000
        assert is_["FINANCIAL_INCOME"]["code"] == "22" and is_["FINANCIAL_EXPENSES"]["code"] == "23"
        assert j["validation"] is None
        assert j["schema_version"] == "2.0" and j["document"]["extraction_status"] == "COMPLETED"
        assert j["statements"]["balance_sheet"]["statement_type"] == "BALANCE_SHEET"
        assert bs["TOTAL_ASSETS"]["mapping_status"] == "MATCHED"
        assert bs["TOTAL_ASSETS"]["evidence_image_url"]
        assert [i["page"] for i in j["statements"]["balance_sheet"]["evidence_images"]] == [1]
        cf = {i["key"]: i for i in j["statements"]["cash_flow_statement"]["items"]}
        assert j["statements"]["cash_flow_statement"]["statement_type"] == "CASH_FLOW"
        assert cf["NET_CASH_FROM_OPERATING"]["current"] == -86400 and cf["NET_CASH_FROM_OPERATING"]["previous"] == -169520
        assert cf["NET_CASH_FROM_INVESTING"]["previous"] == 426880 and cf["ENDING_CASH"]["current"] == 1362310
        assert bs["SHORT_TERM_BORROWINGS"]["code"] == "321"
        assert "GROSS_PROFIT" in is_ and "NET_CASH_FROM_OPERATING" not in is_  # mã trùng B02/B03 không lẫn
        for k in ("ratios", "assessment", "ai_interpretation"):
            assert k not in j
        assert bs["TOTAL_ASSETS"]["needs_review"] is False and j["review"]["total_items"] > 0
        # ảnh bằng chứng đã được ghi vào kho
        assert [(i["statement"], i["page"]) for i in j["evidence_images"]] == [("balance_sheet", 1), ("income_statement", 2), ("cash_flow", 3)]
        assert len(list(storage_dir.rglob("*.jpg"))) == 3
        assert j["statements"]["balance_sheet"]["pages"] == [1]

    def test_tt200_pdf(self, client):
        j = post(client, "tt200.pdf", build_pdf("200")).json()
        assert j["accounting_standard"]["code"] == "TT200"
        bs = {i["key"]: i for i in j["statements"]["balance_sheet"]["items"]}
        is_ = {i["key"]: i for i in j["statements"]["income_statement"]["items"]}
        assert bs["TOTAL_ASSETS"]["code"] == "270" and bs["SHORT_TERM_BORROWINGS"]["code"] == "320"
        assert is_["FINANCIAL_INCOME"]["code"] == "21" and is_["FINANCIAL_EXPENSES"]["code"] == "22"

    def test_same_numbers_across_standards(self, client):
        def vals(j):
            return {i["key"]: (i["current"], i["previous"]) for st in j["statements"].values() if st for i in st["items"]}
        a = post(client, "a.pdf", build_pdf("99")).json()
        b = post(client, "b.pdf", build_pdf("200")).json()
        assert vals(a) == vals(b)

    def test_store_images_false(self, client, storage_dir):
        j = post(client, "x.pdf", build_pdf("99"), store_images="false").json()
        assert j["evidence_images"] == [] and not list(storage_dir.rglob("*.jpg"))

    def test_store_images_defaults_to_false(self, client, storage_dir):
        j = post(client, "x.pdf", build_pdf("99")).json()
        assert j["success"] and j["evidence_images"] == []
        assert not list(storage_dir.rglob("*.jpg"))

    def test_extraction_skips_financial_analysis_and_ai(self, storage_dir):
        analysis_service = Mock()
        analysis_service.validate_statements.return_value = {"is_valid": True}
        ai_service = Mock()
        pipeline = AnalysisPipelineService(
            extractor=ServiceFactory.create_pdf_extractor(),
            analysis_service=analysis_service,
            ai_service=ai_service,
        )
        c = TestClient(create_app(
            ApiSettings(),
            lambda: pipeline,
        ))

        payload = post(c, "statement.pdf", build_pdf("99"), store_images="false").json()

        assert payload["success"] is True
        assert payload["validation"] is None
        analysis_service.validate_statements.assert_not_called()
        analysis_service.calculate_ratios.assert_not_called()
        analysis_service.assess_health.assert_not_called()
        ai_service.interpret.assert_not_called()

    def test_extract_only_factory_does_not_create_analysis_ai_or_storage(self, monkeypatch):
        monkeypatch.setattr(
            ServiceFactory,
            "create_financial_service",
            Mock(side_effect=AssertionError("financial service must not be created")),
        )
        monkeypatch.setattr(
            ServiceFactory,
            "create_ai_service",
            Mock(side_effect=AssertionError("AI service must not be created")),
        )
        monkeypatch.setattr(
            ServiceFactory,
            "create_evidence_service",
            Mock(side_effect=AssertionError("evidence storage must not be created")),
        )

        pipeline = ServiceFactory.create_extraction_pipeline_service()

        assert pipeline.analysis_service is None
        assert pipeline.ai_service is None
        assert pipeline.evidence_service is None

    def test_legacy_extract_financial_report_keeps_validation(self):
        analysis_service = Mock()
        analysis_service.validate_statements.return_value = {"is_valid": True}
        pipeline = AnalysisPipelineService(analysis_service=analysis_service)
        text = (SAMPLES / "tt99_synthetic_sample.txt").read_bytes()

        report, extraction_method = pipeline.extract_financial_report(text, "sample.txt")

        assert report is not None and extraction_method is not None
        analysis_service.validate_statements.assert_called_once_with(report, period="current")

    def test_legacy_execute_pipeline_keeps_analysis_and_ai(self):
        analysis_service = Mock()
        analysis_service.validate_statements.return_value = {"is_valid": True}
        ratio_report = Mock()
        assessment = Mock()
        analysis_service.calculate_ratios.return_value = ratio_report
        analysis_service.assess_health.return_value = assessment
        ai_service = Mock()
        pipeline = AnalysisPipelineService(
            analysis_service=analysis_service,
            ai_service=ai_service,
        )
        text = (SAMPLES / "tt99_synthetic_sample.txt").read_bytes()

        report, result_assessment, ai_output, extraction_method = pipeline.execute_pipeline(
            text,
            "sample.txt",
        )

        assert report is not None and extraction_method is not None
        assert result_assessment is assessment and ai_output is not None
        analysis_service.validate_statements.assert_called_once_with(report, period="current")
        analysis_service.calculate_ratios.assert_called_once_with(report, period="current")
        analysis_service.assess_health.assert_called_once_with(ratio_report)
        ai_service.interpret.assert_called_once()

    def test_default_api_uses_extract_only_factory(self, monkeypatch):
        extraction_pipeline = AnalysisPipelineService(
            extractor=ServiceFactory.create_pdf_extractor(),
            analysis_service=Mock(),
            ai_service=Mock(),
        )
        extraction_factory = Mock(return_value=extraction_pipeline)
        full_pipeline_factory = Mock(side_effect=AssertionError("full pipeline must not be created"))
        monkeypatch.setattr(ServiceFactory, "create_extraction_pipeline_service", extraction_factory)
        monkeypatch.setattr(ServiceFactory, "create_pipeline_service", full_pipeline_factory)
        c = TestClient(create_app(ApiSettings()))

        response = post(
            c,
            "sample.txt",
            (SAMPLES / "tt99_synthetic_sample.txt").read_bytes(),
            "text/plain",
        )

        assert response.status_code == 200
        extraction_factory.assert_called_once_with()
        full_pipeline_factory.assert_not_called()

    def test_text_sample_has_no_images(self, client):
        j = post(client, "s.txt", (SAMPLES / "tt99_synthetic_sample.txt").read_bytes(), "text/plain").json()
        assert j["success"] and j["accounting_standard"]["code"] == "TT99" and j["evidence_images"] == []

    def test_unrecognised_document_returns_422_json(self, client):
        r = post(client, "n.txt", b"xin chao day khong phai bao cao tai chinh", "text/plain")
        j = r.json()
        assert r.status_code == 422 and j["success"] is False and j["error"]["code"] == "ANALYSIS_FAILED"

    def test_storage_not_configured_is_a_warning(self):
        c = TestClient(create_app(ApiSettings(), lambda: AnalysisPipelineService(
            extractor=ServiceFactory.create_pdf_extractor(), ai_service=AIInterpretationService())))
        j = post(c, "a.pdf", build_pdf("99"), headers={}, store_images="true").json()
        assert j["success"] and j["evidence_images"] == [] and any("STORAGE_BACKEND" in w for w in j["warnings"])

    def test_response_is_valid_strict_json(self, client):
        import json
        raw = post(client, "a.pdf", build_pdf("99")).text
        json.loads(raw, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))  # không NaN/Infinity

    def test_image_upload_is_converted_to_pdf(self):
        from src.infrastructure.pdf.utils import ensure_pdf_bytes
        buf = io.BytesIO()
        Image.new("RGB", (200, 100), "white").save(buf, format="PNG")
        pdf = ensure_pdf_bytes(buf.getvalue(), "scan.png")
        assert pdf.startswith(b"%PDF") and len(pymupdf.open(stream=pdf, filetype="pdf")) == 1
        with pytest.raises(ValueError):
            ensure_pdf_bytes(b"garbage", "scan.png")
