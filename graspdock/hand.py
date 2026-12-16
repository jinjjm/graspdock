"""Inspire hand position synergies and local contact feedback for MuJoCo."""

import mujoco as mj
import numpy as np

AXES = ("curl", "flex", "oppose", "thumb")
FINGERS = ("index", "middle", "pinky", "ring", "thumb")  # actuator order
# Radians per unit closure. Opposition uses the small negative pitch range
# to open the thumb as it crosses the palm.
S = np.array(
    [[1.25, 0, 0, 0], [0, 1.2, 0, 0]] * 4
    + [[0, 0, 1.29, 0], [0, 0, -0.099, 0.60], [0, 0, 0, 0.35], [0, 0, 0, 0.20]]
)
CLOSING = S @ [1.15, 0.63, 0.0, 0.44]
FORCE = 9.0  # normal force in N per opposing side, simulation only


class ContactFeedback:
    """Group digit contacts by object and measure opposition and tangential slip."""

    count = 5
    opposing_digit = 4

    def stop(self, message=""):
        self.mode = "manual"
        self.message = message
        self.object = None

    def sense(self, m, d):
        """Measure external contacts, testing opposition on the same free body."""
        forces = np.zeros(self.count)
        groups = {}
        blocked = False
        force = np.zeros(6)
        for j, c in enumerate(d.contact):
            a, b = m.geom_bodyid[c.geom]
            if a not in self.digit:
                a, b = b, a
            if a not in self.digit or c.efc_address < 0:
                continue
            mj.mj_contactForce(m, d, j, force)
            f = max(0.0, force[0])
            if f < 0.01:
                continue
            if m.body_rootid[b] == self.robot:
                blocked |= f > 2
                continue
            digit = self.digit[a]
            forces[digit] += f
            if m.body_dofnum[b] != 6:
                blocked |= f > 0.4
                continue
            normal = c.frame[:3] * (1 if m.geom_bodyid[c.geom1] == a else -1)
            groups.setdefault(int(b), []).append((digit, normal, f, c.pos, a))
        for body, contacts in groups.items():
            if self.object is not None and body != self.object:
                continue
            opposing = [n for k, n, f, *_ in contacts if k == self.opposing_digit and f > 0.1]
            other = [n for k, n, f, *_ in contacts if k != self.opposing_digit and f > 0.1]
            if not any(t @ n < -0.35 for t in opposing for n in other):
                continue
            slip = 0.0
            for _, n, f, pos, a in contacts:
                if f < 0.5:
                    continue

                # cvel is expressed at the subtree COM of each kinematic root.
                def velocity(b, pos=pos):
                    v = d.cvel[b]
                    return v[3:] + np.cross(v[:3], pos - d.subtree_com[m.body_rootid[b]])

                rel = velocity(a) - velocity(body)
                slip = max(slip, np.linalg.norm(rel - n * (n @ rel)))
            return forces, body, slip, blocked
        return forces, None, None, blocked

    def state(self, m, d, target):
        force, body, slip, blocked = self.sense(m, d)
        label = self.message or (
            "对向接触"
            if body is not None
            else "触及障碍"
            if blocked
            else "单侧接触"
            if force.max() > 0.1
            else "无接触"
        )
        if self.mode == "close":
            label = "闭合中"
        if self.mode == "hold":
            label = "保持夹持" if body is not None else "接触减弱"
        return {
            "mode": self.mode,
            "label": label,
            "opposed": body is not None,
            "force": force.round(2).tolist(),
            "slip": None if slip is None else round(slip * 1000, 1),
        }


class Hand(ContactFeedback):
    def __init__(self, m, side, joints):
        self.joints = joints
        self.limits = m.jnt_range[joints].T
        self.robot = m.body("pelvis").id
        self.digit = {}
        for j in range(m.nbody):
            name = m.body(j).name
            for i, finger in enumerate(FINGERS):
                if name.startswith(side + "_" + finger + "_"):
                    self.digit[j] = i
        self.stop()

    @staticmethod
    def values(q):
        return np.clip(
            [
                q[:8:2].mean() / 1.25,
                q[1:8:2].mean() / 1.2,
                q[8] / 1.29,
                (q[9] + 0.099 * q[8] / 1.29) / 0.6,
            ],
            0,
            1,
        )

    def adjust(self, q, msg):
        q = q.copy()
        if msg["op"] == "joint":
            j = int(msg["joint"])
            if not 0 <= j < 12:
                raise ValueError
            q[j] = np.deg2rad(float(msg["value"]))
        else:
            k = AXES.index(msg["axis"])
            u = self.values(q)
            value = float(msg.get("value", u[k] * 100)) + float(msg.get("delta", 0))
            u[k] = np.clip(value / 100, 0, 1)
            # Retain independent edits on other groups.
            mask = S[:, k] != 0
            q[mask] = (S @ u)[mask]
        if not np.isfinite(q).all():
            raise ValueError
        return np.clip(q, *self.limits)

    def start(self, m, d, mode):
        self.stop()
        f, body, _, blocked = self.sense(m, d)
        if blocked:
            self.stop("触及障碍或自碰撞")
        elif mode == "hold" and body is None:
            self.stop("缺少对向接触")
        else:
            self.mode = mode
            self.object = body if mode == "hold" else None
            self.started = self.last_touch = d.time
            self.base = d.ctrl[self.joints].copy()
            self.ref = float(np.clip(min(f[4], f[:4].sum()), 2, FORCE))

    def update(self, m, d, dt):
        q = d.ctrl[self.joints]
        f, body, _, blocked = self.sense(m, d)
        load = min(f[4], f[:4].sum())
        if blocked or f.max() > 18:
            self.stop("受阻，已停止闭合")
            q[:] = np.clip(d.qpos[self.joints], *self.limits)
            return
        if self.mode == "close":
            if body is not None and load >= FORCE:
                self.stop()
                return
            if d.time - self.started > 1.25:
                self.stop("闭合结束，未达夹持条件")
                return
            # Slow the loaded fingers while the others catch up.
            speed = np.clip((FORCE - f) / 4, 0.0, 1.0)
            scale = np.repeat(speed, [2, 2, 2, 2, 4])
            q[:] = np.clip(q + dt * CLOSING * scale, *self.limits)
        elif body is None:
            if d.time - self.last_touch > 0.08:
                self.stop("对向接触丢失")
        else:
            self.last_touch = d.time
            err = self.ref - load
            correction = np.clip(err * 0.012, -0.05, 0.05) if abs(err) > 0.4 else 0.0
            q[:] = np.clip(
                np.clip(q + dt * correction * CLOSING, self.base - 0.035, self.base + 0.035),
                *self.limits,
            )

    def state(self, m, d, target):
        return {
            **super().state(m, d, target),
            "values": np.round(100 * self.values(target)).astype(int).tolist(),
            "joints": np.rad2deg(target).round(1).tolist(),
            "actual": np.rad2deg(d.qpos[self.joints]).round(1).tolist(),
        }
