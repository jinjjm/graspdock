import { load } from "./engine.js";

function fail(error) {
  console.error(error);
  postMessage({ error: String(error) });
}
self.onmessage = async ({ data: route }) => {
  try {
    const { model, data, lookat, advance } = await load(route, (progress) =>
      postMessage({ progress }),
    );
    const fields = [
      "geom_type",
      "geom_size",
      "geom_rgba",
      "geom_group",
      "geom_matid",
      "geom_dataid",
      "mat_rgba",
      "mesh_vert",
      "mesh_vertadr",
      "mesh_vertnum",
      "mesh_face",
      "mesh_faceadr",
      "mesh_facenum",
      "cam_fovy",
      "cam_intrinsic",
      "cam_sensorsize",
    ];
    const scene = Object.fromEntries(fields.map((k) => [k, model[k].slice()]));
    const { mj } = globalThis.simulation;
    scene.tabletop = mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM.value, "tabletop");
    scene.cameras = ["head_d435i", "left_wrist", "right_wrist"].map((name) =>
      mj.mj_name2id(model, mj.mjtObj.mjOBJ_CAMERA.value, name),
    );
    scene.lookat = lookat;
    scene.fovy = model.vis.global.fovy;
    scene.near = model.vis.map.znear * model.stat.extent;
    postMessage(
      { scene },
      fields.map((k) => scene[k].buffer),
    );
    self.onmessage = ({ data: { dt, commands } }) => {
      try {
        const result = advance(dt, JSON.stringify(commands));
        if (!result) {
          postMessage({ idle: true });
          return;
        }
        const frame = { state: JSON.parse(result) };
        for (const k of ["geom_xpos", "geom_xmat", "cam_xpos", "cam_xmat"])
          frame[k] = data[k].slice();
        postMessage(frame);
      } catch (e) {
        fail(e);
      }
    };
  } catch (e) {
    fail(e);
  }
};
