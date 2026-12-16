// Both local and online versions use the same Python robot and contact controllers.
import loadMujoco from "./mujoco.js";
import { unzipSync } from "./fflate.js";
import { loadPyodide } from "./pyodide.mjs";

async function download(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw Error(path + " " + response.status);
  return new Uint8Array(await response.arrayBuffer());
}

async function python() {
  const py = await loadPyodide({ indexURL: new URL("./", import.meta.url).href });
  await py.loadPackage("numpy");
  return py;
}

export async function load(route, progress) {
  progress("加载 MuJoCo、Python 和机器人模型…");
  const [mj, py, assets, code] = await Promise.all([
    loadMujoco(),
    python(),
    download(route + "/model.zip"),
    download("controller.zip"),
  ]);
  progress("编译机器人与桌面场景…");
  // Mount the bundle in Emscripten's in-memory filesystem. Bulk writes
  // avoid converting millions of STL bytes through individual VFS bindings.
  const files = unzipSync(assets);
  for (const [name, bytes] of Object.entries(files)) mj.FS.writeFile("/" + name, bytes);
  const model = mj.MjModel.from_xml_path("/scene.xml");
  for (const name of Object.keys(files)) mj.FS.unlink("/" + name);
  const step = (data, count) => {
    for (let i = 0; i < count; i++) mj.mj_step(model, data);
  };
  globalThis.simulation = { model, mj, step };
  py.unpackArchive(code, "zip");
  py.globals.set("gripper", route === "gripper");
  progress("初始化关节、相机和接触反馈…");
  py.runPython(`
import json
from graspdock.controller import Robot
from graspdock.gripper import GripperRobot
robot = GripperRobot() if gripper else Robot()

def advance(elapsed, commands):
    for command in json.loads(commands):
        robot.command(command)
    # Slow renderers may need several native controller ticks per displayed frame.
    while elapsed > 0.1:
        robot.tick(0.1)
        elapsed -= 0.1
    if elapsed > 0.0005:
        robot.tick(elapsed)
    if not robot.dirty:
        return None
    robot.dirty = False
    return json.dumps(robot.state(), ensure_ascii=False)
`);
  const advance = py.globals.get("advance");
  const data = py.runPython("robot.d.raw");
  const lookat = JSON.parse(py.runPython("json.dumps(list(robot.lookat))"));
  return { model, data, lookat, advance };
}
