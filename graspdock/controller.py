"""Simulation state and motion control for the fixed-base G1."""

import io
import json

import mujoco as mj
import numpy as np

from . import ROOT
from .hand import Hand

SCENE = ROOT / "assets" / "scenes" / "inspire_tabletop.xml"
CAMERAS = ("head_d435i", "left_wrist", "right_wrist")
SIDES = ("left", "right")
OBJECTS = ("ball_red", "bottle", "block")
HOME = [119.0, -18.0, 2.32]


def number(x, limit):
    x = float(x)
    if not abs(x) <= limit:
        raise ValueError
    return x


class Robot:
    scene = SCENE
    home_view = HOME
    lookat = (0.225, 0, 0.565)
    hand_rate = 2.7
    open_target = 0.0
    hand_controls = ("joint", "synergy")
    home_arm = (0.10, 0.74, 0.10, -0.55, 0, 0.81, -0.39)

    def setup_hands(self, m):
        assert np.array_equal(m.actuator_trnid[:, 0], np.arange(41))
        self.ctrl_for_joint = np.arange(m.nu)
        return [Hand(m, side, self.hand(i)) for i, side in enumerate(("L", "R"))]

    def __init__(self):
        self.m = m = mj.MjModel.from_xml_path(str(self.scene))
        self.debug = False
        self.hands = self.setup_hands(m)
        m.vis.quality.shadowsize = 1536
        m.vis.quality.offsamples = 4
        self.d = mj.MjData(m)
        self.tmp = mj.MjData(m)
        self.bodies = [m.body(s + "_wrist_yaw_link").id for s in SIDES]
        self.object_ids = [m.body(b).id for b in OBJECTS]
        self.obstacles = {m.body(b).id for b in ("table", "bin")}
        self.cam = mj.MjvCamera()
        mj.mjv_defaultFreeCamera(m, self.cam)
        self.cam.lookat[:] = self.lookat
        self.reset()

    def reset(self):
        m, d = self.m, self.d
        mj.mj_resetData(m, d)
        for i, sign in enumerate([1, -1]):
            d.ctrl[self.arm(i)] = np.multiply(self.home_arm, [1, sign, sign, 1, sign, 1, sign])
            d.ctrl[self.hand(i)] = self.open_target
        self.set_pose(d, d.ctrl)
        mj.mj_step(m, d, 150)
        self.target = d.ctrl.copy()
        self.initial = self.target.copy()
        self.finish = d.time
        for hand in self.hands:
            hand.stop()
        self.pick = None
        self.pick_side = 0
        self.task = ""
        self.pick_steps = 0
        self.reason = ["", ""]
        self.paused = False
        self.enabled = True
        self.points = {n: [0.0, 0.0] for n in CAMERAS}
        self.camera(self.home_view)
        self.dirty = True

    def set_pose(self, data, controls):
        # Each Dex1 tendon drives two synchronized slide joints.
        data.qpos[: len(self.ctrl_for_joint)] = controls[self.ctrl_for_joint]

    def camera(self, view):
        self.cam.azimuth, self.cam.elevation, self.cam.distance = view
        self.dirty = True

    @staticmethod
    def arm(i):
        return slice(3 + i * 19, 10 + i * 19)

    @staticmethod
    def hand(i):
        return slice(10 + i * 19, 22 + i * 19)

    def palm(self, data, i):
        # Approximate centre of the palm, expressed in the wrist yaw link.
        b = self.bodies[i]
        rot = data.xmat[b].reshape(3, 3)
        return data.xpos[b] + rot @ [0.135, 0.003 if i == 0 else -0.003, 0], rot.copy()

    def ik(self, i, step):
        """Damped least squares. Translate in the fixed base frame, holding orientation."""
        m, t = self.m, self.tmp
        arm = m.actuator_trnid[self.arm(i), 0]
        self.set_pose(t, self.target)
        mj.mj_kinematics(m, t)
        p, R = self.palm(t, i)
        goal = p + step
        jac = np.empty((6, m.nv))
        lo, hi = m.jnt_range[arm].T
        for _ in range(40):
            mj.mj_kinematics(m, t)
            mj.mj_comPos(m, t)
            p, cur = self.palm(t, i)
            # The target orientation is held constant for small translation steps.
            diff = R @ cur.T
            skew = diff - diff.T
            angle = 0.5 * skew[[2, 0, 1], [1, 2, 0]]
            sine = np.linalg.norm(angle)
            if sine > 1e-10:
                angle *= np.arctan2(sine, (np.trace(diff) - 1) / 2) / sine
            if np.linalg.norm(goal - p) < 0.00015 and np.linalg.norm(angle) < 0.002:
                return t.qpos[arm].copy()
            mj.mj_jac(m, t, jac[:3], jac[3:], p, self.bodies[i])
            J = jac[:, arm].copy()
            J[3:] *= 0.15
            delta = J.T @ np.linalg.solve(
                J @ J.T + 0.00009 * np.eye(6), np.r_[goal - p, 0.15 * angle]
            )
            t.qpos[arm] = np.clip(t.qpos[arm] + np.clip(delta, -0.12, 0.12), lo, hi)
        return None

    def blocked(self, goal):
        # Sample the commanded path against the static desk and bin. Ball contacts are allowed.
        t, m = self.tmp, self.m
        t.qpos[:] = self.d.qpos
        span = goal - self.d.ctrl
        count = max(1, int(np.ceil(abs(span).max() / 0.065)))
        for k in range(1, count + 1):
            self.set_pose(t, self.d.ctrl + span * (k / count))
            mj.mj_fwdPosition(m, t)
            for c in t.contact:
                a, b = m.geom_bodyid[c.geom]
                if (a in self.obstacles or b in self.obstacles) and (
                    a not in self.object_ids and b not in self.object_ids and c.dist < -0.0005
                ):
                    return True
        return False

    def pick_red(self):
        """Joint waypoints solved for the stock 80 mm ball and the default table."""
        # Left shoulder pitch/roll/yaw, elbow, wrist roll/pitch/yaw in radians.
        above = [-0.016273, 0.596461, -0.0265914, -0.3120028, 1.0032711, 0.1996366, -0.7225078]
        down = [0.0131069, 0.5371386, -0.0911615, -0.1003941, 1.0399724, 0.12641, -0.4871722]
        lifted = [-0.1562202, 0.7018771, 0.0568409, -0.4994137, 0.935542, 0.3130563, -1.0423889]
        drop = [-0.5838538, 0.6030163, -0.0485044, 0.2901829, 1.0351946, 0.2167734, -0.5620674]
        spread = [0.1, 0.3] * 4 + [1.28, -0.099, 0.0, 0.0]
        pinch = [0.75, 0.64] * 4 + [1.29, 0.02, 0.07, 0.04]
        release = [0.1, 0.15] * 4 + [0.55, -0.08, 0.0, 0.0]
        stages = [
            ("对准红球", 1150, above, spread, 0),
            ("下探", 400, down, spread, 0),
            ("合指", 300, down, pinch, 0),
            ("提起", 550, lifted, pinch, 0),
            ("移至盒子上方", 1200, drop, pinch, -0.52),
            ("确认落点", 170, drop, pinch, -0.52),
            ("松手", 350, drop, release, -0.52),
            ("撤回", 1200, lifted, release, 0),
            ("回到初始姿态", 850, self.initial[3:10], self.initial[10:22], 0),
        ]
        m, d = self.m, self.d
        ball = m.geom("ball_red").id
        floor = m.geom("bin_floor").id

        def contacts():
            return {int(c.geom[0] + c.geom[1] - ball) for c in d.contact if ball in c.geom}

        def held():
            names = [m.body(m.geom_bodyid[j]).name for j in contacts()]
            return any(n.startswith("L_thumb") for n in names) and any(
                n.startswith(("L_index", "L_middle", "L_ring", "L_pinky")) for n in names
            )

        # Apply only position actuator targets. The ball stays a free body throughout.
        for name, ms, arm, fingers, waist in stages:
            self.task = name
            start = d.ctrl.copy()
            end = start.copy()
            end[0], end[3:10], end[10:22] = waist, arm, fingers
            for k in range(5, ms + 1, 5):
                t = k / ms
                self.target[:] = d.ctrl[:] = start + (end - start) * t * t * (3 - 2 * t)
                mj.mj_step(m, d, 5)
                yield
            mj.mj_forward(m, d)
            x, y, z = d.xpos[self.object_ids[0]] - d.body("bin").xpos
            if name in ("合指", "提起", "确认落点") and not held():
                return "抓取失败，未形成对指接触"
            if name == "提起" and z < 0.13:
                return "抓取失败，红球未提起"
            if name == "确认落点" and (max(abs(x), abs(y)) > 0.045 or z < 0.125):
                return "红球偏离盒口，已停止"
        if (
            floor in contacts()
            and max(abs(x), abs(y)) <= 0.051
            and abs(z - 0.05) < 0.002
            and np.linalg.norm(d.joint("ball_red_free").qvel[:3]) < 0.01
        ):
            return "完成 · 红球已落稳在盒内"
        return "未确认红球落稳，请重置场景"

    def prepare_pick(self, msg):
        if np.max(abs(self.d.xpos[self.object_ids] - self.m.body_pos[self.object_ids])) > 0.0005:
            self.task = "请先重置场景，再抓取红球"
            return None
        return self.pick_red()

    def command(self, msg):
        op = msg["op"]
        self.dirty = True
        if op == "reset":
            locked = not self.enabled
            self.reset()
            if locked:
                self.hold()
            return
        if op == "point":
            name = CAMERAS[CAMERAS.index(msg["camera"])]
            self.points[name] = [number(msg[k], 1) for k in ("x", "y")]
            return
        if op == "view":
            self.camera(
                [
                    number(msg["az"], 3600),
                    np.clip(number(msg["el"], 90), -89, 5),
                    np.clip(number(msg["dist"], 10), 0.38, 4.8),
                ]
            )
            return
        if op == "stop":
            self.hold()
            self.paused = True
            return
        if op == "enable":
            if msg.get("value") is True:
                self.enabled, self.paused = True, False
            else:
                self.hold()
            return
        if self.paused or not self.enabled:
            return
        if self.pick is not None:
            return
        self.task = ""
        if op == "mode":
            self.debug = msg.get("debug") is True
            return
        if op == "pick":
            if not self.debug or any(h.mode != "manual" for h in self.hands):
                return
            self.reason = ["", ""]
            if (
                np.max(abs(self.d.actuator_length - self.initial)) > 0.005
                or np.max(abs(self.target - self.initial)) > 0.005
                or np.max(abs(self.d.qvel)) > 0.02
            ):
                self.task = "请先重置场景，再执行抓取"
                return
            self.pick_steps = 0
            self.pick = self.prepare_pick(msg)
            if self.pick is not None:
                self.task = "准备抓取"
            return
        i = SIDES.index(msg["side"])
        arm = self.arm(i)
        goal = self.target.copy()
        self.reason = ["", ""]
        scope = [i]
        if op == "move":
            axis = ("x", "y", "z").index(msg["axis"])
            step = np.eye(3)[axis] * number(msg["mm"], 30) / 1000
            q = self.ik(i, step)
            if q is None or abs(q - self.d.actuator_length[arm]).max() > 0.65:
                self.reason[i] = "目标不可达，请缩小步长或反向移动"
                return
            goal[arm] = q
        elif op == "wrist":
            axis = ("roll", "pitch", "yaw").index(msg["axis"])
            joint = arm.start + 4 + axis
            if "delta" in msg:
                angle = self.target[joint] + np.deg2rad(number(msg["delta"], 10))
            else:
                angle = np.deg2rad(number(msg["value"], 180))
            if (
                not self.m.actuator_ctrlrange[joint, 0]
                <= angle
                <= self.m.actuator_ctrlrange[joint, 1]
            ):
                self.reason[i] = "手腕已达关节限位"
                return
            goal[joint] = angle
        elif op in self.hand_controls or op in ("open", "close", "hold", "freeze"):
            hand = self.hands[i]
            h = hand.joints
            if op in ("close", "hold", "freeze"):
                self.target[h] = self.d.ctrl[h]
                if op == "freeze":
                    hand.stop("已停止调节")
                else:
                    hand.start(self.m, self.d, op)
                return
            goal[h] = self.open_target if op == "open" else hand.adjust(goal[h], msg)
        elif op == "waist":
            scope = [0, 1]
            self.reason = ["", ""]
            goal[0] = np.deg2rad(number(msg["value"], 60))
        else:
            return
        if self.blocked(goal):
            for j in scope:
                self.reason[j] = "路径与桌子或盒子相交"
            return
        if op == "open" or op in self.hand_controls:
            hand.stop()
        self.target = goal
        self.finish = self.d.time + 0.20

    def hold(self):
        if self.pick is not None:
            self.pick = None
            self.task = "抓取已取消"
        for hand in self.hands:
            hand.stop()
        self.enabled = False
        self.dirty = True
        self.reason = ["", ""]
        self.d.qvel[: len(self.ctrl_for_joint)] = 0
        self.target[:] = self.d.ctrl[:] = np.clip(
            self.d.actuator_length, *self.m.actuator_ctrlrange.T
        )
        mj.mj_forward(self.m, self.d)

    def tick(self, elapsed):
        d, m = self.d, self.m
        if self.paused:
            return
        # Rate-limited position commands. Step the physics at the model's native 1 ms.
        moving = abs(self.target - d.ctrl).max() > 1e-6
        self.dirty |= bool(moving or abs(d.qvel).max() > 0.001)
        steps = max(1, round(min(0.1, elapsed) / m.opt.timestep))
        if self.pick is not None:
            self.dirty = True
            cycles, self.pick_steps = divmod(self.pick_steps + steps, 5)
            for _ in range(cycles):
                try:
                    next(self.pick)
                except StopIteration as done:
                    self.pick = None
                    self.task = done.value
                    break
            mj.mj_forward(m, d)
            return
        active = [h for h in self.hands if h.mode != "manual"]
        if moving or active:
            self.dirty = True
            rate = np.full(m.nu, 1.15)
            rate[0] = 0.65
            rate[self.hand(0)] = rate[self.hand(1)] = self.hand_rate
            delta = self.target - d.ctrl
            duration = max(0.002, self.finish - d.time, np.max(abs(delta) / rate))
            while steps:
                k = min(steps, 5)
                dt = k * m.opt.timestep
                d.ctrl[:] += (self.target - d.ctrl) * min(1, dt / duration)
                for h in active:
                    if h.mode != "manual":
                        h.update(m, d, dt)
                        self.target[h.joints] = d.ctrl[h.joints]
                duration = max(0.001, duration - dt)
                mj.mj_step(m, d, k)
                steps -= k
        else:
            mj.mj_step(m, d, steps)
        mj.mj_forward(m, d)

    def depth(self, name):
        # A ray through the selected pixel, including visible robot geometry.
        c = self.d.camera(name)
        x, y = self.points[name]
        scale = np.tan(np.deg2rad(self.m.camera(name).fovy[0]) / 2)
        # Calibrated Dex1 wrist cameras have an off-centre principal point.
        cam = self.m.camera(name)
        cx = cy = 0.0
        if self.m.cam_sensorsize[cam.id, 1] > 0:
            fx, fy, px, py = self.m.cam_intrinsic[cam.id]
            cx, cy = px / fx, -py / fy
        ray = c.xmat.reshape(3, 3) @ [x * scale * 432 / 300 + cx, cy - y * scale, -1.0]
        # Match the near clipping plane: the wrist lens is in front of the
        # optical origin, but too close to appear in the rendered view.
        near = self.m.vis.map.znear * self.m.stat.extent
        origin = c.xpos + near * ray
        offset = near * np.linalg.norm(ray)
        ray /= np.linalg.norm(ray)
        hit = np.empty(1, np.int32)
        dist = mj.mj_ray(self.m, self.d, origin, ray, None, True, -1, hit) + offset
        if not 0 < dist < 8:
            return ["无回波", None]
        b = self.m.body(self.m.geom_bodyid[hit[0]]).name
        obj = {
            "table": "桌面",
            "bin": "盒子",
            "ball_red": "红球",
            "block": "长方体",
            "bottle": "水瓶",
            "world": "地面",
        }.get(b, "机身")
        return [obj if self.debug else "深度", round(dist * 100, 1)]

    def state(self):
        d = self.d
        status = []
        hands = []
        objects = d.xpos[self.object_ids]
        for i in range(2):
            a, h = self.arm(i), self.hand(i)
            p, _ = self.palm(d, i)
            dist = np.linalg.norm(objects - p, axis=1)
            ix = np.r_[0:3, a, h]
            err = np.max(abs(self.target[ix] - d.actuator_length[ix]))
            busy = np.max(abs(self.target[ix] - d.ctrl[ix])) > 0.0001
            feedback = self.hands[i].state(self.m, d, self.target[h])
            if self.paused:
                st = "已急停"
            elif not self.enabled:
                st = "已锁定"
            elif self.pick is not None and (i == self.pick_side or busy):
                st = "执行中"
            elif self.reason[i]:
                st = "超出范围"
            elif (
                feedback["mode"] == "close"
                or busy
                or (err > 0.012 and abs(d.actuator_velocity[ix]).max() > 0.04)
            ):
                st = "执行中"
            elif feedback["mode"] == "hold":
                st = "夹持中"
            elif err > 0.06:
                st = "接触受限"
            else:
                st = "就绪"
            status.append(st)
            if self.debug:
                feedback.update(nearest=int(dist.argmin()), cm=round(dist.min() * 100, 1))
            hands.append(
                {
                    "xyz": np.round(1000 * p, 1).tolist(),
                    "wrist": np.round(np.rad2deg(self.target[a][4:]), 1).tolist(),
                    "feedback": feedback,
                    "reason": self.reason[i],
                }
            )
        head = next(
            (
                s
                for s in ["已急停", "已锁定", "超出范围", "执行中", "接触受限", "夹持中"]
                if s in status
            ),
            "就绪",
        )
        return {
            "debug": self.debug,
            "task": self.task,
            "picking": self.pick is not None,
            "pickSide": self.pick_side,
            "hands": hands,
            "status": [head, *status],
            "paused": self.paused,
            "enabled": self.enabled,
            "waist": round(np.rad2deg(self.target[0]), 1),
            "depth": [self.depth(c) for c in CAMERAS],
            "points": list(self.points.values()),
            "view": [self.cam.azimuth, self.cam.elevation, self.cam.distance],
        }

    def frame(self, renderer):
        from PIL import Image

        # One framebuffer and readback for the large view and three sensor views.
        scene, opt, ctx, rgb = renderer
        for i, name in enumerate((None, *CAMERAS)):
            cam = self.cam
            rect = mj.MjrRect(0, 300, 1296, 608)
            if i:
                cam = mj.MjvCamera()
                cam.type = mj.mjtCamera.mjCAMERA_FIXED
                cam.fixedcamid = self.m.camera(name).id
                rect = mj.MjrRect((i - 1) * 432, 0, 432, 300)
            mj.mjv_updateScene(self.m, self.d, opt, None, cam, mj.mjtCatBit.mjCAT_ALL, scene)
            mj.mjr_render(rect, scene, ctx)
        mj.mjr_readPixels(rgb, None, mj.MjrRect(0, 0, 1296, 908), ctx)
        out = io.BytesIO()
        Image.fromarray(rgb[::-1].copy()).save(out, "JPEG", quality=89)
        return json.dumps(self.state(), ensure_ascii=False).encode() + b"\n" + out.getvalue()
