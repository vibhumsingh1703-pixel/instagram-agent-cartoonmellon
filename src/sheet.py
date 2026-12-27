"""Draw one checked portrait per main god into assets/characters, for review and reuse in reels.

Only missing portraits are drawn, so after the set is complete this costs nothing. Delete a file to have
it redrawn.
"""
from __future__ import annotations

from src import agent, cinema
from src.characters import LOOKS

FOLDER = agent.ROOT / "assets/characters"
CAST = ("hanuman", "hanuman_child", "rama", "rama_exile", "sita", "lakshmana", "krishna", "krishna_child",
        "shiva", "parvati", "vishnu", "lakshmi", "saraswati", "ganesha", "durga")


def main() -> int:
    FOLDER.mkdir(parents=True, exist_ok=True)
    for key in CAST:
        path = FOLDER / f"{key}.png"
        if path.exists():
            continue
        try:
            drawn = cinema.checked_picture(
                f"Character portrait, three-quarter length, facing the viewer, soft temple background: "
                f"{LOOKS[key]}. {cinema.STYLE}", LOOKS[key], (cinema.FAST, cinema.FAST, cinema.FAST), [])
        except RuntimeError as exc:  # allowance used up: carry on tomorrow
            print(f"::warning::{exc}")
            break
        if drawn:
            path.write_bytes(drawn[0])
            print(f"Drew {key}.")
    done = [key for key in CAST if (FOLDER / f"{key}.png").exists()]
    lines = ["# Character portraits", "", "Used as the reference face and costume in every reel.", ""]
    lines += [f"## {key.replace('_', ' ').title()}\n\n<img src=\"{key}.png\" width=\"360\">\n\n{LOOKS[key]}\n"
              for key in done]
    (FOLDER / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(done)} of {len(CAST)} portraits ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
