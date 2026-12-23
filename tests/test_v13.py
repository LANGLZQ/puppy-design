import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from designcore.core import Document, demo_document
from designcore.designmd import (parse_design_md, export_design_md,
    apply_design_system, system_to_tokens, contrast_ratio, wcag_grade,
    audit_document, insert_variant, variant_specs, BUILTIN_SYSTEMS,
    normalize_hex)

SAMPLE = """# Acme DESIGN.md
## 1. Visual Theme & Atmosphere
干净克制。
## 2. Color Palette & Roles
| 名称 | 颜色 | 角色 |
|---|---|---|
| Primary | `#0f766e` | 主色 |
| Background | `#fafaf9` | 背景 |
| Text | `#1c1917` | 正文 |
- **Danger** (#dc2626) 错误提示
--color-border: #e7e5e4;
## 3. Typography Rules
- font-family: Inter, PingFang SC, sans-serif
| 标题 | 28px |
| 正文 | 16px |
| 小字 | 12px |
## 5. Layout Principles
- spacing scale: 4, 8, 16, 24, 32
- border-radius: 10px
"""

class TestDesignMd(unittest.TestCase):
    def test_parse_colors_roles(self):
        s = parse_design_md(SAMPLE)
        self.assertEqual(s["roles"]["primary"], "#0f766e")
        self.assertEqual(s["roles"]["background"], "#fafaf9")
        self.assertEqual(s["roles"]["danger"], "#dc2626")
        self.assertIn("border", s["colors"].values().__class__ and s["roles"] or s["colors"])
    def test_parse_typography_spacing_radius(self):
        s = parse_design_md(SAMPLE)
        self.assertIn("Inter", s["font_family"])
        self.assertEqual(s["font_sizes"], [12, 16, 28])
        self.assertEqual(s["spacing"], [4, 8, 16, 24, 32])
        self.assertEqual(s["radius"], 10)
        self.assertGreaterEqual(len(s["sections"]), 4)
    def test_parse_empty_raises(self):
        with self.assertRaises(ValueError):
            parse_design_md("  ")
    def test_tokens_and_apply(self):
        doc = demo_document()
        s = parse_design_md(SAMPLE)
        tokens = system_to_tokens(s)
        self.assertEqual(tokens["color.primary"], "#0f766e")
        n = apply_design_system(doc, s)
        self.assertGreater(n, 5)
        self.assertEqual(doc.tokens["color.primary"], "#0f766e")
        self.assertEqual(doc.background, "#fafaf9")
    def test_apply_links_token_refs(self):
        doc = Document()
        el = doc.add("rect", 0, 0, 100, 40)
        doc.set_token("color.primary", "#111111")
        doc.apply_token([el["id"]], "color.primary", "fill")
        apply_design_system(doc, parse_design_md(SAMPLE))
        self.assertEqual(doc.get(el["id"])["fill"], "#0f766e")
    def test_export_roundtrip(self):
        doc = demo_document()
        doc.set_token("color.primary", "#0f766e")
        md = export_design_md(doc)
        for sec in ("Color Palette", "Typography", "Layout Principles",
                    "Do's and Don'ts", "Agent Prompt"):
            self.assertIn(sec, md)
        s = parse_design_md(md)
        self.assertEqual(s["roles"].get("primary"), "#0f766e")
    def test_builtin_presets_apply(self):
        for key, system in BUILTIN_SYSTEMS.items():
            doc = Document()
            self.assertGreater(apply_design_system(doc, system), 8, key)
            self.assertEqual(doc.background, system["roles"]["background"])

