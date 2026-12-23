import json, math, os, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from designcore.core import Document, Viewport, rotated_bbox, BUILTIN_COMPONENTS, VERSION
from designcore.png_export import png_bytes, render, parse_color

class ViewportT(unittest.TestCase):
    def test_roundtrip(self):
        v = Viewport(zoom=2, offset_x=50, offset_y=-30)
        sx, sy = v.canvas_to_screen(100, 80)
        self.assertEqual((sx, sy), (250, 130))
        self.assertEqual(v.screen_to_canvas(sx, sy), (100, 80))
    def test_zoom_at_cursor_keeps_point(self):
        v = Viewport(); before = v.screen_to_canvas(400, 300)
        v.zoom_step(1, center_screen=(400, 300))
        self.assertEqual(v.zoom, 1.25)
        after = v.screen_to_canvas(400, 300)
        self.assertAlmostEqual(before[0], after[0]); self.assertAlmostEqual(before[1], after[1])
    def test_zoom_levels_and_clamp(self):
        v = Viewport()
        v.zoom_step(-1); self.assertEqual(v.zoom, 0.75)
        v.set_zoom(100); self.assertEqual(v.zoom, 8.0)
        v.set_zoom(0.001); self.assertEqual(v.zoom, 0.1)
        v.reset(); self.assertEqual((v.zoom, v.offset_x, v.zoom_percent()), (1.0, 0.0, 100))
    def test_pan_and_delta(self):
        v = Viewport(zoom=2); v.pan_by(40, -10)
        self.assertEqual(v.screen_to_canvas(40, -10), (0, 0))
        self.assertEqual(v.screen_delta_to_canvas(20, 10), (10, 5))  # 缩放时拖动距离换算
    def test_draw_select_under_zoom(self):
        # 模拟 GUI：2x 缩放+平移下在屏幕点绘制，画布坐标应正确且能选中
        v = Viewport(zoom=2, offset_x=100, offset_y=50); d = Document()
        cx, cy = v.screen_to_canvas(300, 250)
        e = d.add("rect", cx, cy, 100, 60)
        self.assertEqual((e["x"], e["y"]), (100, 100))
        hx, hy = v.screen_to_canvas(*v.canvas_to_screen(150, 130))
        self.assertEqual(d.select_at(hx, hy)["id"], e["id"])

class RotationT(unittest.TestCase):
    def test_bbox_90deg_swaps(self):
        d = Document(); e = d.add("rect", 0, 0, 200, 100, rotation=90)
        bx, by, bw, bh = rotated_bbox(e)
        self.assertAlmostEqual(bw, 100); self.assertAlmostEqual(bh, 200)
        self.assertAlmostEqual(bx, 50); self.assertAlmostEqual(by, -50)
    def test_bbox_0_and_45(self):
        d = Document(); e = d.add("rect", 10, 20, 100, 50)
        self.assertEqual(rotated_bbox(e), (10, 20, 100, 50))
        d.set_rotation(e["id"], 45)
        _, _, bw, bh = rotated_bbox(d.get(e["id"]))
        self.assertAlmostEqual(bw, (100 + 50) / math.sqrt(2), places=5)
        self.assertAlmostEqual(bw, bh)
    def test_svg_transform_and_normalize(self):
        d = Document(); e = d.add("rect", 0, 0, 100, 50, text="转", rotation=370)
        self.assertEqual(e["rotation"], 10)
        d.set_rotation(e["id"], 30)
        self.assertIn('transform="rotate(30 50 25)"', d.to_svg())
        d.rotate_by(e["id"], -30)
        self.assertNotIn("rotate(", d.to_svg())
    def test_select_rotated(self):
        d = Document(); e = d.add("rect", 0, 0, 200, 40, rotation=90)
        # 中心 (100,20)，旋转后长轴竖直：(100,100) 应命中，(190,20) 不应
        self.assertEqual(d.select_at(100, 100)["id"], e["id"])
        self.assertIsNone(d.select_at(190, 20))

