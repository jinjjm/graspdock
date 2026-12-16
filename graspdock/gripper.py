"""Dex1-1 parallel grippers and fixed-scene grasp demonstrations."""

import mujoco as mj
import numpy as np

from .controller import OBJECTS, ROOT, SIDES, Robot
from .hand import FORCE, ContactFeedback

# Nominal inner faces are 23 mm from centre at zero slide. Units are metres.
OPEN = 0.0245
CLOSED = -0.020


def gap_mm(slide):
    return round(46 + 2000 * float(slide), 1)


class Gripper(ContactFeedback):
    count = 2
    opposing_digit = 1

    def __init__(self, m, side, joints):
        self.joints = joints
        self.robot = m.body("pelvis").id
        self.digit = {m.body(f"{side}_dex1_finger_link_{k + 1}").id: k for k in range(2)}
        self.stop()

    def adjust(self, q, msg):
        gap = float(msg.get("value", gap_mm(q[0]))) + float(msg.get("delta", 0))
        if not np.isfinite(gap):
            raise ValueError
        return np.clip((gap - 46) / 2000, CLOSED, OPEN)

    def start(self, m, d, mode):
        self.stop()
        _, body, _, blocked = self.sense(m, d)
        if blocked:
            self.stop("触及障碍或自碰撞")
        elif mode == "hold" and body is None:
            self.stop("缺少对向接触")
        else:
            self.mode = mode
            self.object = body if mode == "hold" else None
            self.started = self.last_touch = d.time

    def update(self, m, d, dt):
        q = d.ctrl[self.joints]
        forces, body, _, blocked = self.sense(m, d)
        if blocked or forces.max() > 18:
            q[:] = np.clip(d.actuator_length[self.joints], CLOSED, OPEN)
            self.stop("受阻，已停止闭合")
        elif self.mode == "close":
            if body is not None and min(forces) >= FORCE:
                self.stop()
            elif q[0] <= CLOSED or d.time - self.started > 1.8:
                self.stop("未达夹持条件")
            else:
                speed = 0.012 if forces.max() > 0.1 else 0.04
                q[:] = max(CLOSED, q[0] - dt * speed)
        elif body is None:
            if d.time - self.last_touch > 0.08:
                self.stop("对向接触丢失")
        else:
            self.last_touch = d.time
            correction = np.clip((min(forces) - FORCE) * 0.002, -0.012, 0.012)
            q[:] = np.clip(q + dt * correction, CLOSED, OPEN)

    def state(self, m, d, target):
        return {
            **super().state(m, d, target),
            "gap": gap_mm(d.actuator_length[self.joints][0]),
            "targetGap": gap_mm(target[0]),
        }


# IK waypoints for the 160 mm tool point at the stock table. Each row contains
# waist yaw/pitch and the active arm's seven joint angles (radians). Rows are
# approach, grasp, lift and release. Only the actuators move the objects.
WAYPOINTS = {
    "ball_red": [
        [0.0, 0.0, -0.113733, 0.208759, 0.270391, -0.652961, -0.140426, 1.234246, -0.178335],
        [0.0, 0.0, 0.048465, 0.112651, 0.175204, 0.049409, -0.033108, 0.352641, -0.205466],
        [0.0, 0.0, -0.23653, 0.232025, 0.314856, -0.753095, -0.122903, 1.461377, -0.21057],
        [-0.31, 0.3, -0.784461, -0.024028, 0.30516, -0.331572, 0.04931, 1.187765, 0.242927],
    ],
    "bottle": [
        [-0.56, 0.0, 0.138427, 0.073478, 0.139165, -1.027387, -0.097813, 1.248363, -0.095377],
        [-0.56, 0.0, 0.359422, 0.01931, 0.034036, -0.242605, -0.002168, 0.245094, -0.130458],
        [-0.56, 0.0, 0.098983, 0.188877, 0.217459, -1.0472, -0.463558, 1.309165, 0.164481],
        [-0.31, 0.3, -1.084359, 0.144886, 0.185814, 0.484111, -0.192251, 0.604622, 0.431373],
    ],
    "block": [
        [0.0, 0.0, -0.083011, -0.209669, -0.255652, -0.618637, 0.155166, 1.168995, 0.162156],
        [0.0, 0.0, 0.042089, -0.119203, -0.165576, 0.116143, 0.042022, 0.292878, 0.197089],
        [0.0, 0.0, -0.234725, -0.237596, -0.317365, -0.751813, 0.146335, 1.459841, 0.193076],
        [0.31, 0.3, -0.780686, 0.013986, -0.303478, -0.333253, -0.029549, 1.189169, -0.253564],
    ],
}
NAMES = {"ball_red": "红球", "bottle": "水瓶", "block": "长方体"}
PINCH = {"ball_red": 0.010, "bottle": 0.0, "block": 0.008}


