"""Publish the same project cards as the local app, without exposing its server."""

from pathlib import Path
from shutil import copyfile
from string import Template

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUT = ROOT / "build" / "pages"


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    for asset in ("projects.css", "g1.webp", "gripper.webp", "preview.css"):
        copyfile(WEB / asset, OUT / asset)
    home = (WEB / "index.html").read_text(encoding="utf-8")
    template = Template((WEB / "preview.html").read_text(encoding="utf-8"))
    for route, title in (("console", "G1 灵巧手遥操作"), ("gripper", "G1 双指夹爪遥操作")):
        link = f'href="/{route}"'
        if home.count(link) != 1:
            raise ValueError(f"Missing or duplicate console link: {route}")
        home = home.replace(link, f'href="./{route}/"')
        page = OUT / route
        page.mkdir(exist_ok=True)
        copyfile(ROOT / "docs" / f"{route}.png", page / "preview.png")
        (page / "index.html").write_text(
            template.substitute(route=route, title=title), encoding="utf-8"
        )
    (OUT / "index.html").write_text(home, encoding="utf-8")


if __name__ == "__main__":
    build()