class ComponentT(unittest.TestCase):
    def test_builtin_insert_grouped(self):
        d = Document(); new = d.insert_component("card", 50, 60)
        self.assertEqual(len(new), len(BUILTIN_COMPONENTS["card"]["elements"]))
        self.assertTrue(all(e["group_id"] for e in new))
        self.assertEqual(len({e["group_id"] for e in new}), 1)
        self.assertEqual(min(e["x"] for e in new), 50)
        names = [c["name"] for c in d.list_components()]
        for n in ("button", "card", "navbar", "input", "badge", "dialog"): self.assertIn(n, names)
    def test_unknown_component(self):
        with self.assertRaises(KeyError): Document().insert_component("nope")
    def test_save_custom_and_reuse_persist(self):
        d = Document(); a = d.add("rect", 200, 200, 100, 50, text="x")
        b = d.add("text", 210, 260, 80, 20, text="y", fill="none")
        d.save_as_component("mybox", [a["id"], b["id"]])
        new = d.insert_component("mybox", 0, 0)
        self.assertEqual(min(e["x"] for e in new), 0)  # 归一化坐标
        with tempfile.TemporaryDirectory() as td:
            j = os.path.join(td, "p.json"); d.save(j)
            d2 = Document.load(j)
            self.assertIn("mybox", d2.custom_components)  # 随项目持久化
            self.assertEqual(len(d2.insert_component("mybox", 500, 500)), 2)
            lib = os.path.join(td, "lib.json"); d.save_component_library(lib)
            d3 = Document(); d3.load_component_library(lib)
            self.assertIn("mybox", d3.custom_components)  # 独立组件库文件复用
    def test_save_component_errors(self):
        d = Document(); a = d.add("rect")
        with self.assertRaises(ValueError): d.save_as_component("button", [a["id"]])
        with self.assertRaises(ValueError): d.save_as_component("  ", [a["id"]])

class GroupDuplicateT(unittest.TestCase):
    def test_group_move_ungroup(self):
        d = Document(); a = d.add("rect", 0, 0, 50, 50); b = d.add("rect", 100, 0, 50, 50)
        gid = d.group([a["id"], b["id"]])
        d.move(a["id"], 10, 5)  # 移动组内任一 -> 整组
        self.assertEqual((d.get(b["id"])["x"], d.get(b["id"])["y"]), (110, 5))
        d.move_group(gid, 0, 20); self.assertEqual(d.get(a["id"])["y"], 25)
        self.assertEqual(d.expand_selection([a["id"]]), [a["id"], b["id"]])
        self.assertEqual(d.ungroup(ids=[a["id"]]), 2)
        d.move(a["id"], 100, 0); self.assertEqual(d.get(b["id"])["x"], 110)
    def test_group_needs_two(self):
        d = Document(); a = d.add("rect")
        with self.assertRaises(ValueError): d.group([a["id"]])
    def test_duplicate_offset_new_group(self):
        d = Document(); a = d.add("rect", 0, 0, 50, 50); b = d.add("ellipse", 100, 0, 50, 50)
        gid = d.group([a["id"], b["id"]])
        new = d.duplicate([a["id"], b["id"]])
        self.assertEqual(len(d.elements), 4)
        self.assertEqual((new[0]["x"], new[0]["y"]), (20, 20))
        self.assertNotEqual(new[0]["id"], a["id"])
        self.assertTrue(new[0]["group_id"] and new[0]["group_id"] != gid)
        self.assertEqual(new[0]["group_id"], new[1]["group_id"])
        d.undo(); self.assertEqual(len(d.elements), 2)
    def test_copy_paste_and_select_rect(self):
        d = Document(); a = d.add("rect", 0, 0, 50, 50); d.add("rect", 500, 500, 50, 50)
        clip = d.copy([a["id"]]); new = d.paste(clip, dx=5, dy=5)
        self.assertEqual((new[0]["x"], new[0]["y"]), (5, 5))
        self.assertEqual(set(d.select_in_rect(-10, -10, 100, 100)), {a["id"], new[0]["id"]})

