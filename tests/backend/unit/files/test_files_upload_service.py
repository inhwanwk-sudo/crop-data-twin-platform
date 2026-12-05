"""WO-007 unit tests: upload service (format, size, EXIF GPS removal, orientation, path rule) and local storage.

No TC- prefix: this is common infrastructure, not an FR case (ADR-0084, ADR-0150, NFR-09).
All images are generated in code; the GPS coordinates are fake test values.
"""
from __future__ import annotations

import io
import re
from datetime import UTC, datetime
from pathlib import Path

import pillow_heif
import pytest
from PIL import Image

pillow_heif.register_heif_opener()

FAKE_GPS = {1: "N", 2: (34.0, 59.0, 0.0), 3: "E", 4: (126.0, 24.0, 0.0)}


def _jpeg(size=(40, 20), *, orientation: int | None = None, gps: bool = False, extra_exif: bool = False) -> bytes:
    im = Image.new("RGB", size, (200, 10, 10))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    if gps:
        exif[0x8825] = FAKE_GPS
    if extra_exif:
        exif[0x010F] = "FakeMaker"  # Make
        exif[0x0132] = "2026:01:01 00:00:00"  # DateTime
    buf = io.BytesIO()
    if orientation or gps or extra_exif:
        im.save(buf, "JPEG", exif=exif)
    else:
        im.save(buf, "JPEG")
    return buf.getvalue()


def _png(with_text: bool = False) -> bytes:
    im = Image.new("RGB", (30, 30), (1, 2, 3))
    buf = io.BytesIO()
    if with_text:
        from PIL.PngImagePlugin import PngInfo

        info = PngInfo()
        info.add_text("Location", "34.99,126.4")
        im.save(buf, "PNG", pnginfo=info)
    else:
        im.save(buf, "PNG")
    return buf.getvalue()


def _heic(gps: bool = False) -> bytes:
    im = Image.new("RGB", (40, 20), (10, 200, 10))
    exif = Image.Exif()
    if gps:
        exif[0x8825] = FAKE_GPS
    buf = io.BytesIO()
    if gps:
        im.save(buf, "HEIF", exif=exif)
    else:
        im.save(buf, "HEIF")
    return buf.getvalue()


def _exif_of(data: bytes) -> Image.Exif:
    return Image.open(io.BytesIO(data)).getexif()


# ---------------------------------------------------------------- format -------------------------------------------

def test_accepts_jpeg_png_heic_and_reports_content_type():
    from app.core import files

    assert files.process_image(_jpeg()).content_type == "image/jpeg"
    assert files.process_image(_png()).content_type == "image/png"
    out = files.process_image(_heic())
    # HEIC is converted to JPEG so every browser can show it (assumption recorded in RESULT-WO-007)
    assert out.content_type == "image/jpeg" and out.extension == "jpg"
    assert Image.open(io.BytesIO(out.data)).format == "JPEG"


@pytest.mark.parametrize(
    "payload",
    [b"GIF89a" + b"\x00" * 32, b"%PDF-1.4 fake", b"not an image at all", b"", b"<svg xmlns='http://www.w3.org/2000/svg'/>"],
)
def test_other_formats_are_415(payload):
    from app.core import files
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        files.process_image(payload)
    assert e.value.status_code == 415


def test_webp_and_bmp_are_415():
    from app.core import files
    from app.core.errors import AppError

    for fmt in ("WEBP", "BMP", "GIF"):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8)).save(buf, fmt)
        with pytest.raises(AppError) as e:
            files.process_image(buf.getvalue())
        assert e.value.status_code == 415, fmt


def test_declared_content_type_is_not_trusted():
    """A PDF named .jpg / sent as image/jpeg is still rejected; bytes decide, not the declared type."""
    from app.core import files
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        files.process_image(b"%PDF-1.4 fake", declared_content_type="image/jpeg", filename="a.jpg")
    assert e.value.status_code == 415


def test_truncated_jpeg_is_415_not_500():
    from app.core import files
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        files.process_image(_jpeg()[:60])
    assert e.value.status_code == 415


# ---------------------------------------------------------------- size ---------------------------------------------

def test_size_limit_is_10_mib_boundary():
    from app.core import files
    from app.core.errors import AppError

    assert files.MAX_UPLOAD_BYTES == 10 * 1024 * 1024
    with pytest.raises(AppError) as e:
        files.check_size(b"\x00" * (files.MAX_UPLOAD_BYTES + 1))
    assert e.value.status_code == 413
    files.check_size(b"\x00" * files.MAX_UPLOAD_BYTES)  # exactly 10 MiB is allowed


def test_oversize_is_413_even_when_format_is_wrong():
    """Size is checked before any decoding (413 wins over 415, no decoding of huge bodies)."""
    from app.core import files
    from app.core.errors import AppError

    with pytest.raises(AppError) as e:
        files.process_image(b"%PDF" + b"\x00" * files.MAX_UPLOAD_BYTES)
    assert e.value.status_code == 413


