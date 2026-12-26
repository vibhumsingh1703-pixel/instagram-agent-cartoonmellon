import base64, os, requests
from pathlib import Path
url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/ai/run/@cf/black-forest-labs/"
head = {"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"}
style = ("Photorealistic cinematic 3D animated film still, feature-film character rendering, soft shadows, volumetric "
         "lighting, detailed skin, fur and gold jewellery, realistic background, no text, no watermark. ")
kid = ("Child Hanuman, a joyful vanara toddler with a soft pink monkey muzzle, big brown eyes, white U-shaped Vaishnava "
       "tilak with red dot, golden jewelled headband, gold earrings and necklaces, red silk dhoti, long curled tail. ")
shots = {
    "1-child-closeup": kid + "Extreme close-up of his face, holding the tiny glowing full moon between finger and thumb. Night.",
    "2-child-moonlake": kid + "Wide shot, flying joyfully over a moonlit lake with white lotuses, snowy Himalayan peaks, huge full moon.",
    "3-hanuman-adult": ("Lord Hanuman as described in the Valmiki Ramayana, mighty powerful adult vanara hero, golden-tawny "
                        "complexion, broad chest, strong arms, noble confident face with monkey muzzle, golden crown, red dhoti, "
                        "holding a great golden mace, long tail, standing on a mountain above the ocean at sunrise. Low heroic angle."),
}
out = Path("out/art"); out.mkdir(parents=True, exist_ok=True)
for model in ("flux-2-klein-4b", "flux-2-klein-9b"):
    for name, text in shots.items():
        r = requests.post(url + model, headers=head, timeout=300, files={
            "prompt": (None, style + text), "width": (None, "768"), "height": (None, "1344")})
        print(model, name, r.status_code, "" if r.ok else r.text[:300])
        if r.ok:
            (out / f"{name}-{model[-2:]}.jpg").write_bytes(base64.b64decode(r.json()["result"]["image"]))
