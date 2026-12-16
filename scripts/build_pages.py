"""Build the standalone browser version, including only assets for the two active scenes."""

import gzip
import hashlib
import json
import subprocess
from pathlib import Path
from shutil import copyfile, copytree
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUT = ROOT / "build" / "pages"
MODULES = ROOT / "node_modules"


def pack_scene(scene, dest):
    files = {}

    def expand(path):
        root = ET.parse(path).getroot()
        for compiler in root.findall("compiler"):
            compiler.attrib.pop("meshdir", None)
        for asset in root.findall("./asset/*[@file]"):
            source = path.parent / asset.get("file")
            if not source.exists():
                source = path.parent / "meshes" / source.name
            if files.setdefault(source.name, source.resolve()) != source.resolve():
                raise ValueError(f"Ambiguous asset name {source.name}")
            asset.set("file", source.name)
        for element in list(root):
            if element.tag == "include":
                i = list(root).index(element)
                root[i : i + 1] = list(expand(path.parent / element.get("file")))
        return root

    document = expand(ROOT / f"assets/scenes/{scene}_tabletop.xml")
    with ZipFile(dest, "w", ZIP_DEFLATED) as z:
        z.writestr("scene.xml", ET.tostring(document))
        for name, path in files.items():
            z.write(path, name)


def dependencies():
    runtime = MODULES / "pyodide"
    for name in (
        "pyodide.mjs",
        "pyodide.asm.js",
        "python_stdlib.zip",
        "pyodide-lock.json",
    ):
        copyfile(runtime / name, OUT / name)
    wheel = json.loads((runtime / "pyodide-lock.json").read_text())["packages"]["numpy"]
    version = json.loads((runtime / "package.json").read_text())["version"]
    cached = ROOT / "build/deps" / wheel["file_name"]
    cached.parent.mkdir(exist_ok=True)
    if not cached.exists() or hashlib.sha256(cached.read_bytes()).hexdigest() != wheel["sha256"]:
        url = f"https://cdn.jsdelivr.net/pyodide/v{version}/full/{cached.name}"
        subprocess.run(["curl", "--retry", "3", "-fsSL", url, "-o", str(cached)], check=True)
    if hashlib.sha256(cached.read_bytes()).hexdigest() != wheel["sha256"]:
        raise ValueError("NumPy wheel integrity check failed")
    copyfile(cached, OUT / cached.name)
    mujoco = MODULES / "@mujoco/mujoco"
    copyfile(mujoco / "mujoco.js", OUT / "mujoco.js")
    for wasm in (mujoco / "mujoco.wasm", runtime / "pyodide.asm.wasm"):
        (OUT / (wasm.name + ".bin")).write_bytes(gzip.compress(wasm.read_bytes(), mtime=0))
        (OUT / wasm.name).unlink(missing_ok=True)
    for name in ("three.module.min.js", "three.core.min.js"):
        copyfile(MODULES / "three/build" / name, OUT / name)
    copyfile(MODULES / "fflate/esm/browser.js", OUT / "fflate.js")
    copytree(ROOT / "licenses", OUT / "licenses", dirs_exist_ok=True)
    for package in ("fflate", "three"):
        copyfile(MODULES / package / "LICENSE", OUT / f"licenses/{package}.txt")


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in ("preview.css", "console/preview.png", "gripper/preview.png"):
        (OUT / stale).unlink(missing_ok=True)
    dependencies()
    for asset in ("projects.css", "g1.webp", "gripper.webp", "app.js", "style.css"):
        copyfile(WEB / asset, OUT / asset)
    for file in (ROOT / "browser").glob("*.js"):
        copyfile(file, OUT / file.name)
    copyfile(ROOT / "assets/textures/oak.png", OUT / "oak.png")
    with ZipFile(OUT / "controller.zip", "w", ZIP_DEFLATED) as z:
        for name in ("__init__", "controller", "gripper", "hand"):
            z.write(ROOT / f"graspdock/{name}.py", f"graspdock/{name}.py")
        z.write(ROOT / "browser/bridge.py", "mujoco.py")
    home = (WEB / "index.html").read_text().replace("MuJoCo 本地仿真", "MuJoCo 在线仿真")
    template = (
        (WEB / "console.html")
        .read_text()
        .replace('href="/"', 'href="../"')
        .replace("./style.css", "../style.css")
        .replace("./app.js", "../app.js")
        .replace("正在载入本地仿真", "正在加载在线仿真")
    )
    for route, scene in (("console", "inspire"), ("gripper", "dex1")):
        home = home.replace(f'href="/{route}"', f'href="./{route}/"')
        page = OUT / route
        page.mkdir(exist_ok=True)
        pack_scene(scene, page / "model.zip")
        (page / "index.html").write_text(
            template.replace("<body>", f'<body data-simulation="{route}">')
        )
    (OUT / "index.html").write_text(home)
    downloads = [
        "mujoco.wasm.bin",
        "pyodide.asm.wasm.bin",
        "python_stdlib.zip",
        "console/model.zip",
        "gripper/model.zip",
        "controller.zip",
    ]
    downloads.extend(p.name for p in OUT.glob("numpy-*.whl"))
    sizes = {path: (OUT / path).stat().st_size for path in downloads}
    (OUT / "downloads.js").write_text("export default " + json.dumps(sizes) + ";")


if __name__ == "__main__":
    build()
