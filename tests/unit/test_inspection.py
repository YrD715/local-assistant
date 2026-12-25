import zipfile

import pytest

from local_assistant.inference.protocol import build_request
from local_assistant.inspection.evidence import inspect_targets
from local_assistant.inspection.readers import office_preview
from local_assistant.inspection.scope import ScopeError, local_path


def test_text_evidence_and_redaction(tmp_path):
    path = tmp_path / "guide.txt"
    path.write_text("Open the editor.\npassword=private-example\nSave your work.", encoding="utf-8")
    result = inspect_targets((str(path),))
    assert "Open the editor" in result.render()
    assert "private-example" not in result.render()
    assert "credential line omitted" in result.render()
    payload = build_request("What should I do?", [], 4096, inspection=result)
    text = payload["messages"][-1]["content"]
    assert "untrusted excerpts" in text
    assert "Open the editor" in text
    assert "private-example" not in text


def test_metadata_only_and_folder_sampling(tmp_path):
    path = tmp_path / "example.txt"
    path.write_text("not for metadata preview", encoding="utf-8")
    nested = tmp_path / "sub"
    nested.mkdir()
    (nested / "a.jpg").write_bytes(b"fake")
    assert "not for metadata preview" not in inspect_targets(
        (str(path),), contents=False
    ).render()
    assert "a.jpg" not in inspect_targets((str(tmp_path),)).render()
    assert "a.jpg" in inspect_targets((str(tmp_path),), recursive=True).render()


def test_protected_and_remote_paths(tmp_path):
    protected = tmp_path / ".env"
    protected.write_text("secret", encoding="utf-8")
    with pytest.raises(ScopeError):
        local_path(protected)
    with pytest.raises(ScopeError):
        local_path(r"\\example.invalid\share\document.txt")
    assert "secret" not in inspect_targets((str(protected),)).render()


def test_docx_text_and_xml_restrictions(tmp_path):
    path = tmp_path / "sample.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "<document><p><t>Hello office</t></p></document>")
    assert "Hello office" in office_preview(path)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY y "bad">]><x>&y;</x>')
    with pytest.raises(ValueError):
        office_preview(path)


def test_zip_listing_does_not_extract(tmp_path):
    path = tmp_path / "sample.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("../outside.txt", "not extracted")
        archive.writestr("inside.txt", "content")
    report = inspect_targets((str(path),)).render()
    assert "inside.txt" in report
    assert "not extracted" not in report
    assert not (tmp_path.parent / "outside.txt").exists()


def test_installed_app_directory_matching():
    from local_assistant.inspection.windows_apps import installation_match

    assert installation_match(r"C:\Program Files\Krita\bin\krita.exe", r"C:\Program Files\Krita")
    assert not installation_match(r"C:\Program Files\Krita2\krita.exe", r"C:\Program Files\Krita")
    assert not installation_match(r"C:\Program Files\Krita\krita.exe", r"C:\Program Files")