class GripperRobot(Robot):
    scene = ROOT / "assets/scenes/dex1_tabletop.xml"
    home_view = (120, -28, 1.65)
    lookat = (0.225, 0, 0.89)
    hand_rate = 0.06
    open_target = OPEN
    hand_controls = ("gap",)
    home_arm = (-0.12, 0.85, 0.1, -0.45, 0, 0.81, -0.39)

    def setup_hands(self, m):
        # Waist, left arm, left slides, right arm, right slides.
        self.ctrl_for_joint = np.r_[0:10, 17, 17, 10:17, 18, 18]
        return [Gripper(m, side, self.hand(i)) for i, side in enumerate(SIDES)]

    @staticmethod
    def arm(i):
        return slice(3 + i * 7, 10 + i * 7)

    @staticmethod
    def hand(i):
        return slice(17 + i, 18 + i)

    def palm(self, data, i):
        b = self.bodies[i]
        rot = data.xmat[b].reshape(3, 3)
        return data.xpos[b] + 0.16 * rot[:, 0], rot.copy()

    def in_bin(self, name):
        body = self.m.body(name).id
        floor = self.m.geom("bin_floor").id
        offset = self.d.xpos[body] - self.d.body("bin").xpos
        return (
            max(abs(offset[:2])) < 0.09
            and np.linalg.norm(self.d.joint(name + "_free").qvel[:3]) < 0.01
            and any(floor in c.geom and body in self.m.geom_bodyid[c.geom] for c in self.d.contact)
        )

    def prepare_pick(self, msg):
        target = msg["object"]
        if target not in (*OBJECTS, "all"):
            raise ValueError
        remaining = []
        for name in OBJECTS:
            if self.in_bin(name):
                continue
            joint = self.d.joint(name + "_free")
            if (
                np.linalg.norm(self.d.body(name).xpos - self.m.body(name).pos) > 0.0005
                or abs(joint.qpos[3]) < 0.9999
            ):
                self.task = "物体已偏离初始位置，请重置场景"
                return None
            if target in (name, "all"):
                remaining.append(name)
        if not remaining:
            self.task = "目标已在盒内"
            return None
        return self.pick_objects(remaining)

    def pick_objects(self, names):
        m, d = self.m, self.d
        for name in names:
            i = self.pick_side = int(name == "block")
            arm, jaw = self.arm(i), self.hand(i)
            above, down, lift, drop = WAYPOINTS[name]
            home = np.r_[0, 0, self.initial[arm]]
            pinch = PINCH[name]
            stages = [
                ("对准", 1100, above, OPEN),
                ("下探", 700, down, OPEN),
                ("夹紧", 500, down, pinch),
                ("提起", 850, lift, pinch),
                ("移至盒口", 1200, drop, pinch),
                ("确认落点", 200, drop, pinch),
                ("松开", 300, drop, OPEN),
                ("撤回", 1200, lift, OPEN),
                ("复位", 1000, home, OPEN),
                ("检查落点", 300, home, OPEN),
            ]
            for stage, ms, pose, gap in stages:
                self.task = f"{NAMES[name]} · {stage}"
                start = d.ctrl.copy()
                end = start.copy()
                end[0], end[2], end[arm], end[jaw] = pose[0], pose[1], pose[2:], gap
                for k in range(5, ms + 1, 5):
                    t = k / ms
                    self.target[:] = d.ctrl[:] = start + (end - start) * t * t * (3 - 2 * t)
                    mj.mj_step(m, d, 5)
                    yield
                mj.mj_forward(m, d)
                if stage in ("夹紧", "提起", "确认落点"):
                    if self.hands[i].sense(m, d)[1] != m.body(name).id:
                        return f"{NAMES[name]}未夹稳，请重置场景"
                    pos = d.body(name).xpos
                    if stage == "提起" and pos[2] < 0.91:
                        return f"{NAMES[name]}未提起，请重置场景"
                    if stage == "确认落点":
                        offset = pos - d.body("bin").xpos
                        if max(abs(offset[:2])) > 0.05 or offset[2] < 0.145:
                            return "偏离盒口，已停止"
            if not self.in_bin(name):
                return f"未确认{NAMES[name]}落稳，请重置场景"
        if all(self.in_bin(name) for name in OBJECTS):
            return "完成 · 三件物体均已落稳在盒内"
        return f"完成 · {NAMES[names[-1]]}已落稳在盒内"
