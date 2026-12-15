"""Regression tests for asset resolution, hand control and the debug trajectory."""

import unittest

import mujoco as mj
import numpy as np

from robot_by_skydive import ROOT
from robot_by_skydive.controller import CAMERAS, OBJECTS, Robot


class AssetTests(unittest.TestCase):
    def test_all_mjcf_entry_points(self):
        root = ROOT / "assets"
        models = sorted(root.rglob("*.xml"))
        self.assertTrue(models)
        for xml in models:
            with self.subTest(model=xml.relative_to(root)):
                model = mj.MjModel.from_xml_path(str(xml))
                data = mj.MjData(model)
                mj.mj_forward(model, data)
                self.assertTrue(np.isfinite(data.qacc).all())

    def test_tabletop_objects(self):
        path = ROOT / "assets/scenes/tabletop_view.xml"
        model = mj.MjModel.from_xml_path(str(path))
        bodies = {model.body(i).name for i in range(1, model.nbody)}
        self.assertEqual(bodies, {"table", "bin", *OBJECTS})
        self.assertAlmostEqual(model.body("bottle").mass[0], 0.141)
        data = mj.MjData(model)
        mj.mj_step(model, data, 1000)
        for name in OBJECTS:
            self.assertLess(np.linalg.norm(data.body(name).xpos - model.body(name).pos), 0.001)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.robot = Robot()

    def test_manual_mode(self):
        r = self.robot
        self.assertEqual(r.m.nu, 41)
        for camera in CAMERAS:
            self.assertIsNotNone(r.depth(camera)[1])
        r.command({"op": "pick"})
        self.assertIsNone(r.pick)
        for hand in r.state()["hands"]:
            self.assertNotIn("nearest", hand["feedback"])
            self.assertNotIn("cm", hand["feedback"])

    def test_wrist_clicks_accumulate_without_waiting_for_video(self):
        r = self.robot
        initial = r.state()["hands"]
        for _ in range(2):
            r.command({"op": "wrist", "side": "left", "axis": "roll", "delta": 5})
        hands = r.state()["hands"]
        self.assertEqual(hands[0]["wrist"][0], initial[0]["wrist"][0] + 10)
        self.assertEqual(hands[1]["wrist"], initial[1]["wrist"])
        r.command({"op": "wrist", "side": "left", "axis": "roll", "value": 0})
        self.assertEqual(r.state()["hands"][0]["wrist"], initial[0]["wrist"])

    def test_independent_hands_and_stop(self):
        r = self.robot
        r.command({"op": "synergy", "side": "left", "axis": "oppose", "value": 75})
        for _ in range(12):
            r.tick(0.05)
        left, right = r.state()["hands"]
        self.assertEqual(left["feedback"]["values"], [0, 0, 75, 0])
        self.assertEqual(right["feedback"]["values"], [0] * 4)
        r.command({"op": "stop"})
        q = r.d.qpos.copy()
        r.command({"op": "move", "side": "right", "axis": "x", "mm": 10})
        r.tick(0.05)
        np.testing.assert_array_equal(r.d.qpos, q)
        self.assertTrue(r.paused)

    def test_debug_pick_and_release(self):
        r = self.robot
        r.command({"op": "mode", "debug": True})
        r.command({"op": "pick"})
        self.assertIsNotNone(r.pick)
        start = r.d.body("ball_red").xpos[2]
        peak = start
        for _ in range(160):
            r.tick(0.05)
            peak = max(peak, r.d.body("ball_red").xpos[2])
            if r.pick is None:
                break
        self.assertIsNone(r.pick)
        self.assertGreater(peak - start, 0.10)
        self.assertIn("落稳", r.task)
        offset = r.d.body("ball_red").xpos - r.d.body("bin").xpos
        self.assertLess(max(abs(offset[:2])), 0.051)
        self.assertAlmostEqual(offset[2], 0.05, delta=0.001)
