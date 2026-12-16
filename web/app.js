const $ = (id) => document.getElementById(id),
  all = (q) => [...document.querySelectorAll(q)];
const onlineRoute = document.body.dataset.simulation;
const gripper = onlineRoute ? onlineRoute === "gripper" : location.pathname === "/gripper";
const toolPoint = gripper ? "夹爪中心" : "掌心";
const homeView = gripper ? [120, -28, 1.65] : [119, -18, 2.32];
const paths = {
  reset: "M3 4v6h6 M3 10a9 9 0 1 1 2 8",
  stop: "M8 2h8l6 6v8l-6 6H8l-6-6V8Z M9 9h6v6H9Z",
  control: "M3 6h5m4 0h9M3 18h9m4 0h5 M8 4h4v4H8Z M12 16h4v4h-4Z",
  hand: "M6 13V6a1.6 1.6 0 0 1 3.2 0v5-7.5a1.6 1.6 0 0 1 3.2 0V11 5a1.6 1.6 0 0 1 3.2 0v6-3a1.6 1.6 0 0 1 3.2 0v7a7 7 0 0 1-12 5l-5-7c-1-2 1-3 2.5-1L6 14Z",
  cube: "M12 2 22 7.5v10L12 23 2 17.5v-10Z M2 7.5 12 13 22 7.5M12 13v10",
  cam: "M3 6h4l2-3h6l2 3h4v14H3Z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  expand: "M4 10V4h6m4 0h6v6M4 14v6h6m4 0h6v-6",
  shrink: "M10 4v6H4m10-6v6h6M10 20v-6H4m10 6v-6h6",
  mark: "M2 12h6m8 0h6M12 2v6m0 8v6M12 12h.1",
  depth: "M3 6v12m18-12v12M6 12h12m-9-3-3 3 3 3m6-6 3 3-3 3",
  orbit: "M3 10a10 5 0 1 0 3-2M2 5l1 5 5-1M12 4v16",
};
if (gripper) {
  document.body.classList.add("gripper");
  document.title = "GraspDock · G1 Dex1-1 夹爪遥操作台";
  document.querySelector("h1").textContent = "G1 夹爪遥操作台";
  document.querySelector(".tag").textContent = "MuJoCo  /  Dex1-1 双指夹爪";
  paths.hand = "M9 3h6v4H9zM4 7h16v4H4zM5 11v9h3v-5m11-4v9h-3v-5";
  $("left").lastChild.textContent = "左爪";
  $("right").lastChild.textContent = "右爪";
  document.querySelector("#grasp h3").textContent = "夹爪开口";
  $("steps").setAttribute("aria-label", "开口步长");
  all("#steps button").forEach((b, i) => (b.textContent = [1, 5, 10][i] + " mm"));
  $("aperture").hidden = false;
  $("digits").remove();
  $("fingerHelp").remove();
  $("jawHelp").hidden = false;
  document.querySelector("#tactile h3").innerHTML = "夹指接触力 <small>N</small>";
} else {
  $("aperture").remove();
  $("demo").remove();
}
const icon = (n) =>
  '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + paths[n] + '"/></svg>';
all("[data-i]").forEach((e) => (e.outerHTML = icon(e.dataset.i)));
const views = ["整体视角", "头部相机", "左腕相机", "右腕相机"];
views.forEach((name, i) => {
  const card = document.createElement("article");
  card.innerHTML =
    '<div class="row bar">' +
    icon(i ? "cam" : "cube") +
    "<h3>" +
    name +
    '</h3><span class="camno">' +
    ["", "D435i", "L", "R"][i] +
    '</span><div class="grow"></div>' +
    (i
      ? '<span class="stat off" id="s' + i + '">连接中</span>'
      : '<small class="label">' +
        icon("orbit") +
        '拖动旋转 · 滚轮缩放</small><button id="home" class="icon" title="恢复视角">' +
        icon("reset") +
        "</button>") +
    '<button class="icon zoom" title="放大画面">' +
    icon("expand") +
    '</button></div><div class="frame"><canvas width="' +
    (i ? 432 : 1296) +
    '" height="' +
    (i ? 300 : 608) +
    '" aria-label="' +
    name +
    '"></canvas>' +
    (i ? '<div class="cross">' + icon("mark") + "</div>" : "") +
    "</div>" +
    (i
      ? '<footer><span class="metric" id="depth' +
        i +
        '"></span>' +
        (i > 1 ? '<span class="metric" id="ball' + i + '"></span>' : "") +
        "</footer>"
      : "");
  $("wall").append(card);
  const zoom = card.querySelector(".zoom");
  zoom.onclick = () => {
    const big = card.classList.toggle("big");
    zoom.innerHTML = icon(big ? "shrink" : "expand");
    zoom.title = big ? "恢复四画面" : "放大画面";
  };
});
const canvases = all("canvas"),
  orbit = canvases[0],
  cards = all("article");
