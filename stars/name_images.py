"""Names Lato cannot draw (Chinese, Japanese, Tamil): one white-on-clear PNG each, set by Inkscape, so
that the script's own shaping is right. Blender's text objects do not shape. Run once; the PNGs are kept.

    python3 stars/name_images.py
"""
import hashlib
import json
import os
import subprocess
import tempfile

from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "names")
FONTS = "Noto Sans CJK SC, Noto Sans CJK JP, Noto Sans Tamil, Noto Sans"


def main():
    cmap = TTFont(os.path.join(ROOT, "assets", "fonts", "Lato-Regular.ttf")).getBestCmap()
    names = {line.rstrip("\n").split("\t")[1] for line in open(os.path.join(ROOT, "canyon", "data", "commits.tsv"), encoding="utf-8")}
    os.makedirs(OUT, exist_ok=True)
    index = {}
    for name in sorted(n for n in names if any(ord(c) not in cmap and c != " " for c in n)):
        png = hashlib.sha1(name.encode()).hexdigest()[:12] + ".png"
        with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="2000" height="400"><text x="20" y="250" '
                    f'font-family="{FONTS}" font-size="160" fill="#ffffff">{name}</text></svg>')
        subprocess.run(["inkscape", f.name, "--export-area-drawing", "--export-type=png",
                        "--export-filename=" + os.path.join(OUT, png)], check=True, capture_output=True)
        os.unlink(f.name)
        index[name] = png
        print(name, png)
    json.dump(index, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
