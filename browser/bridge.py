"""MuJoCo WebAssembly bindings for the subset used by the shared Python controller.

Pyodide and MuJoCo own separate WASM heaps. Only copy the small state arrays
at physics boundaries. Meshes and rendering transforms stay on the JS side.
"""

from types import SimpleNamespace as Record

import numpy as np
from js import simulation as sim
from pyodide.ffi import to_js

mj = sim.mj


def array(view, cols=None):
    result = np.array(view.to_py())
    return result if cols is None else result.reshape(-1, cols)


class MjModel:
    @classmethod
    def from_xml_path(cls, path):
        # The worker already loaded the model for this route from the MJCF bundle.
        return cls()

    def __init__(self):
        m = self.raw = sim.model
        self.nu, self.nv, self.nbody = m.nu, m.nv, m.nbody
        self.opt = Record(timestep=m.opt.timestep)
        self.stat = Record(extent=m.stat.extent)
        self.vis = Record(quality=Record(), map=Record(znear=m.vis.map.znear))
        self.actuator_trnid = array(m.actuator_trnid, 2)
        self.actuator_ctrlrange = array(m.actuator_ctrlrange, 2)
        self.jnt_range = array(m.jnt_range, 2)
        self.geom_bodyid = array(m.geom_bodyid)
        self.body_rootid = array(m.body_rootid)
        self.body_dofnum = array(m.body_dofnum)
        self.body_pos = array(m.body_pos, 3)
        self.cam_sensorsize = array(m.cam_sensorsize, 2)
        self.cam_intrinsic = array(m.cam_intrinsic, 4)

        def names(kind, size):
            items = {}
            for i in range(size):
                name = mj.mj_id2name(m, kind.value, i)
                entry = Record(id=i, name=name or "")
                items[i] = entry
                if name:
                    items[name] = entry
            return items

        self.bodies = names(mj.mjtObj.mjOBJ_BODY, m.nbody)
        self.geom = names(mj.mjtObj.mjOBJ_GEOM, m.ngeom).__getitem__
        self.camera = names(mj.mjtObj.mjOBJ_CAMERA, m.ncam).__getitem__
        self.joint = names(mj.mjtObj.mjOBJ_JOINT, m.njnt).__getitem__
        for i in range(m.nbody):
            self.bodies[i].pos = self.body_pos[i]
        for i, fovy in enumerate(array(m.cam_fovy)):
            self.camera(i).fovy = [fovy]
        for i, (q, v) in enumerate(zip(array(m.jnt_qposadr), array(m.jnt_dofadr))):
            self.joint(i).q, self.joint(i).v = q, v
        self.jacp = mj.DoubleBuffer.new(3 * m.nv)
        self.jacr = mj.DoubleBuffer.new(3 * m.nv)
        self.force = mj.DoubleBuffer.new(6)
        self.hit = mj.IntBuffer.new(1)
        self.normal = mj.DoubleBuffer.new(3)

    def body(self, key):
        return self.bodies[key]


class MjData:
    def __init__(self, model):
        self.model = model
        self.raw = mj.MjData.new(model.raw)
        self.sync()

    def sync(self):
        d = self.raw
        self.qpos, self.qvel = array(d.qpos), array(d.qvel)
        self.ctrl = array(d.ctrl)
        self.time = d.time
        self.actuator_length = array(d.actuator_length)
        self.actuator_velocity = array(d.actuator_velocity)
        self.xpos = array(d.xpos, 3)
        self.xmat = array(d.xmat, 9)
        self._contacts = None

    def body(self, key):
        return Record(xpos=self.xpos[self.model.body(key).id])

    def joint(self, key):
        joint = self.model.joint(key)
        return Record(qpos=self.qpos[joint.q : joint.q + 7], qvel=self.qvel[joint.v : joint.v + 6])

    def camera(self, key):
        i = self.model.camera(key).id
        return Record(xpos=array(self.raw.cam_xpos, 3)[i], xmat=array(self.raw.cam_xmat, 9)[i])

    @property
    def contact(self):
        if self._contacts is None:
            self._contacts = []
            contacts = self.raw.contact
            try:
                for i in range(contacts.size()):
                    c = contacts.get(i)
                    try:
                        self._contacts.append(
                            Record(
                                geom=array(c.geom),
                                geom1=c.geom1,
                                frame=array(c.frame),
                                pos=array(c.pos),
                                dist=c.dist,
                                efc_address=c.efc_address,
                            )
                        )
                    finally:
                        c.delete()
            finally:
                contacts.delete()
            self.cvel = array(self.raw.cvel, 6)
            self.subtree_com = array(self.raw.subtree_com, 3)
        return self._contacts


class MjvCamera:
    def __init__(self):
        self.lookat = np.zeros(3)


def mjv_defaultFreeCamera(m, cam):
    cam.distance = m.stat.extent


def mj_resetData(m, d):
    mj.mj_resetData(m.raw, d.raw)
    d.sync()


def mj_step(m, d, count):
    d.raw.ctrl.assign(d.ctrl)
    d.raw.qpos.assign(d.qpos)
    sim.step(d.raw, count)
    d.sync()


def mj_forward(m, d):
    d.raw.qvel.assign(d.qvel)
    d.raw.ctrl.assign(d.ctrl)
    mj.mj_forward(m.raw, d.raw)
    d.sync()


def mj_fwdPosition(m, d):
    d.raw.qpos.assign(d.qpos)
    mj.mj_fwdPosition(m.raw, d.raw)
    d.sync()


def mj_kinematics(m, d):
    d.raw.qpos.assign(d.qpos)
    mj.mj_kinematics(m.raw, d.raw)
    d.xpos = array(d.raw.xpos, 3)
    d.xmat = array(d.raw.xmat, 9)


def mj_comPos(m, d):
    mj.mj_comPos(m.raw, d.raw)


def mj_jac(m, d, pos, rot, point, body):
    mj.mj_jac(m.raw, d.raw, m.jacp, m.jacr, to_js(point.tolist()), body)
    m.jacp.GetView().assign_to(pos)
    m.jacr.GetView().assign_to(rot)


def mj_contactForce(m, d, index, force):
    mj.mj_contactForce(m.raw, d.raw, index, m.force)
    m.force.GetView().assign_to(force)


def mj_ray(m, d, origin, ray, groups, static, exclude, hit):
    distance = mj.mj_ray(
        m.raw,
        d.raw,
        to_js(origin.tolist()),
        to_js(ray.tolist()),
        to_js([1] * 6),
        static,
        exclude,
        m.hit,
        m.normal,
    )
    m.hit.GetView().assign_to(hit)
    return distance
