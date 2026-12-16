// Both local and online versions use the same Python robot and contact controllers.
import loadMujoco from "./mujoco.js";
import sizes from "./downloads.js";
import { gunzipSync, unzipSync } from "./fflate.js";
import { loadPyodide } from "./pyodide.mjs";

// Pages serves WASM without compression. Fetch each required asset once in this
// dedicated worker, then serve it from memory to the two runtime loaders.
async function preload(route, progress) {
  const paths = Object.keys(sizes).filter((p) => !p.includes("/") || p.startsWith(route + "/"));
  const total = paths.reduce((n, path) => n + sizes[path], 0);
  let received = 0,
    percent = -1;
  const resources = new Map();
  await Promise.all(
    paths.map(async (path) => {
      const url = new URL(path, import.meta.url);
      const response = await fetch(url);
      if (!response.ok) throw Error(path + " " + response.status);
      const reader = response.body.getReader();
      const bytes = new Uint8Array(sizes[path]);
      let pos = 0;
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        bytes.set(value, pos);
        pos += value.length;
        received += value.length;
        const pct = Math.floor((100 * received) / total);
        if (pct !== percent) {
          percent = pct;
          progress(
            "加载仿真环境与模型 · " +
              pct +
              "%  (" +
              (received / 1048576).toFixed(1) +
              " / " +
              (total / 1048576).toFixed(1) +
              " MB)",
          );
        }
      }
      if (pos !== bytes.length) throw Error("Incomplete download: " + path);
      const wasm = path.endsWith(".wasm.bin");
      resources.set(wasm ? path.slice(0, -4) : path, wasm ? gunzipSync(bytes) : bytes);
    }),
  );
  return resources;
}

async function runtimes(resources) {
  const original = self.fetch;
  // Only intercept these exact same-origin asset URLs during initialization.
  const files = new Map(
    [...resources].map(([name, bytes]) => [new URL(name, import.meta.url).href, bytes]),
  );
  self.fetch = async (input, options) => {
    const url = input instanceof Request ? input.url : new URL(input, import.meta.url).href;
    if (!files.has(url)) return original(input, options);
    return new Response(files.get(url), {
      headers: {
        "Content-Type": url.endsWith(".wasm") ? "application/wasm" : "application/octet-stream",
      },
    });
  };
  try {
    return await Promise.all([loadMujoco(), python()]);
  } finally {
    self.fetch = original;
  }
}

async function python() {
  const py = await loadPyodide({ indexURL: new URL("./", import.meta.url).href });
  await py.loadPackage("numpy");
  return py;
}

export async function load(route, progress) {
  progress("加载 MuJoCo、Python 和机器人模型…");
  const resources = await preload(route, progress);
  progress("启动 MuJoCo 和 Python…");
  const [mj, py] = await runtimes(resources);
  const assets = resources.get(route + "/model.zip"),
    code = resources.get("controller.zip");
  resources.clear();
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
