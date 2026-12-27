"""Regenerate Human Mouse icon files from assets/icon.svg.

Needs PySide6 and Pillow. Builds do not run this script; the generated
PNG, ICO, and ICNS files are committed under human_mouse/assets.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "human_mouse" / "assets"
SVG = ASSETS / "icon.svg"


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    del app

    renderer = QSvgRenderer(str(SVG))
    if not renderer.isValid():
        raise SystemExit(f"Could not read {SVG}")

    def render(size: int) -> Image.Image:
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter)
        painter.end()
        data = image.constBits().tobytes()
        return Image.frombuffer("RGBA", (size, size), data, "raw", "BGRA", 0, 1).copy()

    master = render(1024)
    master.resize((512, 512), Image.Resampling.LANCZOS).save(ASSETS / "icon.png")

    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ASSETS / "icon.ico", format="ICO", sizes=ico_sizes)

    icns_sizes = [(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)]
    master.save(ASSETS / "icon.icns", format="ICNS", sizes=icns_sizes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
