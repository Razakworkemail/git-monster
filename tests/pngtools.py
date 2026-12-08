"""Turn SVG/HTML into PNG using headless Chrome (only used for screenshots, not by the game)."""
import os
import subprocess
import tempfile

CHROME = "google-chrome"


def html_to_png(html, out_png, width, height):
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(html)
        path = f.name
    subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={width},{height}", "--force-device-scale-factor=2",
                    f"--screenshot={out_png}", "file://" + path],
                   check=True, capture_output=True, timeout=60)
    os.unlink(path)


def svg_to_png(svg, out_png, width, height):
    html = f"<html><body style='margin:0;background:#12132b'>{svg}</body></html>"
    html_to_png(html, out_png, width, height)
