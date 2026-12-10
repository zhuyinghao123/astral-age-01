"""Astral Age Sprint: hand in the sheet of stills from the pilot video.

Copies keyframes.jpg (the 8-still sheet made from video.mp4 with the
bounty's exact ffmpeg commands) to /output/entry.png and prints that path.
Standard library only.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> None:
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(os.path.join(HERE, "keyframes.jpg"), out)
    print(out)


if __name__ == "__main__":
    main()
