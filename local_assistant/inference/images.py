"""Explicitly selected local images, converted to bounded in-memory JPEGs."""

import base64
from pathlib import Path

from PyQt6.QtCore import QBuffer, QIODevice, QSize, Qt
from PyQt6.QtGui import QColor, QImage, QImageReader

MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_EDGE = 768


def encode_image(image: QImage) -> str:
    if image.isNull():
        raise ValueError("Image decoding failed.")
    if max(image.width(), image.height()) > MAX_EDGE:
        image = image.scaled(
            MAX_EDGE, MAX_EDGE, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "JPEG", 85):
        raise ValueError("Could not encode image.")
    data = bytes(buffer.data())
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("Encoded image exceeds the size limit.")
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")


def selected_image(path: str) -> str:
    source = Path(path)
    if source.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        raise ValueError("Select a PNG, JPEG, WebP or BMP image.")
    if not source.is_file() or source.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Image is unavailable or exceeds 32 MB.")
    reader = QImageReader(str(source))
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > MAX_PIXELS:
        raise ValueError("Image dimensions are invalid or exceed the safety limit.")
    if max(size.width(), size.height()) > MAX_EDGE:
        reader.setScaledSize(size.scaled(QSize(MAX_EDGE, MAX_EDGE),
                                        Qt.AspectRatioMode.KeepAspectRatio))
    return encode_image(reader.read())


def synthetic_color(color: str) -> str:
    image = QImage(224, 224, QImage.Format.Format_RGB888)
    image.fill(QColor(color))
    return encode_image(image)