# ---------------------------------------------------------------- EXIF ---------------------------------------------

def test_jpeg_gps_is_removed():
    from app.core import files

    src = _jpeg(gps=True)
    assert 0x8825 in _exif_of(src) and dict(_exif_of(src).get_ifd(0x8825))  # fixture really carries GPS
    out = files.process_image(src).data
    ex = _exif_of(out)
    assert 0x8825 not in ex and not dict(ex.get_ifd(0x8825))
    assert b"GPS" not in out  # no raw GPS IFD marker either


def test_all_exif_is_stripped_not_just_gps():
    from app.core import files

    out = files.process_image(_jpeg(gps=True, extra_exif=True)).data
    assert dict(_exif_of(out)) == {}


def test_heic_gps_is_removed():
    from app.core import files

    src = _heic(gps=True)
    assert dict(_exif_of(src).get_ifd(0x8825))
    out = files.process_image(src).data
    assert not dict(_exif_of(out).get_ifd(0x8825))


def test_png_text_metadata_is_stripped():
    from app.core import files

    src = _png(with_text=True)
    assert b"Location" in src
    out = files.process_image(src).data
    assert b"Location" not in out and b"34.99" not in out
    assert Image.open(io.BytesIO(out)).format == "PNG"


def test_orientation_is_normalized_into_the_pixels():
    from app.core import files

    src = _jpeg(size=(40, 20), orientation=6)  # 90 degrees: displayed as 20 wide x 40 tall
    out = files.process_image(src).data
    im = Image.open(io.BytesIO(out))
    assert im.size == (20, 40)
    assert _exif_of(out).get(0x0112) in (None, 1)


# ---------------------------------------------------------------- path rule ----------------------------------------

def test_relative_key_follows_yyyy_mm_uuid_ext(tmp_path):
    from app.core import files
    from app.integrations.storage import LocalStorage

    st = LocalStorage(tmp_path)
    now = datetime(2026, 3, 5, 12, 0, tzinfo=UTC)
    stored = files.store_upload(_jpeg(), storage=st, now=now)
    assert re.fullmatch(r"2026/03/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.jpg", stored.relative_key)
    assert not Path(stored.relative_key).is_absolute()
    assert (tmp_path / stored.relative_key).is_file()
    assert stored.content_type == "image/jpeg" and stored.size_bytes == (tmp_path / stored.relative_key).stat().st_size


def test_month_boundary_uses_seoul_time(tmp_path):
    """2026-02-28 16:00 UTC is already 2026-03-01 in Asia/Seoul."""
    from app.core import files
    from app.integrations.storage import LocalStorage

    stored = files.store_upload(_png(), storage=LocalStorage(tmp_path), now=datetime(2026, 2, 28, 16, 0, tzinfo=UTC))
    assert stored.relative_key.startswith("2026/03/") and stored.relative_key.endswith(".png")


def test_two_uploads_never_share_a_key(tmp_path):
    from app.core import files
    from app.integrations.storage import LocalStorage

    st = LocalStorage(tmp_path)
    a = files.store_upload(_png(), storage=st)
    b = files.store_upload(_png(), storage=st)
    assert a.relative_key != b.relative_key


def test_rejected_upload_writes_nothing(tmp_path):
    from app.core import files
    from app.core.errors import AppError
    from app.integrations.storage import LocalStorage

    with pytest.raises(AppError):
        files.store_upload(b"%PDF-1.4", storage=LocalStorage(tmp_path))
    assert list(tmp_path.rglob("*")) == []


# ---------------------------------------------------------------- storage ------------------------------------------

def test_storage_rejects_unsafe_keys(tmp_path):
    from app.integrations.storage import LocalStorage, StorageError

    st = LocalStorage(tmp_path)
    for bad in ("../x.jpg", "/etc/passwd", "a/../../x.jpg", "C:/x.jpg", "C:\\x.jpg", "a\\b.jpg", "", "a//b.jpg", "x\x00.jpg"):
        with pytest.raises(StorageError):
            st.read(bad)
        with pytest.raises(StorageError):
            st.write(bad, b"x")


def test_storage_roundtrip_and_missing(tmp_path):
    from app.integrations.storage import LocalStorage, StorageError

    st = LocalStorage(tmp_path)
    st.write("2026/01/a.bin", b"abc")
    assert st.read("2026/01/a.bin") == b"abc" and st.exists("2026/01/a.bin")
    assert not st.exists("2026/01/zzz.bin")
    with pytest.raises(StorageError):
        st.read("2026/01/zzz.bin")


def test_storage_refuses_overwrite(tmp_path):
    from app.integrations.storage import LocalStorage, StorageError

    st = LocalStorage(tmp_path)
    st.write("k/a.bin", b"1")
    with pytest.raises(StorageError):
        st.write("k/a.bin", b"2")
    assert st.read("k/a.bin") == b"1"


