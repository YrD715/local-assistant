"""Small excerpts only, with no execution, external references or archive extraction."""

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from local_assistant.inspection.scope import redact

TEXT = {
    ".txt", ".md", ".rst", ".csv", ".tsv", ".json", ".xml", ".yaml", ".yml",
    ".ini", ".cfg", ".toml", ".log", ".py", ".js", ".ts", ".html", ".css",
    ".c", ".cpp", ".h", ".rs", ".java", ".ps1", ".bat", ".cmd", ".sh", ".svg",
}
OFFICE = {".docx", ".odt", ".xlsx", ".pptx", ".ods", ".odp"}
MAX_TEXT_BYTES = 64 * 1024
MAX_EXCERPT = 5000
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_XML_BYTES = 512 * 1024
MAX_MEMBERS = 4000


def excerpt(text: str) -> str:
    cleaned = redact(text)
    return cleaned[:MAX_EXCERPT] + ("\n[excerpt truncated]" if len(cleaned) > MAX_EXCERPT else "")


def text_file(path: Path) -> str:
    with path.open("rb") as handle:
        data = handle.read(MAX_TEXT_BYTES + 1)
    truncated = len(data) > MAX_TEXT_BYTES
    data = data[:MAX_TEXT_BYTES]
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        decoded = data.decode("utf-16", errors="replace")
    elif b"\0" in data:
        return "Binary-looking file; text preview skipped."
    else:
        decoded = data.decode("utf-8-sig", errors="replace")
    return excerpt(decoded) + ("\n[file preview limited to 64 KiB]" if truncated else "")


def _archive(path: Path) -> zipfile.ZipFile:
    if path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive exceeds the 32 MiB preview limit.")
    archive = zipfile.ZipFile(path)
    if len(archive.infolist()) > MAX_MEMBERS:
        archive.close()
        raise ValueError("Too many archive members.")
    return archive


def _xml(archive: zipfile.ZipFile, name: str):
    info = archive.getinfo(name)
    if info.file_size > MAX_XML_BYTES or info.flag_bits & 1:
        raise ValueError("Encrypted or oversized XML member.")
    with archive.open(info) as handle:
        data = handle.read(MAX_XML_BYTES + 1)
    if len(data) > MAX_XML_BYTES:
        raise ValueError("XML member exceeds preview limit.")
    # Reject DTD/entities even if an alternate encoding is used.
    normalized = data.replace(b"\0", b"").upper()
    if b"<!DOCTYPE" in normalized or b"<!ENTITY" in normalized:
        raise ValueError("XML declarations are not allowed.")
    return ElementTree.fromstring(data)


def _tag(node):
    return node.tag.rsplit("}", 1)[-1]


def _paragraphs(root):
    remaining = MAX_EXCERPT * 2
    for node in root.iter():
        if _tag(node) in ("p", "h"):
            line = "".join(node.itertext()).strip()
            if line:
                yield line[:remaining]
                remaining -= len(line)
                if remaining <= 0:
                    break


def office_preview(path: Path) -> str:
    with _archive(path) as archive:
        names = set(archive.namelist())
        suffix = path.suffix.lower()
        parts = []
        if suffix == ".docx":
            parts.extend(_paragraphs(_xml(archive, "word/document.xml")))
        elif suffix in (".odt", ".ods", ".odp"):
            parts.extend(_paragraphs(_xml(archive, "content.xml")))
        elif suffix == ".pptx":
            slides = sorted(
                (name for name in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)),
                key=lambda name: int(re.search(r"(\d+)\.xml$", name)[1])
            )
            for name in slides[:5]:
                parts.append(name.rsplit("/", 1)[-1])
                parts.extend(_paragraphs(_xml(archive, name)))
            if len(slides) > 5:
                parts.append("[only first five slides previewed]")
        elif suffix == ".xlsx":
            shared = []
            if "xl/sharedStrings.xml" in names:
                shared = ["".join(n.itertext()) for n in _xml(
                    archive, "xl/sharedStrings.xml"
                ) if _tag(n) == "si"]
            sheets = sorted(name for name in names
                            if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name))
            for name in sheets[:3]:
                parts.append(name.rsplit("/", 1)[-1])
                rows = (node for node in _xml(archive, name).iter() if _tag(node) == "row")
                for index, row in enumerate(rows):
                    if index >= 20:
                        parts.append("[more rows omitted]")
                        break
                    cells = []
                    for cell in list(row)[:12]:
                        if _tag(cell) != "c":
                            continue
                        value = next((n.text or "" for n in cell if _tag(n) == "v"), "")
                        if cell.get("t") == "s":
                            value = shared[int(value)] if value.isdigit() and int(value) < len(shared) else ""
                        elif cell.get("t") == "inlineStr":
                            value = "".join(n.text or "" for n in cell.iter() if _tag(n) == "t")
                        cells.append(f"{cell.get('r', '?')}={value}")
                    parts.append(" | ".join(cells))
            if len(sheets) > 3:
                parts.append("[more sheets omitted]")
        return excerpt("\n".join(parts)) or "No readable text in this limited preview."


def zip_preview(path: Path) -> str:
    with _archive(path) as archive:
        names = archive.infolist()
        from local_assistant.inspection.scope import sensitive

        safe = [info for info in names[:100] if not sensitive(Path(info.filename))]
        return excerpt(
            f"Archive entries: {len(names)}; up to first 100 listed (no extraction).\n"
            + "\n".join(f"{item.filename} ({item.file_size} bytes)" for item in safe)
        )


def preview(path: Path) -> str | None:
    suffix = path.suffix.lower()
    if suffix in TEXT:
        return text_file(path)
    if suffix in OFFICE:
        return office_preview(path)
    if suffix == ".zip":
        return zip_preview(path)
    # PDF is intentionally deferred to a separately bounded parser worker.
    return None
