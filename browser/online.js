import { makeRenderer } from "./render.js";

export function start(route, canvases, display) {
  const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
  const conn = document.querySelector("#conn"),
    note = document.querySelector("#note");
  const overlay = document.createElement("div");
  overlay.className = "loading";
  canvases[0].parentNode.append(overlay);
  const pending = [];
  let draw,
    last = 0,
    stopped = false,
    busy = false;
  function progress(text) {
    overlay.textContent = note.textContent = text;
    conn.textContent = "正在加载";
  }
  function fail(error) {
    if (stopped) return;
    stopped = true;
    worker.terminate();
    console.error(error);
    overlay.textContent = note.textContent =
      "在线仿真加载失败，请检查网络和 WebGL 2 支持后刷新重试。";
    overlay.hidden = false;
    conn.textContent = "仿真不可用";
    conn.className = "stat bad";
    document.querySelector("#controls").disabled = true;
  }
  function request() {
    if (!draw || stopped || busy) return;
    const now = performance.now();
    const dt = last ? Math.min(0.32, (now - last) / 1000) : 0.001;
    last = now;
    busy = true;
    worker.postMessage({ dt, commands: pending.splice(0) });
  }
  function loop(now) {
    if (stopped) return;
    if (!document.hidden && now - last >= 32) request();
    requestAnimationFrame(loop);
  }
  document.addEventListener("visibilitychange", () => {
    last = 0;
  });
  worker.onerror = fail;
  worker.onmessage = async ({ data: frame }) => {
    try {
      if (frame.error) return fail(frame.error);
      if (frame.progress) return progress(frame.progress);
      if (frame.scene) {
        progress("生成四路实时画面…");
        draw = await makeRenderer(frame.scene, canvases);
        request();
        requestAnimationFrame(loop);
        return;
      }
      busy = false;
      if (frame.state) {
        draw(frame);
        overlay.hidden = true;
        conn.textContent = "在线仿真已就绪";
        conn.className = "stat";
        display(frame.state);
      }
      if (pending.length) request();
    } catch (e) {
      fail(e);
    }
  };
  progress("启动在线仿真，首次加载需要下载模型…");
  worker.postMessage(route);
  return (command) => {
    if (command.op === "stop" || command.op === "reset") pending.length = 0;
    pending.push(command);
    request();
  };
}
