from src import agent, cinema

OUT = agent.ROOT / "out/art"
OUT.mkdir(parents=True, exist_ok=True)
CHANGES = {"hanuman": "his free hand is now raised to shoulder height, palm open in blessing, head tilted a little",
           "krishna_child": "his eyes are now happily closed in a big open smile and one hand waves beside his face",
           "rama_exile": "his head is now turned to look to the side and his free hand is lifted to his chest"}
for key, change in CHANGES.items():
    reference = cinema._reference((agent.ROOT / f"assets/characters/{key}.png").read_bytes())
    image = cinema.paint("Edit the reference image. Keep exactly the same character, costume, background, lighting, "
                         f"framing and camera. Only change this: {change}. {cinema.STYLE}", cinema.FAST, [reference])
    (OUT / f"{key}-b.png").write_bytes(image)
