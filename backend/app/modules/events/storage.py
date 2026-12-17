"""Private immutable objects. No user-supplied pathname is ever opened."""

import os
import re
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader
from pypdf.errors import PyPdfError

LIMIT = 5 * 1024 * 1024


def checksum(data):
    return sha256(data).hexdigest()


class Local:
    def __init__(self, path):
        self.root = Path(path)

    def path(self, key):
        if not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("Invalid storage key")
        return self.root / key

    def exists(self, key):
        return self.path(key).is_file()

    def read(self, key, expected):
        with self.path(key).open("rb") as f:
            data = f.read(LIMIT + 1)
        if len(data) > LIMIT or checksum(data) != expected:
            raise OSError("Integrity failure")
        return data

    def remove(self, key):
        self.path(key).unlink(missing_ok=True)

    def save(self, data):
        key = uuid4().hex
        with self.path(key).open("xb") as f:
            try:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            except OSError:
                self.remove(key)
                raise
        return key

    def orphans(self, live):
        return {
            p.name for p in self.root.iterdir() if re.fullmatch("[a-f0-9]{32}", p.name)
        } - live


def validate(data, kind, mime, name):
    from PIL import Image, ImageOps

    if (
        not 0 < len(data) <= LIMIT
        or not name
        or len(name) > 180
        or any(c in name for c in ("/", "\\", "..", "\0"))
    ):
        raise ValueError()
    try:
        if kind == "brochure":
            if (
                mime != "application/pdf"
                or not data.startswith(b"%PDF-")
                or not data.rstrip().endswith(b"%%EOF")
            ):
                raise ValueError()
            pdf = PdfReader(BytesIO(data), strict=True)
            if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 50:
                raise ValueError()
            if any(
                k in pdf.root_object
                for k in ("/OpenAction", "/AA", "/Names", "/AcroForm")
            ):
                raise ValueError()
            for page in pdf.pages:
                if "/AA" in page or "/Annots" in page:
                    raise ValueError()
            return data
        with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as im:
            if (
                im.width * im.height > 12000000
                or max(im.size) > 6000
                or im.is_animated
                or Image.MIME[im.format] != mime
            ):
                raise ValueError()
            im.verify()
        with Image.open(BytesIO(data)) as im:
            out = BytesIO()
            clean = ImageOps.exif_transpose(im).convert("RGB")
            clean.info.clear()
            clean.save(out, format=im.format)
            if out.tell() > LIMIT:
                raise ValueError()
            return out.getvalue()
    except (
        PyPdfError,
        Image.DecompressionBombError,
        SyntaxError,
        OSError,
        KeyError,
        IndexError,
        TypeError,
        RecursionError,
        OverflowError,
    ) as exc:
        raise ValueError("Invalid document") from exc
