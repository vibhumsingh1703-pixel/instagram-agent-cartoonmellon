import io
from datetime import datetime

from PIL import Image

from src import agent, art, reel


def test_late_run_keeps_the_day_it_was_due():
    now = datetime(2026, 12, 23, 14, 28, tzinfo=agent.TZ)
    assert reel.slot_key(now, "25 14 * * *") == "2026-12-22-19:30"


def test_picture_is_cropped_to_reel_size(tmp_path):
    data = io.BytesIO()
    Image.new("RGB", (1024, 1024)).save(data, "PNG")
    art.vertical(data.getvalue(), tmp_path / "a.png")
    assert Image.open(tmp_path / "a.png").size == (1080, 1920)
