from src import characters, sheet


def test_portraits_are_drawn_once_and_listed(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(sheet, "FOLDER", tmp_path)
    monkeypatch.setattr(sheet.cinema, "checked_picture", lambda *a: calls.append(a) or (b"png", {}))
    assert sheet.main() == 0 and len(calls) == len(sheet.CAST)
    assert sheet.main() == 0 and len(calls) == len(sheet.CAST)
    assert "Hanuman Child" in (tmp_path / "README.md").read_text(encoding="utf-8")


def test_every_portrait_has_a_description():
    assert set(sheet.CAST) <= set(characters.LOOKS)
