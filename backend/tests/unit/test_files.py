from io import BytesIO

import pytest
from pypdf import PdfWriter

from app.modules.events.storage import LIMIT, Local, validate


@pytest.mark.parametrize(
    "kind,mime,name,content",
    [
        ("brochure", "application/pdf", "safe.pdf", b"%PDF-garbage%%EOF"),
        ("poster", "image/jpeg", "a.jpg", b"\xff\xd8\xff\xe0"),
        ("gallery", "image/png", "../photo.png", b"bad"),
        ("poster", "image/png", "file.png", b"X" * (LIMIT + 1)),
        ("banner", "image/jpeg", "pretend.jpg", b"<script>alert()</script>"),
    ],
    ids=["pdf", "truncated", "path", "large", "spoof"],
)
def test_invalid_media(kind, mime, name, content):
    with pytest.raises(ValueError):
        validate(content, kind, mime, name)


def test_private_path(tmp_path):
    with pytest.raises(ValueError):
        Local(tmp_path).read("../file", "")


def test_static_pdf():
    pdf = PdfWriter()
    pdf.add_blank_page(width=40, height=50)
    stream = BytesIO()
    pdf.write(stream)
    assert (
        validate(stream.getvalue(), "brochure", "application/pdf", "flyer.pdf")
        == stream.getvalue()
    )
