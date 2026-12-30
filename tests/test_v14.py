import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from designcore.core import Document, VERSION, FRAME_PRESETS, elbow_points
from designcore.png_export import render

class BindingT(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.a = self.d.add("rect", 0, 0, 100, 50, text="A")
        self.b = self.d.add("diamond", 300, 100, 120, 80, text="判断?")
    def test_version(self): self.assertEqual(VERSION, "1.4.0")
    def test_connect_elbow_follows_move(self):
        ar = self.d.connect(self.a["id"], self.b["id"], "elbow")
        self.assertEqual((ar["x"], ar["y"]), (100, 25))
        self.d.move(self.b["id"], 0, 100)
        self.assertEqual((ar["x"] + ar["w"], ar["y"] + ar["h"]), (300, 240))
        self.assertEqual(len(elbow_points(ar)), 4)
    def test_connect_vertical_anchors(self):
        c = self.d.add("rect", 0, 300, 100, 50)
        ar = self.d.connect(self.a["id"], c["id"], "straight")
        self.assertEqual((ar["x"], ar["y"]), (50, 50))
        self.assertEqual((ar["x"] + ar["w"], ar["y"] + ar["h"]), (50, 300))
    def test_delete_target_unbinds_keeps_endpoint(self):
        ar = self.d.connect(self.a["id"], self.b["id"])
        end = (ar["x"] + ar["w"], ar["y"] + ar["h"])
        self.d.delete(self.b["id"])
        self.assertIsNone(ar["bind_end"])
        self.assertEqual((ar["x"] + ar["w"], ar["y"] + ar["h"]), end)
    def test_duplicate_remaps_binding(self):
        ar = self.d.connect(self.a["id"], self.b["id"])
        new = self.d.duplicate([self.a["id"], self.b["id"], ar["id"]], 0, 300)
        nar = [e for e in new if e["kind"] == "arrow"][0]
        self.assertIn(nar["bind_start"]["id"], [e["id"] for e in new])
        self.assertEqual(nar["y"], 325)
    def test_bind_errors(self):
        with self.assertRaises(ValueError): self.d.connect(self.a["id"], self.a["id"])
        with self.assertRaises(ValueError):
            self.d.bind_arrow(self.a["id"], end_id=self.b["id"])
        ar = self.d.add("arrow", 0, 0, 10, 10)
        with self.assertRaises(ValueError):
            self.d.bind_arrow(ar["id"], end_id=self.b["id"], end_anchor=(2, .5))
    def test_svg_elbow_and_diamond(self):
        self.d.connect(self.a["id"], self.b["id"], "elbow")
        svg = self.d.to_svg()
        self.assertIn("<polyline", svg); self.assertIn("<polygon", svg)
        self.assertIn("判断?", svg)
    def test_png_diamond_pixel(self):
        r = render(self.d)
        self.assertNotEqual(r.get(360, 140), (255, 255, 255))  # 菱形中心填充
        self.assertEqual(r.get(305, 105), (255, 255, 255))     # 菱形外角空白

class FrameT(unittest.TestCase):
    def test_presets_and_contents_move(self):
        d = Document(); f = d.add_frame("phone", x=500, y=0)
        self.assertEqual((f["w"], f["h"]), FRAME_PRESETS["phone"][1:])
        c = d.add("rect", 550, 50, 80, 40); out = d.add("rect", 0, 0, 50, 50)
        self.assertEqual([e["id"] for e in d.elements_in_frame(f["id"])], [c["id"]])
        d.move(f["id"], 10, 20)
        self.assertEqual((c["x"], c["y"]), (560, 70))
        self.assertEqual((out["x"], out["y"]), (0, 0))
    def test_frame_behind_contents(self):
        d = Document(); c = d.add("rect", 50, 50, 80, 40, fill="#fde68a")
        d.add_frame("slide", x=0, y=0, w=400, h=300)
        self.assertEqual(render(d).get(90, 70), (253, 230, 138))
    def test_frame_export_cropped(self):
        d = Document(); f = d.add_frame("slide", x=100, y=100, w=400, h=300)
        d.add("rect", 150, 150, 80, 40, text="板内")
        d.add("rect", 900, 600, 80, 40, text="板外")
        svg = d.frame_svg(f["id"])
        self.assertIn('viewBox="100 100 400 300"', svg)
        self.assertIn("板内", svg); self.assertNotIn("板外", svg)
        with tempfile.TemporaryDirectory() as td:
            _, size = d.export_frame_png(f["id"], os.path.join(td, "f.png"))
            self.assertEqual(size, (400, 300))
    def test_frame_errors(self):
        d = Document()
        with self.assertRaises(ValueError): d.add_frame("nope")
        e = d.add("rect")
        with self.assertRaises(ValueError): d.elements_in_frame(e["id"])

class FlexCssT(unittest.TestCase):
    def test_flex_wrap_align(self):
        d = Document()
        ids = [d.add("rect", 0, 0, w, h)["id"] for w, h in ((100, 30), (50, 10), (100, 30))]
        r = d.flex_layout(ids, gap=10, padding=5, wrap=True,
                          container_size=180, align="center")
        self.assertEqual(r["lines"], 2)
        self.assertEqual((d.get(ids[0])["x"], d.get(ids[1])["x"]), (5, 115))
        self.assertEqual(d.get(ids[1])["y"], 15)   # 交叉轴居中
        self.assertEqual(d.get(ids[2])["y"], 45)   # 第二行
    def test_flex_column_space_between(self):
        d = Document()
        ids = [d.add("rect", 0, 0, 40, 50)["id"] for _ in range(3)]
        d.flex_layout(ids, direction="column", gap=0, justify="space-between",
                      container_size=250)
        self.assertEqual([d.get(i)["y"] for i in ids], [0, 100, 200])
    def test_flex_errors(self):
        d = Document(); e = d.add("rect")
        with self.assertRaises(ValueError): d.flex_layout([e["id"]], direction="diag")
        with self.assertRaises(ValueError): d.flex_layout([])
    def test_css_export_tokens_and_kinds(self):
        d = Document(); d.set_token("color.primary", "#2563eb"); d.set_token("size.title", 20)
        e = d.add("ellipse", 10, 20, 80, 40, rotation=30)
        d.add("diamond", 200, 20, 80, 60)
        css = d.export_css()
        self.assertIn("--color-primary: #2563eb", css)
        self.assertIn("--size-title: 20px", css)
        self.assertIn("border-radius: 50%", css)
        self.assertIn("clip-path: polygon", css)
        self.assertIn("rotate(30deg)", css)
        self.assertIn(f".el-{e['id']}", css)
    def test_color_usage_and_roundtrip(self):
        d = Document(); a = d.add("rect", 0, 0, 100, 50); b = d.add("rect", 300, 0, 100, 50)
        d.connect(a["id"], b["id"]); f = d.add_frame("square", x=0, y=200)
        self.assertGreaterEqual(d.color_usage()["#dbeafe"], 2)
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "x.json"); d.save(p); d2 = Document.load(p)
        ar = [e for e in d2.elements if e["kind"] == "arrow"][0]
        self.assertIsNotNone(ar["bind_start"])
        self.assertEqual(len(d2.frames()), 1)
        d2.move(b["id"], 50, 0)
        self.assertEqual(ar["x"] + ar["w"], 350)

if __name__ == "__main__":
    unittest.main()
