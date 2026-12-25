# Dependency review — initial foundation

Only dependencies used by the foundation are installed; later subsystems will add their dependencies when needed. Direct pins are starting versions, not a complete transitive lock or a security audit.

| Dependency | Role | License / compatibility evidence |
|---|---|---|
| PyQt6 6.11.0 | Runtime GUI | GPLv3 or commercial; Windows x64 ABI3 wheel; [PyPI](https://pypi.org/project/PyQt6/6.11.0/) |
| PyQt6-Qt6 6.11.0 | Qt runtime | Qt component-specific GPL/LGPL and other notices; review bundled libraries before distributing; [PyPI](https://pypi.org/project/PyQt6-Qt6/6.11.0/) |
| PyQt6-sip 13.13.1 | Binding runtime | SIP runtime licensing and wheel metadata; [PyPI](https://pypi.org/project/PyQt6-sip/13.13.1/) |
| pytest 8.4.2 | Dev tests | MIT; [PyPI](https://pypi.org/project/pytest/8.4.2/) |
| pytest-qt 4.5.0 | Dev Qt tests | MIT; supports 3.13; [release notes](https://pytest-qt.readthedocs.io/en/4.5.0/changelog.html) |
| Ruff 0.13.3 | Dev lint | MIT; Windows x64 wheel; [PyPI](https://pypi.org/project/ruff/0.13.3/) |
| PyInstaller 6.22.3 | Dev build | GPL with bundling exception; Windows x64; [PyPI](https://pypi.org/project/pyinstaller/6.22.3/) |
| SQLite | Standard library | Public domain SQLite; actual FTS5 probed by doctor |

Setup enforces wheel-only installs on the user's Python 3.13 x64 and runs pip check. CI verifies installation and imports. Direct pins are deliberately not called a full lock. Before public binary release, freeze the verified dependency graph, check vulnerabilities, collect all applicable third-party license texts and source obligations, and record clean Windows verification. Development builds are not release-ready.

No mandatory paid APIs, browser binaries, OCR engines, embeddings, models or llama-server downloads.

Phase 4 adds `pywin32==311` on Windows for COM shortcut creation. [PyPI release](https://pypi.org/project/pywin32/311/) provides a Python 3.13 x64 wheel and PSF license metadata. Verify install and frozen imports through CI; audit its bundled notices before release.
