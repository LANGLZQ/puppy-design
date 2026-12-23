import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from designcore.core import Document, demo_document, snap

class T(unittest.TestCase):
    def test_add_kinds(self):
        d = Document()
        for k in ("rect","ellipse","line","arrow","text"): d.add(k, 0, 0, 10, 10, text="x")
        d.add("pen", points=[[0,0],[10,10]])
        self.assertEqual(len(d.elements), 6)
    def test_bad_kind(self):
        with self.assertRaises(ValueError): Document().add("star")
    def test_undo_redo(self):
        d = Document(); d.add("rect"); self.assertTrue(d.undo()); self.assertEqual(len(d.elements),0)
        self.assertTrue(d.redo()); self.assertEqual(len(d.elements),1)
    def test_delete_and_move(self):
        d = Document(); e = d.add("rect", 0, 0, 100, 50); d.move(e["id"], 10, 5)
        self.assertEqual((d.get(e["id"])["x"], d.get(e["id"])["y"]), (10,5))
        d.delete(e["id"]); self.assertEqual(len(d.elements),0)
    def test_select_topmost(self):
        d = Document(); d.add("rect",0,0,100,100); top=d.add("rect",10,10,100,100)
        self.assertEqual(d.select_at(50,50)["id"], top["id"]); self.assertIsNone(d.select_at(999,999))
    def test_layer_order(self):
        d = Document(); a=d.add("rect"); b=d.add("rect")
        self.assertTrue(d.send_backward(b["id"])); self.assertEqual(d.elements[0]["id"], b["id"])
        d.bring_to_front(b["id"]); self.assertEqual(d.elements[-1]["id"], b["id"])
        d.send_to_back(b["id"]); self.assertEqual(d.elements[0]["id"], b["id"])
    def test_align_and_snap(self):
        d = Document(); a=d.add("rect",50,10,100,50); b=d.add("rect",200,80,100,50)
        d.align([a["id"],b["id"]], "left"); self.assertEqual(d.get(b["id"])["x"], 50)
        d.align([a["id"],b["id"]], "top"); self.assertEqual(d.get(b["id"])["y"], 10)
        self.assertEqual(snap(47,10),50); self.assertEqual(snap(44,10),40)
    def test_json_roundtrip_and_svg(self):
        d = demo_document()
        with tempfile.TemporaryDirectory() as td:
            j=os.path.join(td,"a.json"); s=os.path.join(td,"a.svg")
            d.save(j); d2=Document.load(j); self.assertEqual(len(d2.elements), len(d.elements))
            d.export_svg(s); svg=open(s,encoding="utf-8").read()
            self.assertIn("<svg", svg); self.assertIn("开始", svg); self.assertIn("polyline", svg)
            self.assertIn('marker-end="url(#arrow)"', svg)
    def test_svg_escapes_text(self):
        d=Document(); d.add("text",0,0,text="<script>&")
        self.assertIn("&lt;script&gt;&amp;", d.to_svg())
    def test_bad_json_format(self):
        with self.assertRaises(ValueError): Document.from_dict({"format":"other"})
if __name__ == "__main__": unittest.main()