class PngT(unittest.TestCase):
    def _decode(self, data):
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        w, h = struct.unpack(">II", data[16:24])
        self.assertEqual(data[24], 8); self.assertEqual(data[25], 2)  # 8bit RGB
        idat = b""; i = 8
        while i < len(data):
            ln, tag = struct.unpack(">I", data[i:i+4])[0], data[i+4:i+8]
            if tag == b"IDAT": idat += data[i+8:i+8+ln]
            i += 12 + ln
        raw = zlib.decompress(idat)
        self.assertEqual(len(raw), h * (1 + w * 3))
        def px(x, y):
            off = y * (1 + w * 3) + 1 + x * 3
            return tuple(raw[off:off+3])
        return w, h, px
    def test_png_header_size_pixels(self):
        d = Document(width=200, height=100)
        d.add("rect", 20, 20, 80, 40, fill="#ff0000", stroke="#000000")
        data, size = png_bytes(d)
        w, h, px = self._decode(data)
        self.assertEqual((w, h), (200, 100)); self.assertEqual(size, (200, 100))
        self.assertEqual(px(60, 40), (255, 0, 0))       # 矩形内部填充
        self.assertEqual(px(20, 40), (0, 0, 0))         # 描边
        self.assertEqual(px(190, 90), (255, 255, 255))  # 背景
    def test_png_scale_ellipse_line_pen_arrow(self):
        d = Document(width=200, height=200)
        d.add("ellipse", 20, 20, 80, 80, fill="#00ff00", stroke="#00ff00")
        d.add("line", 120, 20, 60, 0, stroke="#0000ff", fill="none", stroke_width=3)
        d.add("arrow", 20, 140, 100, 0, stroke="#000000", fill="none", stroke_width=3)
        d.add("pen", points=[[150, 140], [180, 170]], stroke="#ff00ff", fill="none", stroke_width=3)
        data, size = png_bytes(d, scale=2)
        w, h, px = self._decode(data)
        self.assertEqual((w, h), (400, 400))
        self.assertEqual(px(120, 120), (0, 255, 0))    # 椭圆中心 (60,60)*2
        self.assertEqual(px(300, 40), (0, 0, 255))     # 直线 (150,20)*2
        self.assertEqual(px(100, 280), (0, 0, 0))      # 箭头线身
        self.assertEqual(px(330, 310), (255, 0, 255))  # 手绘中点
    def test_png_rotated_and_text_placeholder(self):
        d = Document(width=200, height=200)
        d.add("rect", 50, 90, 100, 20, fill="#ff0000", stroke="#ff0000", rotation=90)
        d.add("text", 10, 10, 100, 24, text="你好", fill="none")
        r = render(d)
        self.assertEqual(r.get(100, 60), (255, 0, 0))   # 旋转后竖条上部
        self.assertEqual(r.get(60, 100), (255, 255, 255))
        # 文本占位框虚线边框存在灰色像素
        grays = sum(1 for y in range(5, 45) for x in range(5, 120) if r.get(x, y) == (156, 163, 175))
        self.assertGreater(grays, 5)
    def test_png_export_file_and_bad_scale(self):
        d = Document(width=60, height=40); d.add("rect", 5, 5, 20, 20)
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "a.png"); path, size = d.export_png(p)
            self.assertEqual(size, (60, 40))
            with open(p, "rb") as f: self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(ValueError): png_bytes(d, scale=10)
        self.assertIsNone(parse_color("none")); self.assertEqual(parse_color("#f00"), (255, 0, 0))

class CompatT(unittest.TestCase):
    def test_v10_json_loads(self):
        old = {"format": "puppy-design", "version": "1.0.0", "name": "旧", "width": 800,
               "height": 600, "background": "#ffffff",
               "elements": [{"id": "abc", "kind": "rect", "x": 0, "y": 0, "w": 10, "h": 10,
                             "text": "", "points": [], "stroke": "#000", "fill": "#fff",
                             "stroke_width": 2, "font_size": 18}]}
        d = Document.from_dict(old)
        self.assertEqual(d.elements[0]["rotation"], 0)
        self.assertIsNone(d.elements[0]["group_id"])
        self.assertEqual(VERSION, "1.3.0")
    def test_demo_has_component_and_rotation(self):
        from designcore.core import demo_document
        d = demo_document()
        self.assertTrue(d.groups()); self.assertTrue(any(e.get("rotation") for e in d.elements))
        self.assertIn("rotate(", d.to_svg())

if __name__ == "__main__": unittest.main()
