"""Kiểm thử lưu ảnh bằng chứng lên cloud (S3 giả lập bằng moto) và backend local."""
import boto3
import pymupdf
import pytest
from moto import mock_aws
from PIL import Image

from src.application.interfaces.storage import IImageStorage, StorageError, StoredObject
from src.application.services.evidence_service import EvidenceImageService, trim_whitespace
from src.domain.models.bctc import FinancialReport
from src.infrastructure.storage import LocalImageStorage, S3ImageStorage, create_image_storage_from_env


def make_pdf(pages: int = 3) -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((100, 200), f"Trang so {i + 1} - noi dung bao cao", fontsize=14)
    data = doc.tobytes()
    doc.close()
    return data


def report_with(pages: dict) -> FinancialReport:
    return FinancialReport(statement_pages=pages)


class FailingStorage(IImageStorage):
    backend_name = "fail"

    def upload(self, key, data, content_type):
        raise StorageError("boom")


def test_trim_whitespace_crops_margins():
    img = Image.new("RGB", (400, 400), "white")
    for x in range(100, 200):
        for y in range(150, 180):
            img.putpixel((x, y), (0, 0, 0))
    out = trim_whitespace(img, padding=10)
    assert out.size == (120, 50)


def test_local_storage_blocks_path_traversal(tmp_path):
    st = LocalImageStorage(str(tmp_path))
    with pytest.raises(StorageError):
        st.upload("../escape.jpg", b"x", "image/jpeg")
    obj = st.upload("a/b.jpg", b"x", "image/jpeg")
    assert (tmp_path / "a" / "b.jpg").read_bytes() == b"x" and obj.url.endswith("a/b.jpg")


def test_capture_uploads_only_statement_pages(tmp_path):
    svc = EvidenceImageService(LocalImageStorage(str(tmp_path)))
    imgs, warns = svc.capture(make_pdf(), report_with({"balance_sheet": [1], "income_statement": [3]}), request_id="req1")
    assert warns == []
    assert [(i.statement, i.page) for i in imgs] == [("balance_sheet", 1), ("income_statement", 3)]
    assert all(i.content_type == "image/jpeg" and i.width > 0 and i.size_bytes > 0 for i in imgs)
    assert len(list(tmp_path.rglob("*.jpg"))) == 2
    assert all("req1" in i.key for i in imgs)


def test_capture_limits_pages_per_statement(tmp_path):
    svc = EvidenceImageService(LocalImageStorage(str(tmp_path)), max_pages_per_statement=2)
    imgs, _ = svc.capture(make_pdf(5), report_with({"balance_sheet": [1, 2, 3, 4]}))
    assert [i.page for i in imgs] == [1, 2]


def test_capture_without_known_pages_warns(tmp_path):
    svc = EvidenceImageService(LocalImageStorage(str(tmp_path)))
    imgs, warns = svc.capture(make_pdf(), report_with({}))
    assert imgs == [] and len(warns) == 1


def test_storage_failure_becomes_warning_not_exception():
    svc = EvidenceImageService(FailingStorage())
    imgs, warns = svc.capture(make_pdf(), report_with({"balance_sheet": [1]}))
    assert imgs == [] and "thất bại" in warns[0]


def test_png_format_option(tmp_path):
    svc = EvidenceImageService(LocalImageStorage(str(tmp_path)), image_format="png")
    imgs, _ = svc.capture(make_pdf(), report_with({"balance_sheet": [1]}))
    assert imgs[0].content_type == "image/png" and imgs[0].key.endswith(".png")


@mock_aws
def test_s3_presigned_upload_roundtrip(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "y")
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="bucket-test")
    st = S3ImageStorage("bucket-test", region="us-east-1", presign_expires=3600)
    obj = st.upload("p/k.jpg", b"data", "image/jpeg")
    assert isinstance(obj, StoredObject) and obj.expires_at is not None and "X-Amz-Signature" in obj.url
    head = s3.head_object(Bucket="bucket-test", Key="p/k.jpg")
    assert head["ContentType"] == "image/jpeg"


@mock_aws
def test_s3_public_base_url_has_no_expiry(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "y")
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="bucket-test")
    st = S3ImageStorage("bucket-test", region="us-east-1", public_base_url="https://cdn.example.com/")
    obj = st.upload("k.jpg", b"d", "image/jpeg")
    assert obj.url == "https://cdn.example.com/k.jpg" and obj.expires_at is None


@mock_aws
def test_s3_missing_bucket_raises_storage_error(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "y")
    st = S3ImageStorage("no-such-bucket", region="us-east-1")
    with pytest.raises(StorageError):
        st.upload("k.jpg", b"d", "image/jpeg")


def test_storage_factory_from_env(monkeypatch, tmp_path):
    for k in ("STORAGE_BACKEND", "S3_BUCKET"):
        monkeypatch.delenv(k, raising=False)
    assert create_image_storage_from_env() is None
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path))
    assert create_image_storage_from_env().backend_name == "local"
    monkeypatch.setenv("STORAGE_BACKEND", "bogus")
    with pytest.raises(ValueError):
        create_image_storage_from_env()
