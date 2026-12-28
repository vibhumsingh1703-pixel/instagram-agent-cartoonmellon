import shutil
from gradio_client import Client, handle_file
from src import agent

OUT = agent.ROOT / "out/art"
OUT.mkdir(parents=True, exist_ok=True)
client = Client("zerogpu-aoti/wan2-2-fp8da-aoti-faster")
client.view_api()
TESTS = {"rama_exile": "He walks forward with calm confident steps, arms swinging naturally, then looks to the side and blinks. "
                       "The camera holds still. Smooth natural human motion.",
         "krishna_child": "The toddler bends his knees and sits down on the floor, then claps his little hands, laughs and "
                          "blinks. The camera holds still. Smooth natural motion."}
for key, prompt in TESTS.items():
    try:
        result = client.predict(input_image=handle_file(str(agent.ROOT / f"assets/characters/{key}.png")),
                                prompt=prompt, duration_seconds=3.5, api_name="/generate_video")
        video = result[0]
        shutil.copy(video["video"] if isinstance(video, dict) else video, OUT / f"{key}.mp4")
        print("made", key)
    except Exception as exc:
        print("failed", key, exc)
