import * as T from "./three.module.min.js";

const rad = Math.PI / 180;
function geometry(m, i) {
  const [x, y, z] = m.geom_size.subarray(3 * i, 3 * i + 3);
  switch (m.geom_type[i]) {
    case 0:
      return new T.PlaneGeometry(150, 150);
    case 2:
      return new T.SphereGeometry(x, 40, 24);
    case 5:
      return new T.CylinderGeometry(x, x, 2 * y, 40).rotateX(Math.PI / 2);
    case 6:
      return new T.BoxGeometry(2 * x, 2 * y, 2 * z);
    case 7: {
      const k = m.geom_dataid[i],
        v = 3 * m.mesh_vertadr[k],
        f = 3 * m.mesh_faceadr[k];
      const g = new T.BufferGeometry();
      g.setAttribute(
        "position",
        new T.BufferAttribute(m.mesh_vert.subarray(v, v + 3 * m.mesh_vertnum[k]), 3),
      );
      g.setIndex(
        new T.BufferAttribute(new Uint32Array(m.mesh_face.buffer, 4 * f, 3 * m.mesh_facenum[k]), 1),
      );
      g.computeVertexNormals();
      return g;
    }
    default:
      throw Error("Unsupported geometry " + m.geom_type[i]);
  }
}

function transform(obj, positions, rotations, index) {
  obj.position.fromArray(positions, 3 * index);
  const r = rotations.subarray(index * 9, index * 9 + 9);
  obj.quaternion.setFromRotationMatrix(
    matrix.set(r[0], r[1], r[2], 0, r[3], r[4], r[5], 0, r[6], r[7], r[8], 0, 0, 0, 0, 1),
  );
}
const matrix = new T.Matrix4();

export async function makeRenderer(m, canvases) {
  const renderer = new T.WebGLRenderer({ antialias: true });
  renderer.setSize(1296, 908, false);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  const scene = new T.Scene();
  scene.background = new T.Color(0x70879d);
  const sky = new T.HemisphereLight(0xf6faff, 0xd0ddf0, 1.65);
  sky.position.set(0, 0, 1);
  const key = new T.DirectionalLight(0xfff8ed, 2.2);
  key.position.set(1.7, -1.1, 3.5);
  key.target.position.set(0.22, 0, 0.6);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, {
    left: -1.15,
    right: 1.15,
    top: 1.15,
    bottom: -1.15,
    near: 0.5,
    far: 6,
  });
  key.shadow.normalBias = 0.002;
  key.shadow.bias = -0.0002;
  const fill = new T.DirectionalLight(0xe2ecff, 1.1);
  fill.position.set(-1, 1, 1.5);
  scene.add(sky, key, key.target, fill);
  const grain = await new T.TextureLoader().loadAsync(new URL("oak.png", import.meta.url).href);
  grain.colorSpace = T.SRGBColorSpace;
  const meshes = [];
  m.geom_type.forEach((type, i) => {
    if (m.geom_group[i] === 3 || !m.geom_rgba[i * 4 + 3]) return;
    const mat = m.geom_matid[i],
      off = 4 * (mat < 0 ? i : mat);
    const [r, g, b, a] = (mat < 0 ? m.geom_rgba : m.mat_rgba).subarray(off, off + 4);
    const wood = i === m.tabletop;
    const material = new T.MeshPhongMaterial({
      color: new T.Color().setRGB(r, g, b, T.SRGBColorSpace),
      map: wood ? grain : null,
      transparent: a < 1,
      opacity: a,
      depthWrite: a === 1,
      shininess: 28,
      specular: new T.Color(type === 7 ? 0x373b42 : 0x191919),
    });
    const mesh = new T.Mesh(geometry(m, i), material);
    mesh.castShadow = type !== 0;
    mesh.receiveShadow = true;
    meshes.push([i, mesh]);
    scene.add(mesh);
  });
  const orbit = new T.PerspectiveCamera(m.fovy, 1296 / 608, m.near, 90);
  orbit.up.set(0, 0, 1);
  const fixed = m.cameras.map((i) => {
    const cam = new T.PerspectiveCamera(m.cam_fovy[i], 432 / 300, m.near, 90);
    // Match the principal point offset used in Robot.depth.
    const [fx, fy, px, py] = m.cam_intrinsic.subarray(i * 4, i * 4 + 4);
    if (m.cam_sensorsize[i * 2 + 1]) {
      const p = cam.projectionMatrix.elements;
      p[8] = (p[0] * px) / fx;
      p[9] = (-p[5] * py) / fy;
      cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
    }
    return cam;
  });
  const contexts = canvases.map((c) => c.getContext("2d", { alpha: false }));
  return (frame) => {
    for (const [i, mesh] of meshes) transform(mesh, frame.geom_xpos, frame.geom_xmat, i);
    const [az, el, distance] = frame.state.view;
    const [x, y, z] = m.lookat,
      r = distance * Math.cos(rad * el);
    orbit.position.set(
      x - r * Math.cos(rad * az),
      y - r * Math.sin(rad * az),
      z - distance * Math.sin(rad * el),
    );
    orbit.lookAt(x, y, z);
    renderer.shadowMap.needsUpdate = true;
    renderer.setScissorTest(true);
    const draw = (cam, x, y, w, h) => {
      renderer.setViewport(x, y, w, h);
      renderer.setScissor(x, y, w, h);
      renderer.render(scene, cam);
    };
    draw(orbit, 0, 300, 1296, 608);
    fixed.forEach((cam, i) => {
      transform(cam, frame.cam_xpos, frame.cam_xmat, m.cameras[i]);
      draw(cam, 432 * i, 0, 432, 300);
    });
    contexts.forEach((ctx, i) => {
      const { width, height } = ctx.canvas;
      ctx.drawImage(
        renderer.domElement,
        i ? (i - 1) * 432 : 0,
        i ? 608 : 0,
        width,
        height,
        0,
        0,
        width,
        height,
      );
    });
  };
}