orbit.id = "orbit";
function pointSize(c) {
  return Math.min(c.clientWidth / 432, c.clientHeight / 300);
}
function mark(i) {
  if (!state) return;
  const c = canvases[i + 1],
    cross = c.nextElementSibling,
    [x, y] = state.points[i],
    scale = pointSize(c);
  cross.style.left = c.clientWidth / 2 + x * 216 * scale + "px";
  cross.style.top = c.clientHeight / 2 + y * 150 * scale + "px";
}
canvases.slice(1).forEach((c, i) => {
  c.title = "点击测距 · 双击回到中心";
  const pick = (x, y) =>
    send({ op: "point", camera: ["head_d435i", "left_wrist", "right_wrist"][i], x, y });
  c.onclick = (e) => {
    const scale = pointSize(c),
      x = (e.offsetX - c.clientWidth / 2) / (216 * scale),
      y = (e.offsetY - c.clientHeight / 2) / (150 * scale);
    if (Math.max(Math.abs(x), Math.abs(y)) <= 1) pick(x, y);
  };
  c.ondblclick = () => pick(0, 0);
  new ResizeObserver(() => mark(i)).observe(c);
});
let hand = 0,
  rotating = false,
  state = null,
  drag = null,
  view = [...homeView],
  latest = 0,
  seq = 0;
const keys = ["QWEASD", "UIOJKL"],
  gripKeys = ["ZXCV", "NM,."],
  axes = ["roll", "pitch", "yaw"];
const moves = [
  ["上升", "z", 1],
  ["前进", "x", 1],
  ["下降", "z", -1],
  ["左移", "y", 1],
  ["后退", "x", -1],
  ["右移", "y", -1],
];
const turns = [
  ["左滚", 0, -1],
  ["抬腕", 1, -1],
  ["右滚", 0, 1],
  ["左偏", 2, 1],
  ["压腕", 1, 1],
  ["右偏", 2, -1],
];
const side = (i) => (i ? "right" : "left");
const stepSizes = [
  [1, 5, 10, 25],
  [1, 5, 10],
];
const selectedSteps = [2, 1];
function poseReadout() {
  const current = state?.hands[hand];
  const labels = rotating ? ["滚转", "俯仰", "偏航"] : ["X", "Y", "Z"];
  const values = rotating ? current?.wrist : current?.xyz;
  document.querySelector(".pos").title = rotating
    ? "手腕目标关节角，单位度"
    : toolPoint + "参考点在世界坐标系的位置，单位毫米";
  all(".pos i").forEach((el, i) => (el.textContent = labels[i]));
  all(".num").forEach(
    (el, i) => (el.textContent = values ? values[i].toFixed(1) + (rotating ? "°" : "") : "—"),
  );
}
function pad() {
  poseReadout();
  const mode = Number(rotating);
  const unit = rotating ? "°" : " mm";
  $("translate").setAttribute("aria-pressed", String(!rotating));
  $("rotate").setAttribute("aria-pressed", String(rotating));
  $("step").innerHTML = stepSizes[mode]
    .map(
      (v, i) =>
        '<button aria-pressed="' + (selectedSteps[mode] === i) + '">' + v + unit + "</button>",
    )
    .join("");
  all("#step button").forEach(
    (b, i) =>
      (b.onclick = () => {
        selectedSteps[mode] = i;
        pad();
      }),
  );
  $("mode").textContent =
    (rotating ? "手腕旋转" : "末端平移") + " · 每次 " + stepSizes[mode][selectedSteps[mode]] + unit;
  $("pad").classList.toggle("turn", rotating);
  $("pad").innerHTML = (rotating ? turns : moves)
    .map(([label]) => "<button>" + label + "</button>")
    .join("");
  all("#pad button").forEach((b, j) => (b.onclick = () => jog(j, rotating)));
}
$("translate").onclick = () => {
  rotating = false;
  pad();
};
$("rotate").onclick = () => {
  rotating = true;
  pad();
};
function selectHand(i) {
  hand = i;
  for (let j = 0; j < 2; j++) {
    cards[2 + j].classList.toggle("focus", j === i);
    $(side(j)).classList.toggle("on", j === i);
    $(side(j)).setAttribute("aria-pressed", String(j === i));
  }
  pad();
  if (state) display(state);
}
$("left").onclick = () => selectHand(0);
$("right").onclick = () => selectHand(1);
selectHand(0);
const clamp = (x, min, max) => Math.min(max, Math.max(min, x));
let ws, onlineSend;
function send(msg) {
  if (onlineSend) return onlineSend(msg);
  if (ws?.readyState === 1) ws.send(JSON.stringify(msg));
}
function move(msg) {
  if (state?.enabled && !$("controls").disabled) send({ side: side(hand), ...msg });
}
function jog(j, rotate) {
  const mode = Number(rotate);
  const step = stepSizes[mode][selectedSteps[mode]];
  const [, axis, sign] = (rotate ? turns : moves)[j];
  const b = $("pad").children[j];
  b.classList.add("pressed");
  setTimeout(() => b.classList.remove("pressed"), 140);
  if (rotate)
    move({
      op: "wrist",
      axis: axes[axis],
      delta: sign * step,
    });
  else move({ op: "move", axis, mm: sign * step });
}
const handAxes = gripper ? [] : ["curl", "flex", "oppose", "thumb"];
let amount = 5;
all("#steps button").forEach(
  (b) =>
    (b.onclick = () => {
      amount = parseInt(b.textContent);
      all("#steps button").forEach((x) => x.classList.toggle("on", x === b));
    }),
);
function adjust(axis, sign) {
  move({ op: "synergy", axis, delta: sign * amount });
}
handAxes.forEach((id, i) => {
  const label = ["四指弯曲", "指尖内扣", "拇指对掌", "拇指弯曲"][i];
  const row = document.createElement("div");
  row.className = "mix";
  row.innerHTML =
    '<label for="' +
    id +
    '">' +
    label +
    '</label><button aria-label="减少' +
    label +
    '">−</button><input id="' +
    id +
    '" type="range" min="0" max="100" value="0"><button aria-label="增加' +
    label +
    '">+</button><output id="' +
    id +
    'Out"></output>';
  row.querySelectorAll("button").forEach((b, j) => (b.onclick = () => adjust(id, j ? 1 : -1)));
  $("mixers").append(row);
});
const digitNames = ["食指", "中指", "小指", "无名指", "拇指"],
  order = gripper ? [] : [4, 0, 1, 3, 2];
