"""Exercise the same commands as the browser without requiring OpenGL."""

import unittest

import numpy as np

from graspdock.controller import OBJECTS
from graspdock.gripper import WAYPOINTS, GripperRobot


class GripperTests(unittest.TestCase):
    def setUp(self):
        self.r = GripperRobot()

    def test_independent_tools_and_depth(self):
        r = self.r
        self.assertEqual(r.m.nu, 19)
        self.assertTrue(all(cm > 10 for _, cm in r.state()["depth"]))
        r.command({"op": "pick", "object": "all"})
        self.assertIsNone(r.pick)
        r.command({"op": "gap", "side": "right", "value": 60})
        r.command({"op": "move", "side": "right", "axis": "x", "mm": 10})
        before = r.state()["hands"]
        for _ in range(10):
            r.tick(0.05)
        left, right = r.state()["hands"]
        self.assertEqual(left["feedback"]["gap"], 95)
        self.assertEqual(right["feedback"]["gap"], 60)
        self.assertNotIn("nearest", right["feedback"])
        np.testing.assert_allclose(left["xyz"], before[0]["xyz"], atol=0.2)
        self.assertAlmostEqual(right["xyz"][0] - before[1]["xyz"][0], 10, delta=0.2)
        r.command({"op": "mode", "debug": True})
        r.command({"op": "pick", "object": "all"})
        self.assertIsNone(r.pick)
        self.assertIn("重置", r.task)

    def test_manual_contact_and_hold(self):
        r = self.r
        for name in OBJECTS:
            with self.subTest(name=name):
                r.reset()
                # Start with the open jaws aligned. The object remains free.
                i = int(name == "block")
                side = ("left", "right")[i]
                yaw, pitch, *arm = WAYPOINTS[name][1]
                r.d.ctrl[0], r.d.ctrl[2], r.d.ctrl[r.arm(i)] = yaw, pitch, arm
                r.target[:] = r.d.ctrl
                r.set_pose(r.d, r.target)
                r.tick(0.1)
                r.command({"op": "close", "side": side})
                for _ in range(18):
                    r.tick(0.1)
                r.command({"op": "hold", "side": side})
                r.command({"op": "move", "side": side, "axis": "z", "mm": 10})
                for _ in range(6):
                    r.tick(0.1)
                f = r.state()["hands"][i]["feedback"]
                self.assertTrue(f["opposed"])
                self.assertEqual(f["mode"], "hold")
                self.assertGreater(min(f["force"]), 5)
                self.assertGreater(r.d.body(name).xpos[2] - r.m.body(name).pos[2], 0.008)
                r.command({"op": "open", "side": side})
                for _ in range(8):
                    r.tick(0.1)
                self.assertFalse(r.state()["hands"][i]["feedback"]["opposed"])

    def test_stop_and_reset(self):
        r = self.r
        r.command({"op": "mode", "debug": True})
        r.command({"op": "pick", "object": "block"})
        r.tick(0.1)
        self.assertEqual(r.pick_side, 1)
        r.command({"op": "stop"})
        q = r.d.qpos.copy()
        r.tick(0.1)
        np.testing.assert_array_equal(r.d.qpos, q)
        self.assertIsNone(r.pick)
        r.command({"op": "reset"})
        self.assertFalse(r.enabled)
        self.assertTrue(r.debug)

    def test_three_objects_in_one_scene(self):
        r = self.r
        r.command({"op": "mode", "debug": True})
        r.command({"op": "pick", "object": "all"})
        lifted = set()
        for _ in range(500):
            r.tick(0.05)
            if r.pick is None:
                break
            hand = r.hands[r.pick_side]
            _, body, _, _ = hand.sense(r.m, r.d)
            if body in r.object_ids and r.d.xpos[body, 2] > 0.91:
                lifted.add(r.m.body(body).name)
        self.assertIsNone(r.pick)
        self.assertEqual(lifted, set(OBJECTS))
        self.assertIn("三件物体均已落稳", r.task)
        for name in OBJECTS:
            self.assertTrue(r.in_bin(name))
            r.command({"op": "pick", "object": name})
            self.assertIsNone(r.pick)
            self.assertIn("已在盒内", r.task)
