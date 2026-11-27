import io

from PIL import Image

PW = "demo-passphrase-2026"


def png_bytes(size=(40, 30), color=(200, 30, 30)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


def jpeg_with_exif() -> bytes:
    im = Image.new("RGB", (50, 40), (10, 120, 200))
    ex = Image.Exif()
    ex[0x010F] = "SecretCameraMaker"  # Make
    ex[0x8825] = {1: "N", 2: (1.0, 17.0, 0.0)}  # GPS IFD (partial)
    b = io.BytesIO()
    im.save(b, "JPEG", exif=ex)
    return b.getvalue()


REPORT = dict(
    provider="pwani",
    description="10 GB bundle was KES 780 at a Nairobi kiosk",
    price="780",
    observed_on="2026-11-18",
    place="Nairobi",
    consent="yes",
)