def test_default_root_is_outside_the_source_tree_and_env_wins(monkeypatch, tmp_path):
    from app.integrations.storage import default_upload_root

    monkeypatch.delenv("UPLOAD_ROOT", raising=False)
    root = default_upload_root()
    assert root.name == "uploads" and root.parent.name == "data"
    assert "backend" not in root.parts[-4:]  # not under backend/app
    monkeypatch.setenv("UPLOAD_ROOT", str(tmp_path))
    assert default_upload_root() == tmp_path.resolve()


# ------------------------------------------- WO-007b (QA-D-010/011/012, ADR-0163 section 3) -------------------------

def _mpo(gps: bool = False) -> bytes:
    """A multi-picture JPEG (MPF index with two frames), like some phones write."""
    first, second = Image.new("RGB", (40, 20), (200, 10, 10)), Image.new("RGB", (40, 20), (10, 10, 200))
    exif = Image.Exif()
    if gps:
        exif[0x8825] = FAKE_GPS
    buf = io.BytesIO()
    extra = {"exif": exif} if gps else {}
    first.save(buf, "MPO", save_all=True, append_images=[second], **extra)
    return buf.getvalue()


def _bomb_png(width: int, height: int, mode: str = "L") -> bytes:
    """A tiny PNG whose header declares width x height pixels (all-zero rows, streamed through zlib)."""
    import struct
    import zlib

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))

    channels = {"L": 1, "RGB": 3}[mode]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0 if mode == "L" else 2, 0, 0, 0)
    comp = zlib.compressobj(9)
    row = b"\x00" * (1 + width * channels)
    parts = [comp.compress(row * 256) for _ in range(height // 256)] + [comp.compress(row * (height % 256))]
    parts.append(comp.flush())
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", b"".join(parts)) + chunk(b"IEND", b"")


def test_mpo_jpeg_is_accepted_as_jpeg_first_frame_only():
    from app.core import files

    raw = _mpo()
    assert Image.open(io.BytesIO(raw)).format == "MPO"  # precondition: Pillow reports MPO (QA-D-010)
    out = files.process_image(raw)
    assert out.content_type == "image/jpeg" and out.extension == "jpg"
    stored = Image.open(io.BytesIO(out.data))
    assert stored.format == "JPEG" and stored.size == (40, 20) and getattr(stored, "n_frames", 1) == 1
    assert stored.convert("RGB").getpixel((1, 1))[0] > 150  # the first (red) frame, not the second


def test_mpo_gps_and_metadata_are_removed_too():
    from app.core import files

    out = files.process_image(_mpo(gps=True))
    assert 0x8825 not in _exif_of(out.data) and not dict(_exif_of(out.data))


@pytest.mark.parametrize("size, mode", [((9400, 9400), "RGB"), ((13000, 13000), "L")])
def test_pixel_bomb_is_413_without_decoding(monkeypatch, size, mode):
    """QA-D-011: > 50 million pixels is rejected from the header alone (small file, large declared canvas)."""
    from app.core import files
    from app.core.errors import AppError
    from PIL import ImageFile

    raw = _bomb_png(*size, mode=mode)
    assert len(raw) < files.MAX_UPLOAD_BYTES and size[0] * size[1] > files.MAX_IMAGE_PIXELS

    def no_decode(self, *a, **k):  # any pixel decode is a failure
        raise AssertionError("image was decoded before the pixel limit check")

    monkeypatch.setattr(ImageFile.ImageFile, "load", no_decode)
    with pytest.raises(AppError) as e:
        files.process_image(raw)
    assert e.value.status_code == 413


def test_pixel_limit_boundary_is_exact_and_jpeg_is_checked_too(monkeypatch):
    from app.core import files
    from app.core.errors import AppError

    monkeypatch.setattr(files, "MAX_IMAGE_PIXELS", 40 * 20)
    assert files.process_image(_jpeg((40, 20))).content_type == "image/jpeg"  # exactly the limit is allowed
    with pytest.raises(AppError) as e:
        files.process_image(_jpeg((41, 20)))  # one more pixel is not
    assert e.value.status_code == 413


def test_default_pixel_limit_is_fifty_million():
    from app.core import files

    assert files.MAX_IMAGE_PIXELS == 50_000_000


def test_jpeg_comment_segment_is_removed():
    from app.core import files

    secret = b"GPS 34.8123,126.4567 secret-owner-name"
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), (1, 2, 3)).save(buf, "JPEG", comment=secret)
    assert secret in buf.getvalue()  # precondition: the input carries a COM segment
    out = files.process_image(buf.getvalue())
    assert b"secret-owner-name" not in out.data and b"34.8123" not in out.data
    assert Image.open(io.BytesIO(out.data)).info.get("comment") in (None, b"")


def test_mpo_comment_segment_is_removed_too():
    from app.core import files

    secret = b"secret-owner-name"
    first, second = Image.new("RGB", (40, 20), (1, 2, 3)), Image.new("RGB", (40, 20), (3, 2, 1))
    buf = io.BytesIO()
    first.save(buf, "MPO", save_all=True, append_images=[second], comment=secret)
    out = files.process_image(buf.getvalue())
    assert secret not in out.data