if (gripper) {
  $("readings").innerHTML =
    '<div id="f0">夹指 1<b>0.0</b></div><div id="f1">夹指 2<b>0.0</b></div>';
  $("narrow").onclick = () => move({ op: "gap", delta: -amount });
  $("widen").onclick = () => move({ op: "gap", delta: amount });
  all("[data-object]").forEach((button) => {
    button.onclick = () => send({ op: "pick", object: button.dataset.object });
  });
}
order.forEach((i) => {
  $("readings").insertAdjacentHTML(
    "beforeend",
    '<div id="f' + i + '">' + digitNames[i] + "<b>0.0</b></div>",
  );
  const labels = i === 4 ? ["对掌", "屈伸", "中节", "末节"] : ["近节", "末节"];
  labels.forEach((name, k) => {
    const j = 2 * i + k,
      min = i === 4 && k < 2 ? -5 : 0,
      max = i === 4 ? [74, 34, 45, 68][k] : 97;
    $("joints").insertAdjacentHTML(
      "beforeend",
      '<label class="range">' +
        digitNames[i] +
        name +
        '<input type="range" min="' +
        min +
        '" max="' +
        max +
        '" value="0" id="joint' +
        j +
        '"><output></output></label>',
    );
  });
});
function grip(j) {
  move({ op: ["close", "hold", "freeze", "open"][j] });
}
all("#actions button").forEach((b, j) => (b.onclick = () => grip(j)));
$("experiment").onchange = () => send({ op: "mode", debug: $("experiment").value === "debug" });
$("center").onclick = () => move({ op: "waist", value: 0 });
$("pick").onclick = () => {
  selectHand(0);
  send({ op: "pick" });
};
$("stop").onclick = () => send({ op: "stop" });
$("enable").onclick = () => send({ op: "enable", value: !state?.enabled });
$("reset").onclick = () => {
  rotating = false;
  pad();
  view = [...homeView];
  send({ op: "reset" });
};
$("guide").onclick = () => $("help").showModal();
$("dismiss").onclick = () => $("help").close();
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    send({ op: "stop" });
    return;
  }
  if (
    $("help").open ||
    e.ctrlKey ||
    e.metaKey ||
    e.altKey ||
    e.isComposing ||
    $("controls").disabled
  )
    return;

  const c = e.code.startsWith("Key") ? e.code.slice(3) : { Comma: ",", Period: "." }[e.code];
  if (!gripper && !e.repeat && /^Digit[1-4]$/.test(e.code)) {
    e.preventDefault();
    adjust(handAxes[Number(e.code.at(-1)) - 1], e.shiftKey ? -1 : 1);
  }
  if (!c || e.repeat) return;
  for (let i = 0; i < 2; i++) {
    const j = keys[i].indexOf(c),
      k = gripKeys[i].indexOf(c);
    if (j < 0 && k < 0) continue;
    e.preventDefault();
    if (i !== hand) selectHand(i);
    if (j >= 0) {
      rotating = e.shiftKey;
      pad();
      jog(j, rotating);
    } else grip(k);
  }
});