class TestAudit(unittest.TestCase):
    def test_contrast_known_values(self):
        self.assertAlmostEqual(contrast_ratio("#000000", "#ffffff"), 21.0, places=1)
        self.assertAlmostEqual(contrast_ratio("#ffffff", "#ffffff"), 1.0, places=2)
        self.assertEqual(wcag_grade(21), "AAA")
        self.assertEqual(wcag_grade(4.6), "AA")
        self.assertEqual(wcag_grade(2.0), "不达标")
        self.assertEqual(normalize_hex("#abc"), "#aabbcc")
    def test_audit_flags_low_contrast_and_out_of_canvas(self):
        doc = Document(width=400, height=300)
        doc.add("text", 10, 10, 200, 24, text="看不清的字", stroke="#cccccc", fill="none")
        doc.add("rect", 380, 280, 100, 60)
        r = audit_document(doc)
        codes = {i["code"] for i in r["issues"]}
        self.assertIn("contrast", codes)
        self.assertIn("out-of-canvas", codes)
        self.assertLess(r["score"], 100)
    def test_audit_clean_doc_high_score(self):
        doc = Document(width=800, height=600)
        doc.add("text", 40, 40, 300, 32, text="标题", stroke="#111827",
                fill="none", font_size=28)
        doc.add("text", 40, 96, 300, 24, text="正文内容", stroke="#374151",
                fill="none", font_size=16)
        r = audit_document(doc)
        self.assertGreaterEqual(r["score"], 90)
    def test_audit_align_near_miss(self):
        doc = Document()
        doc.add("rect", 100, 40, 120, 40)
        doc.add("rect", 104, 120, 120, 40)
        codes = {i["code"] for i in audit_document(doc)["issues"]}
        self.assertIn("align-near-miss", codes)
    def test_audit_text_on_dark_button_ok(self):
        doc = Document()
        doc.add("rect", 40, 40, 160, 48, fill="#2563eb", stroke="#2563eb")
        doc.add("text", 90, 52, 60, 24, text="按钮", stroke="#ffffff", fill="none")
        codes = {i["code"] for i in audit_document(doc)["issues"]}
        self.assertNotIn("contrast", codes)

class TestVariants(unittest.TestCase):
    def test_variant_specs_matrix(self):
        specs = variant_specs()
        self.assertEqual(len(specs), 4 * 5 * 3)
    def test_insert_variant_state_size(self):
        doc = Document()
        ids = insert_variant(doc, "button", "danger", "lg", x=50, y=60)
        els = [doc.get(i) for i in ids]
        self.assertEqual(els[0]["fill"], "#dc2626")
        self.assertAlmostEqual(els[0]["w"], 160 * 1.35)
        self.assertTrue(all(e["group_id"] for e in els))
    def test_insert_variant_with_system_color(self):
        doc = Document()
        ids = insert_variant(doc, "button", "primary", "sm",
                             system=BUILTIN_SYSTEMS["warm-paper"])
        self.assertEqual(doc.get(ids[0])["fill"], "#b45309")
    def test_insert_variant_bad_args(self):
        doc = Document()
        for args in [("dialog", "primary", "md"), ("button", "neon", "md"),
                     ("button", "primary", "xxl")]:
            with self.assertRaises(ValueError):
                insert_variant(doc, *args)

class TestCliV13(unittest.TestCase):
    def test_cli_designmd_audit_variant(self):
        from designcore.cli import main
        with tempfile.TemporaryDirectory() as d:
            proj = os.path.join(d, "p.json"); demo_document().save(proj)
            md = os.path.join(d, "DESIGN.md")
            self.assertEqual(main(["designmd", "export", proj, md]), 0)
            self.assertTrue(os.path.getsize(md) > 200)
            out = os.path.join(d, "out.json")
            self.assertEqual(main(["designmd", "import", md, out, "--project", proj]), 0)
            self.assertEqual(main(["audit", proj]), 0)
            self.assertEqual(main(["variants", "list"]), 0)
            self.assertEqual(main(["variants", "insert", proj, "button",
                                   "danger", "lg", out]), 0)
            self.assertEqual(main(["presets", "apply", proj, "dark-pro", out]), 0)
            self.assertEqual(Document.load(out).background, "#0f172a")

if __name__ == "__main__":
    unittest.main()
