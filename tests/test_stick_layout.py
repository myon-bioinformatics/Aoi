"""Schematic actor state, independently checked against the original replay."""
import copy
from pathlib import Path
import unittest

from aoi_paths import load_cli_args
from research.stick_layout import (
    default_layout, experience_state, move_experience, project_layout,
)

ROOT = Path(__file__).resolve().parents[1]


def source(name):
    codec = load_cli_args().load_vendored("aoi_stick_layout_test_toon", ROOT/"vendor/json_structure.py")
    text = (ROOT/"research"/name).read_text(encoding="utf-8")
    fence = text.split("```toon\n", 1)[1].split("\n```", 1)[0]
    value = codec.parse_toon(fence)
    assert codec.parse_toon(codec.dump_toon(value)) == value
    return value, codec


class StickLayout(unittest.TestCase):
    def test_replay_presets_and_live_actor_edit(self):
        replay, codec = source("stick_scene_replay.md")
        saved = copy.deepcopy(replay)
        for i, expected in enumerate(((-14,166),(0,166),(26.6,-153.4),(0,-26.6))):
            with self.subTest(i=i):
                layout = default_layout(replay, i)
                result = project_layout(layout, replay)
                self.assertEqual(tuple(round(x["angle_deg"],1) for x in result["gazes"]), expected)
                self.assertEqual(codec.parse_toon(codec.dump_toon(layout)), layout)
                self.assertEqual(result["layout"], layout)
        layout = default_layout(replay)
        layout["actors"][1].update(x=0, y=1)  # same eye location
        result = project_layout(layout, replay)
        self.assertEqual([x["status"] for x in result["gazes"]], ["undefined","undefined"])
        self.assertFalse(any("→" in x["name"] for x in result["spatial"]["elements"]))
        layout["actors"][1].update(x=2, y=0, pose="standing")
        result = project_layout(layout, replay)
        self.assertEqual([x["angle_deg"] for x in result["gazes"]], [0.0,180.0])
        layout["actors"][1]["gaze"] = {"angle_deg": -90}
        self.assertEqual(project_layout(layout,replay)["gazes"][1]["angle_deg"], -90)
        self.assertEqual(replay, saved)

    def test_invalid_actor_states(self):
        replay, _ = source("stick_scene_replay.md")
        for field, value in (("pose","unknown"),("x",float("nan")),("color","bad"),
                             ("gaze",{"target":"p1"}),("gaze",{"target":"missing"}),
                             ("gaze",{"angle_deg":181}),("gaze",{"target":"p2","angle_deg":0})):
            invalid = default_layout(replay)
            invalid["actors"][0][field] = value
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                project_layout(invalid,replay)

    def test_experience_selection_and_move(self):
        scenario, codec = source("stick_experience.md")
        original = scenario["experience"]
        before = copy.deepcopy(original)
        state = experience_state(original)
        self.assertEqual(codec.parse_toon(codec.dump_toon(state)), state)
        moved = move_experience(original,-1,.5,90)
        self.assertEqual(moved["actors"][1]["x_m"],4.5)
        self.assertEqual(moved["actors"][1]["y_m"],2)
        self.assertEqual(moved["actors"][1]["heading_deg"],-135)
        self.assertEqual(moved["actors"][0],state["actors"][0])
        self.assertEqual(moved["actors"][2],state["actors"][2])
        self.assertEqual(original,before)
        self.assertEqual(moved["senses"],state["senses"])
        for args in ((20,0,0),(0,-5,0),(float("inf"),0,0)):
            with self.assertRaises(ValueError):
                move_experience(original,*args)
        for key, value in (("step",6),("selected","missing"),("selected",[])):
            with self.assertRaises(ValueError):
                experience_state({**original,key:value})
