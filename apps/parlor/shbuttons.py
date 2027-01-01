"""Double-sized action names for the Star Hop rail, including the return key."""
from PIL import Image, ImageDraw
import os88font


def actions():
    font = os88font.parse("fonts/tallx.f8")
    for word in ("Jump", "Move", "Pick", "Done", "Back", "Wait", "New"):
        # Compose at the CGA height, then double every row exactly.
        face = Image.new("L", (88, 8), 14)
        pen = ImageDraw.Draw(face)
        for i, char in enumerate(word):
            for y, row in enumerate(font[ord(char)]):
                for x in range(8):
                    if row & (128 >> x):
                        col = 2 + i * 16 + 2 * x
                        pen.line((col, y, col+1, y), fill=0)
        pen.rectangle((74, 4, 85, 5), fill=0)
        pen.rectangle((82, 1, 85, 5), fill=0)
        pen.polygon([(67, 4), (75, 1), (75, 7)], fill=0)
        face = face.resize((88, 16), Image.Resampling.NEAREST)
        yield face, face.point(lambda v: 255 if v else 0)