window.addEventListener("blur", () => {
  drag = null;
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) send({ op: "enable", value: false });
});
let viewPending = false;
function updateView() {
  if (viewPending) return;
  viewPending = true;
  requestAnimationFrame(() => {
    viewPending = false;
    send({ op: "view", az: view[0], el: view[1], dist: view[2] });
  });
}
orbit.onpointerdown = (e) => {
  drag = [e.clientX, e.clientY, ...view];
  orbit.setPointerCapture(e.pointerId);
};
orbit.onpointermove = (e) => {
  if (!drag) return;
  view = [
    (drag[2] - (e.clientX - drag[0]) * 0.4) % 360,
    clamp(drag[3] - (e.clientY - drag[1]) * 0.32, -89, 5),
    view[2],
  ];
  updateView();
};
orbit.onlostpointercapture = orbit.onpointercancel = orbit.onpointerup = () => (drag = null);
orbit.addEventListener(
  "wheel",
  (e) => {
    e.preventDefault();
    view[2] = clamp(view[2] * Math.exp(e.deltaY * 0.001), 0.38, 4.8);
    updateView();
  },
  { passive: false },
);
$("home").onclick = orbit.ondblclick = () => {
  view = [...homeView];
  updateView();
};
function drawRange(id, v) {
  const input = $(id);
  if (!input.matches(":active")) input.value = v;
  else v = +input.value;
  input.style.setProperty("--pct", (100 * (v - input.min)) / (input.max - input.min) + "%");
  const out = $(id + "Out") || input.nextElementSibling;
  out.textContent = id === "gap" ? v.toFixed(1) + " mm" : v + (handAxes.includes(id) ? "%" : "°");
}
all("input").forEach((input) => {
  const id = input.id;
  input.oninput = () => {
    drawRange(id, +input.value);
    if (id.startsWith("joint")) move({ op: "joint", joint: +id.slice(5), value: +input.value });
    else
      move({
        op: handAxes.includes(id) ? "synergy" : axes.includes(id) ? "wrist" : id,
        axis: id,
        value: +input.value,
      });
  };
  input.onpointerup = () =>
    setTimeout(() => {
      if (state) display(state);
    }, 170);
});
function display(s) {
  if (gripper && s.picking && s.pickSide !== hand) {
    selectHand(s.pickSide);
    return;
  }
  const h = s.hands[hand];
  $("controls").disabled = !s.enabled || s.picking;
  $("pick").disabled = !s.enabled || s.picking || s.picking === undefined;
  $("pick").textContent = s.picking ? s.task : "抓红球入盒";
  $("enable").setAttribute("aria-checked", String(s.enabled));
  $("switchText").textContent = s.enabled ? "控制开启" : s.paused ? "恢复仿真" : "开启控制";
  poseReadout();
  axes.forEach((a, i) => drawRange(a, h.wrist[i]));
  drawRange("waist", s.waist);
  $("experiment").disabled = s.picking;
  $("experiment").value = s.debug ? "debug" : "manual";
  $("pick").hidden = gripper || !s.debug;
  if (gripper) {
    $("demo").hidden = !s.debug;
    $("progress").textContent = s.picking ? s.task : "";
    all("[data-object]").forEach((button) => (button.disabled = !s.enabled || s.picking));
  }
  $("anglesValue").textContent = h.wrist.map(Math.round).join("° / ") + "°";
  const f = h.feedback;
  if (gripper) {
    drawRange("gap", f.targetGap);
    $("measured").textContent = f.gap.toFixed(1) + " mm";
  } else {
    f.values.forEach((v, i) => drawRange(handAxes[i], v));
    f.joints.forEach((v, i) => {
      drawRange("joint" + i, v);
      $("joint" + i).title = "实测 " + f.actual[i] + "°";
    });
  }
  f.force.forEach((v, i) => {
    const e = $("f" + i);
    e.querySelector("b").textContent = v.toFixed(1);
    e.classList.toggle("touch", v >= 0.1);
  });
  $("holdHand").classList.toggle("active", f.mode === "hold");
  $("contact").textContent = f.label;
  $("contact").classList.toggle("warn", /丢失|受阻|缺少|未达|障碍/.test(f.label));
  $("touchState").textContent = f.opposed
    ? "对向接触"
    : f.force.some((v) => v > 0.1)
      ? "单侧接触"
      : "无外部接触";
  $("slip").textContent = "滑速 " + (f.slip == null ? "—" : f.slip + " mm/s");
  $("slip").classList.toggle("warn", f.slip > 5);
  const note = s.paused
    ? "仿真已急停，开启控制可继续"
    : !s.enabled
      ? "控制已锁定，点击开关解锁"
      : s.task || h.reason || toolPoint + "坐标单位 mm · 点击相机画面测距";
  $("note").textContent = note;
  $("note").classList.toggle("alert", !!h.reason || !s.enabled);
  s.status.forEach((st, i) => {
    const el = $("s" + (i + 1));
    el.textContent = st;
    el.className =
      "stat " +
      ({ 执行中: "busy", 超出范围: "warn", 已急停: "bad", 接触受限: "warn", 已锁定: "off" }[st] ||
        "");
    mark(i);
    const [obj, cm] = s.depth[i];
    $("depth" + (i + 1)).innerHTML =
      icon("depth") + obj + (cm == null ? "" : " <b>" + cm.toFixed(1) + " cm</b>");
    if (i === 0) return;
    const elDist = $("ball" + (i + 1));
    elDist.hidden = !s.debug;
    const { nearest, cm: distance } = s.hands[i - 1].feedback;
    elDist.textContent = s.debug
      ? toolPoint + "至" + ["红球", "水瓶", "长方体"][nearest] + " " + distance.toFixed(1) + " cm"
      : "";
  });
}
function connect() {
  if (location.protocol === "file:") {
    $("note").textContent = "请在项目根目录运行 uv run graspdock";
    return;
  }
  ws = new WebSocket("ws://" + location.host + (gripper ? "/stream/gripper" : "/stream"));
  ws.binaryType = "arraybuffer";
  ws.onclose = () => {
    $("conn").className = "stat bad";
    $("conn").textContent = "连接中断";
    $("ping").textContent = "";
    $("experiment").disabled = true;
    $("pick").disabled = true;
    all("[data-object]").forEach((button) => (button.disabled = true));
    $("controls").disabled = true;
    $("note").textContent = "连接已断开，重连后将重新初始化场景";
    all(".bar .stat").forEach((e) => {
      e.textContent = "离线";
      e.className = "stat bad";
    });
    setTimeout(connect, 1600);
  };
  ws.onmessage = async (e) => {
    if (typeof e.data === "string") {
      $("ping").textContent = Math.round(performance.now() - JSON.parse(e.data).at) + " ms";
      return;
    }
    const n = ++seq,
      buf = new Uint8Array(e.data),
      end = buf.indexOf(10);
    const s = JSON.parse(new TextDecoder().decode(buf.subarray(0, end)));
    const img = await createImageBitmap(new Blob([buf.subarray(end + 1)], { type: "image/jpeg" }));
    if (n > latest) {
      latest = n;
      $("conn").className = "stat";
      $("conn").textContent = "本地仿真已连接";
      canvases.forEach((c, i) =>
        c
          .getContext("2d")
          .drawImage(
            img,
            i ? (i - 1) * 432 : 0,
            i ? 608 : 0,
            c.width,
            c.height,
            0,
            0,
            c.width,
            c.height,
          ),
      );
      state = s;
      display(s);
    }
    img.close();
  };
}
if (onlineRoute) {
  import("./online.js")
    .then(({ start }) => {
      onlineSend = start(onlineRoute, canvases, (s) => {
        state = s;
        display(s);
      });
    })
    .catch((err) => {
      console.error(err);
      $("conn").textContent = "加载失败";
      $("note").textContent = "在线仿真加载失败，请刷新重试";
    });
} else {
  connect();
  setInterval(() => send({ op: "ping", at: performance.now() }), 650);
}
