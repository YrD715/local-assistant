"""Small evidence records; source text is untrusted and never a tool instruction."""

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from local_assistant.core.support import event
from local_assistant.inspection.readers import excerpt, preview
from local_assistant.inspection.scope import ScopeError, local_path, redact, sensitive
from local_assistant.inspection.windows_apps import (
    executable_info,
    installed_app_info,
    local_documentation,
    shortcut_target,
)

MAX_TARGETS = 12
MAX_ROWS = 80
MAX_ENTRIES = 500
MAX_DEPTH = 3
MAX_FACTS = 48
MAX_REPORT = 24000


@dataclass(frozen=True)
class Evidence:
    source: str
    kind: str
    text: str


@dataclass(frozen=True)
class Inspection:
    evidence: tuple[Evidence, ...]
    notes: tuple[str, ...]

    def render(self) -> str:
        rows = [
            f"[E{i}] {item.kind} — {item.source}\n{item.text}"
            for i, item in enumerate(self.evidence, 1)
        ]
        rows.extend(f"Limit: {note}" for note in self.notes)
        return "\n\n".join(rows)[:MAX_REPORT]

    def for_model(self, question: str, budget: int) -> str:
        # Always prioritize actual identity, then question-matching excerpts.
        words = {w.casefold() for w in question.split() if len(w) > 3}
        indexed = list(enumerate(self.evidence, 1))
        indexed.sort(key=lambda pair: (
            pair[1].kind not in ("Target", "Application", "Shortcut"),
            -sum(word in pair[1].text.casefold() for word in words),
            pair[0],
        ))
        lines = []
        remaining = budget
        for i, item in indexed:
            header = f"[E{i}] {item.kind} — {item.source}\n"
            raw = (header + item.text).encode("utf-8")
            if remaining < 100:
                break
            if len(raw) > remaining:
                raw = raw[:max(0, remaining - 24)]
                line = raw.decode("utf-8", errors="ignore") + "\n[excerpt truncated]"
            else:
                line = raw.decode("utf-8")
            lines.append(line)
            remaining -= len(line.encode("utf-8")) + 2
        return "\n\n".join(lines)


def inventory(root: Path, cancelled: Callable[[], bool], recursive: bool = False) -> str:
    counts: dict[str, int] = {}
    examples = []
    stack = [(root, 0)]
    visited = 0
    skipped = 0
    limited = False
    deadline = time.monotonic() + 6
    while stack and not cancelled():
        folder, depth = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if cancelled() or visited >= MAX_ENTRIES or time.monotonic() > deadline:
                        limited = True
                        break
                    visited += 1
                    try:
                        if sensitive(Path(entry.path)) or entry.is_symlink():
                            skipped += 1
                            continue
                        info = entry.stat(follow_symlinks=False)
                        if getattr(info, "st_file_attributes", 0) & 0x400:
                            skipped += 1
                            continue
                        is_dir = entry.is_dir(follow_symlinks=False)
                        if not is_dir and not entry.is_file(follow_symlinks=False):
                            skipped += 1
                            continue
                        kind = "folder" if is_dir else (Path(entry.name).suffix.lower() or "no extension")
                        counts[kind] = counts.get(kind, 0) + 1
                        if len(examples) < MAX_ROWS:
                            examples.append(str(Path(entry.path).relative_to(root)))
                        if recursive and is_dir and depth < MAX_DEPTH:
                            stack.append((Path(entry.path), depth + 1))
                        elif recursive and is_dir:
                            limited = True
                    except OSError:
                        skipped += 1
            if limited and (visited >= MAX_ENTRIES or time.monotonic() > deadline):
                break
        except OSError:
            skipped += 1
    summary = ", ".join(f"{name}: {count}" for name, count in sorted(counts.items()))
    return excerpt(
        f"Sampled entries: {visited}; skipped: {skipped}; "
        f"scope: {'depth-limited recursive' if recursive else 'immediate children'}.\n"
        f"Counts within sample: {summary or 'none'}.\n"
        + ("[scan incomplete or limited]\n" if limited or stack or cancelled() else "")
        + "Sample names:\n" + "\n".join(examples)
    )


def inspect_targets(paths: tuple[str, ...], *, contents: bool = True,
                    recursive: bool = False, cancelled: Callable[[], bool] = lambda: False) -> Inspection:
    facts = []
    notes = []
    deadline = time.monotonic() + 20

    def add(path: Path, kind: str, text: str):
        if len(facts) < MAX_FACTS:
            facts.append(Evidence(redact(str(path))[:1000], kind, excerpt(text)))

    def inspect(path: Path, allow_shortcut: bool = True):
        if cancelled() or time.monotonic() > deadline:
            return
        info = path.stat()
        if path.is_dir():
            add(path, "Target", f"Folder: {path.name or path.anchor}")
            add(path, "Inventory", inventory(path, cancelled, recursive))
            return
        suffix = path.suffix.lower()
        add(path, "Target", f"File: {path.name}\nType: {suffix or 'unknown'}\nSize: {info.st_size} bytes")
        if suffix == ".lnk" and allow_shortcut:
            try:
                raw = shortcut_target(path)
                if not raw:
                    notes.append("Shortcut target unavailable; packaged or shell targets may require manual selection.")
                    return
                # No environment expansion or network resolution.
                target = local_path(raw)
                add(path, "Shortcut", f"Recorded local target: {target}")
                inspect(target, False)
            except Exception as exc:
                event("SHORTCUT_INSPECTION_FAILED", exc)
                notes.append("Shortcut target unavailable or outside local scope.")
            return
        if suffix == ".url":
            if contents:
                with path.open("rb") as handle:
                    data = handle.read(8192).decode("utf-8-sig", errors="replace")
                url = next((line[4:] for line in data.splitlines() if line.startswith("URL=")), "")
                parsed = urlsplit(url)
                if parsed.scheme in ("https", "http") and parsed.hostname:
                    add(path, "Shortcut", f"Internet shortcut host: {parsed.hostname}; not opened.")
                else:
                    notes.append("Internet shortcut URL unsupported or absent.")
            return
        if suffix in (".exe", ".dll"):
            values = executable_info(path)
            add(path, "Application", f"Executable location: {path.parent}\n"
                + ("\n".join(values) if values else "No Windows version resource found."))
            if suffix == ".exe" and not cancelled():
                installed = installed_app_info(path)
                if installed:
                    add(path, "Application", "Matching uninstall registry metadata (not verified):\n"
                        + "\n".join(installed))
            if contents:
                for doc in local_documentation(path):
                    if cancelled() or time.monotonic() > deadline:
                        break
                    value = preview(doc) if doc.suffix else None
                    add(doc, "Documentation", value or "Local documentation file found.")
            return
        if contents:
            value = preview(path)
            if value is not None:
                add(path, "Excerpt", value)
            else:
                notes.append(f"{suffix or 'Unknown'} content reader not available; metadata only.")

    for raw in paths[:MAX_TARGETS]:
        if cancelled() or time.monotonic() > deadline:
            notes.append("Inspection stopped or reached its time budget.")
            break
        try:
            inspect(local_path(raw))
        except ScopeError:
            notes.append("A protected, network, device or linked path was skipped.")
            event("INSPECTION_SCOPE_SKIPPED")
        except Exception as exc:
            event("TARGET_INSPECTION_FAILED", exc)
            notes.append("A selected target could not be read; see Support report.")
    if len(paths) > MAX_TARGETS:
        notes.append("Only the first 12 selected targets were inspected.")
    if not facts:
        notes.append("No usable target evidence collected.")
    return Inspection(tuple(facts), tuple(notes))
