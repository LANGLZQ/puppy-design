import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from designcore.core import Document, Viewport, VERSION, minimap_layout
from designcore.png_export import render, parse_color

class V12(unittest.TestCase):
    def test_version(self): self.assertEqual(VERSION, "1.3.0")
    def test_hidden_locked_not_selectable_or_exported(self):
        d = Document(); a = d.add("rect", 0, 0, 100, 100, text="藏", fill="#ff0000")
        b = d.add("rect", 200, 0, 100, 100, text="锁")
        d.set_hidden([a["id"]]); d.set_locked([b["id"]])
        self.assertIsNone(d.select_at(50, 50)); self.assertIsNone(d.select_at(250, 50))
        self.assertEqual(d.select_in_rect(0, 0, 400, 200), [])
        self.assertNotIn("藏", d.to_svg())
        r = render(d, 1.0); self.assertNotEqual(r.get(50, 50), (255, 0, 0))
        d.set_hidden([a["id"]], False); self.assertEqual(d.select_at(50, 50)["id"], a["id"])
        d.undo(); self.assertTrue(d.get(a["id"])["hidden"])  # 撤销恢复隐藏
    def test_search_text(self):
        d = Document(); d.add("rect", text="Hello 世界"); d.add("text", text="hello again"); d.add("rect", text="别")
        self.assertEqual(len(d.search_text("HELLO")), 2)
        self.assertEqual(len(d.search_text("世界")), 1); self.assertEqual(d.search_text("  "), [])
    def test_flip_horizontal_arrow_and_pen(self):
        d = Document(); a = d.add("rect", 0, 0, 100, 50); b = d.add("arrow", 200, 25, 100, 0)
        p = d.add("pen", points=[[0, 100], [50, 120]], fill="none")
        d.flip([a["id"], b["id"]], "horizontal")  # 包围盒 0..300, cx=150
        self.assertEqual(d.get(a["id"])["x"], 200); self.assertEqual(d.get(b["id"])["x"], 100)
        self.assertEqual(d.get(b["id"])["w"], -100)  # 箭头方向镜像
        d.flip([p["id"]], "vertical"); self.assertEqual(d.get(p["id"])["points"][0][1], 120)
        with self.assertRaises(ValueError): d.flip([a["id"]], "diagonal")
    def test_distribute_and_grid(self):
        d = Document(); ids = [d.add("rect", x, 0, 100, 50)["id"] for x in (0, 130, 400)]
        gap = d.distribute(ids, "x"); self.assertEqual(gap, 100)
        self.assertEqual(sorted(d.get(i)["x"] for i in ids), [0, 200, 400])
        ids2 = [d.add("rect", 0, 500, 50, 50)["id"] for _ in range(4)]
        d.distribute(ids2, "x", gap=10)
        self.assertEqual([d.get(i)["x"] for i in ids2], [0, 60, 120, 180])
        d.arrange_grid(ids2, cols=2, gap_x=10, gap_y=10)
        self.assertEqual([(d.get(i)["x"], d.get(i)["y"]) for i in ids2],
                         [(0, 500), (60, 500), (0, 560), (60, 560)])
        with self.assertRaises(ValueError): d.distribute(ids[:2], "x")
    def test_tokens_linkage_and_dtcg_roundtrip(self):
        d = Document(); a = d.add("rect", fill="#000000")
        d.set_token("color.primary", "#2563eb"); d.apply_token([a["id"]], "color.primary", "fill")
        d.set_token("color.primary", "#dc2626")
        self.assertEqual(d.get(a["id"])["fill"], "#dc2626")  # 联动更新
        exp = d.export_tokens(); self.assertEqual(exp["color"]["primary"]["$type"], "color")
        d2 = Document(); self.assertEqual(d2.import_tokens(exp), 1)
        self.assertEqual(d2.tokens["color.primary"], "#dc2626")
        with self.assertRaises(ValueError): d.apply_token([a["id"]], "color.primary", "font_size")
        d.delete_token("color.primary")
        self.assertEqual(d.get(a["id"])["fill"], "#dc2626"); self.assertEqual(d.get(a["id"])["token_refs"], {})
        d.undo(); self.assertIn("color.primary", d.tokens)
    def test_tokens_persist_and_old_json_compat(self):
        d = Document(); d.set_token("size.title", 20); a = d.add("text", text="题")
        d.apply_token([a["id"]], "size.title", "font_size")
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "x.json"); d.save(p); d2 = Document.load(p)
        self.assertEqual(d2.tokens, {"size.title": 20})
        self.assertEqual(d2.get(a["id"])["token_refs"], {"font_size": "size.title"})
        old = {"format": "puppy-design", "elements": [{"kind": "rect", "x": 0, "y": 0, "w": 10, "h": 10}]}
        d3 = Document.from_dict(old); self.assertEqual(d3.tokens, {})
        self.assertFalse(d3.elements[0]["hidden"])
    def test_minimap_layout(self):
        lay = minimap_layout(1200, 800, Viewport(zoom=2, offset_x=-600, offset_y=-400),
                             1200, 800, 180, 120)
        self.assertAlmostEqual(lay["scale"], 0.15)
        vx, vy, vw, vh = lay["viewport"]
        self.assertTrue(0 <= vx <= 180 and 0 <= vy <= 120 and vw >= 2 and vh >= 2)
        lay2 = minimap_layout(1200, 800, Viewport(), 1200, 800)
        self.assertGreater(lay2["viewport"][2], lay["viewport"][2])  # 缩小看得更全
if __name__ == "__main__": unittest.main()
