"""Helper scripts in scripts/ (placeholder filling and the Kaggle code zip)."""

import importlib.util
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fill_placeholders_keeps_utf8_and_line_endings(tmp_path):
    fp = _load("fill_placeholders")
    (tmp_path / "docs").mkdir()
    doc = tmp_path / "docs" / "a.md"
    doc.write_bytes("Demo → https://YOUR_GITHUB_USER.github.io/x/\r\nvideo YOUR_VIDEO_ID 🐾\r\n".encode("utf-8"))
    checklist = tmp_path / "docs" / "SUBMISSION_CHECKLIST.md"
    checklist.write_bytes(b"run with YOUR_GITHUB_USER\n")
    (tmp_path / "logo.png").write_bytes(b"\x89PNG YOUR_GITHUB_USER")

    assert fp.main(["--github", "madsysharma", "--root", str(tmp_path), "--dry-run"]) == 0
    assert b"YOUR_GITHUB_USER" in doc.read_bytes()  # dry run writes nothing

    fp.main(["--github", "madsysharma", "--root", str(tmp_path)])
    assert doc.read_bytes() == "Demo → https://madsysharma.github.io/x/\r\nvideo YOUR_VIDEO_ID 🐾\r\n".encode("utf-8")
    assert checklist.read_bytes() == b"run with YOUR_GITHUB_USER\n"  # instructions left alone
    assert (tmp_path / "logo.png").read_bytes() == b"\x89PNG YOUR_GITHUB_USER"  # not a text file


def test_kaggle_code_zip_has_package_but_no_competition_data(tmp_path):
    mk = _load("make_kaggle_code_zip")
    out = tmp_path / "code.zip"
    names = mk.build(ROOT, out)
    with zipfile.ZipFile(out) as zf:
        listed = set(zf.namelist())
    assert "pawsitive/__init__.py" in listed and "pawsitive/api.py" in listed
    assert all("\\" not in n for n in listed)
    assert not any(n.endswith("train.csv") or "__pycache__" in n for n in listed)
    assert set(names) == listed
