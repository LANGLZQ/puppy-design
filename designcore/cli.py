import argparse, json, os, sys
from .core import Document, demo_document, VERSION, FRAME_PRESETS
from . import designmd, autolayout

def main(argv=None):
    p = argparse.ArgumentParser(prog="puppy-design", description="小狗设计：本地矢量/白板设计工具")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui"); sub.add_parser("version")
    d = sub.add_parser("demo"); d.add_argument("--out", default=".")
    i = sub.add_parser("info"); i.add_argument("file")
    e = sub.add_parser("export"); e.add_argument("file"); e.add_argument("svg")
    ep = sub.add_parser("export-png", help="导出 PNG（纯标准库光栅化，文本为占位框）")
    ep.add_argument("file"); ep.add_argument("png"); ep.add_argument("--scale", type=float, default=1.0)
    c = sub.add_parser("components", help="列出组件库（内置+项目自定义）")
    c.add_argument("--file", help="可选：项目 JSON，含其自定义组件")
    ins = sub.add_parser("insert-component", help="把组件插入项目并另存")
    ins.add_argument("file"); ins.add_argument("name"); ins.add_argument("out")
    ins.add_argument("--x", type=float, default=100); ins.add_argument("--y", type=float, default=100)
    sr = sub.add_parser("search", help="场景文本搜索"); sr.add_argument("file"); sr.add_argument("query")
    tk = sub.add_parser("tokens", help="设计令牌 list/export/import/set")
    tk.add_argument("file"); tk.add_argument("action", choices=["list", "export", "import", "set"])
    tk.add_argument("args", nargs="*")
    ar = sub.add_parser("arrange", help="翻转/均布/网格/隐藏/锁定后另存")
    ar.add_argument("file"); ar.add_argument("out")
    ar.add_argument("--mode", required=True,
                    choices=["flip-h", "flip-v", "distribute-x", "distribute-y",
                             "grid", "hide", "show", "lock", "unlock"])
    ar.add_argument("--ids", default="", help="逗号分隔元素 id，空=全部可见元素")
    ar.add_argument("--cols", type=int, default=3)
    dm = sub.add_parser("designmd", help="DESIGN.md 设计系统导入/导出")
    dm.add_argument("action", choices=["import", "export"])
    dm.add_argument("src"); dm.add_argument("dst")
    dm.add_argument("--project", help="import 时要应用到的项目 JSON（默认 src 同目录新建）")
    ls = sub.add_parser("list", help="列元素 id/类型/文字/位置"); ls.add_argument("file")
    cn = sub.add_parser("connect", help="绑定箭头连接两元素（移动跟随）")
    cn.add_argument("file"); cn.add_argument("start"); cn.add_argument("end"); cn.add_argument("out")
    cn.add_argument("--type", choices=["elbow", "straight"], default="elbow")
    fr = sub.add_parser("frames", help="画板 list/add/export-svg/export-png")
    fr.add_argument("action", choices=["list", "add", "export-svg", "export-png"])
    fr.add_argument("args", nargs="*")
    fr.add_argument("--preset", default="phone"); fr.add_argument("--x", type=float, default=60)
    fr.add_argument("--y", type=float, default=60)
    fx = sub.add_parser("flex", help="Flex 自动布局（换行/对齐/分布）")
    fx.add_argument("file"); fx.add_argument("out")
    fx.add_argument("--ids", default="", help="逗号分隔，空=全部非画板元素（按图层序）")
    fx.add_argument("--direction", choices=["row", "column"], default="row")
    fx.add_argument("--gap", type=float, default=16); fx.add_argument("--padding", type=float, default=0)
    fx.add_argument("--align", choices=["start", "center", "end"], default="start")
    fx.add_argument("--justify", choices=["start", "center", "end", "space-between"], default="start")
    fx.add_argument("--wrap", action="store_true"); fx.add_argument("--container", type=float)
    cs = sub.add_parser("css", help="导出 CSS（令牌变量+元素定位）")
    cs.add_argument("file"); cs.add_argument("out", nargs="?")
    sub.add_parser("audit", help="布局评审：对比度/对齐/间距评分").add_argument("file")
    va = sub.add_parser("variants", help="组件变体 list/insert（状态×尺寸）")
    va.add_argument("action", choices=["list", "insert"]); va.add_argument("args", nargs="*")
    va.add_argument("--x", type=float, default=100); va.add_argument("--y", type=float, default=100)
    pr = sub.add_parser("presets", help="内置设计系统预设 list/apply")
    pr.add_argument("action", choices=["list", "apply"]); pr.add_argument("args", nargs="*")
    al = sub.add_parser("autolayout", help="Auto Layout 排版全部可见元素后另存（row/col/gap/padding/justify/align/wrap）")
    al.add_argument("file"); al.add_argument("out")
    al.add_argument("--direction", default="row", choices=["row","col"]); al.add_argument("--gap", type=float, default=16)
    al.add_argument("--padding", type=float, default=24); al.add_argument("--width", type=float); al.add_argument("--height", type=float)
    al.add_argument("--justify", default="start", choices=list(autolayout.JUSTIFY)); al.add_argument("--align", default="start", choices=list(autolayout.ALIGN))
    al.add_argument("--wrap", action="store_true"); al.add_argument("--css", action="store_true", help="同时打印等价 CSS")
    a = p.parse_args(argv)
    try:
        if a.cmd in (None, "gui"):
            from .gui import run_gui; return run_gui()
        if a.cmd == "version": print(f"puppy-design {VERSION}")
        elif a.cmd == "demo":
            os.makedirs(a.out, exist_ok=True)
            doc = demo_document()
            j = os.path.join(a.out, "demo.puppy-design.json")
            s = os.path.join(a.out, "demo.svg"); png = os.path.join(a.out, "demo.png")
            doc.save(j); doc.export_svg(s); _, size = doc.export_png(png)
            print(f"已生成 {j}、{s} 和 {png}（{size[0]}x{size[1]}，{len(doc.elements)} 个元素）")
        elif a.cmd == "info":
            doc = Document.load(a.file)
            print(json.dumps({"name": doc.name, "size": [doc.width, doc.height],
                              "elements": len(doc.elements),
                              "kinds": [e["kind"] for e in doc.elements],
                              "groups": {g: len(m) for g, m in doc.groups().items()},
                              "rotated": sum(1 for e in doc.elements if e.get("rotation")),
                              "custom_components": list(doc.custom_components),
                              "tokens": doc.tokens,
                              "hidden": sum(1 for e in doc.elements if e.get("hidden")),
                              "locked": sum(1 for e in doc.elements if e.get("locked")),
                              "frames": [{"id": f["id"], "name": f["text"],
                                          "size": [abs(f["w"]), abs(f["h"])],
                                          "contents": len(doc.elements_in_frame(f["id"]))}
                                         for f in doc.frames()],
                              "bound_arrows": sum(1 for e in doc.elements
                                                  if e.get("bind_start") or e.get("bind_end")),
                              "colors": doc.color_usage()},
                             ensure_ascii=False, indent=2))
        elif a.cmd == "export":
            Document.load(a.file).export_svg(a.svg); print("已导出 SVG:", a.svg)
        elif a.cmd == "export-png":
            _, size = Document.load(a.file).export_png(a.png, scale=a.scale)
            print(f"已导出 PNG: {a.png}（{size[0]}x{size[1]}，文本为占位框，带字请用 SVG）")
        elif a.cmd == "components":
            doc = Document.load(a.file) if a.file else Document()
            for comp in doc.list_components():
                print(f"{comp['name']}\t{comp['label']}\t{'内置' if comp['builtin'] else '自定义'}"
                      f"\t{comp['elements']} 个元素")
        elif a.cmd == "insert-component":
            doc = Document.load(a.file)
            new = doc.insert_component(a.name, a.x, a.y); doc.save(a.out)
            print(f"已插入组件 {a.name}（{len(new)} 个元素）-> {a.out}")
        elif a.cmd == "search":
            doc = Document.load(a.file)
            for eid in doc.search_text(a.query):
                e = doc.get(eid); print(eid, e["kind"], e["text"])
        elif a.cmd == "tokens":
            doc = Document.load(a.file)
            if a.action == "list":
                for k in sorted(doc.tokens): print(k, doc.tokens[k])
            elif a.action == "export":
                print(json.dumps(doc.export_tokens(), ensure_ascii=False, indent=2))
            elif a.action == "import":
                with open(a.args[0], encoding="utf-8") as f: data = json.load(f)
                print(f"已导入 {doc.import_tokens(data)} 个令牌")
                doc.save(a.args[1] if len(a.args) > 1 else a.file)
            elif a.action == "set":
                raw = a.args[1]
                try: value = float(raw) if "." in raw else int(raw)
                except ValueError: value = raw
                doc.set_token(a.args[0], value)
                doc.save(a.args[2] if len(a.args) > 2 else a.file)
                print(f"令牌 {a.args[0]} = {value}（引用元素已联动更新）")
        elif a.cmd == "arrange":
            doc = Document.load(a.file)
            ids = [i for i in a.ids.split(",") if i] or \
                [e["id"] for e in doc.elements if not e.get("hidden")]
            if a.mode == "flip-h": doc.flip(ids, "horizontal")
            elif a.mode == "flip-v": doc.flip(ids, "vertical")
            elif a.mode == "distribute-x": doc.distribute(ids, "x")
            elif a.mode == "distribute-y": doc.distribute(ids, "y")
            elif a.mode == "grid": doc.arrange_grid(ids, cols=a.cols)
            elif a.mode == "hide": doc.set_hidden(ids, True)
            elif a.mode == "show": doc.set_hidden(ids, False)
            elif a.mode == "lock": doc.set_locked(ids, True)
            elif a.mode == "unlock": doc.set_locked(ids, False)
            doc.save(a.out); print(f"已 {a.mode} {len(ids)} 个元素 -> {a.out}")
        elif a.cmd == "designmd":
            if a.action == "export":
                doc = Document.load(a.src)
                with open(a.dst, "w", encoding="utf-8") as f: f.write(designmd.export_design_md(doc))
                print("已导出 DESIGN.md:", a.dst)
            else:
                with open(a.src, encoding="utf-8") as f: system = designmd.parse_design_md(f.read())
                doc = Document.load(a.project) if a.project else Document(system["name"])
                n = designmd.apply_design_system(doc, system, recolor=True)
                doc.save(a.dst)
                print(f"已解析「{system['name']}」：{len(system['colors'])} 色/"
                      f"{len(system['font_sizes'])} 档字号/间距 {system['spacing']}，"
                      f"应用 {n} 个令牌 -> {a.dst}")
        elif a.cmd == "list":
            for e in Document.load(a.file).elements:
                print(e["id"], e["kind"], f"({e['x']:g},{e['y']:g} {e['w']:g}x{e['h']:g})",
                      e.get("text") or "")
        elif a.cmd == "connect":
            doc = Document.load(a.file)
            ar = doc.connect(a.start, a.end, a.type); doc.save(a.out)
            print(f"已连接 {a.start} -> {a.end}（{a.type} 箭头 {ar['id']}，移动跟随）-> {a.out}")
        elif a.cmd == "frames":
            if a.action == "list":
                for k, (label, w, h) in FRAME_PRESETS.items(): print(k, label)
                if a.args:
                    for f in Document.load(a.args[0]).frames():
                        print("画板", f["id"], f["text"], f"{abs(f['w']):g}x{abs(f['h']):g}")
            elif a.action == "add":
                doc = Document.load(a.args[0])
                f = doc.add_frame(a.preset, x=a.x, y=a.y); doc.save(a.args[1])
                print(f"已加画板 {f['text']}（{f['id']}）-> {a.args[1]}")
            else:
                doc = Document.load(a.args[0])
                if a.action == "export-svg":
                    doc.export_frame_svg(a.args[1], a.args[2])
                else:
                    doc.export_frame_png(a.args[1], a.args[2])
                print(f"已导出画板 {a.args[1]} -> {a.args[2]}")
        elif a.cmd == "flex":
            doc = Document.load(a.file)
            ids = [i for i in a.ids.split(",") if i] or \
                [e["id"] for e in doc.elements if e["kind"] != "frame" and not e.get("hidden")]
            r = doc.flex_layout(ids, direction=a.direction, gap=a.gap, padding=a.padding,
                                align=a.align, justify=a.justify, wrap=a.wrap,
                                container_size=a.container)
            doc.save(a.out)
            print(f"已 Flex {a.direction} 布局 {len(ids)} 个（{r['lines']} 行/列，"
                  f"{r['width']:g}x{r['height']:g}）-> {a.out}")
        elif a.cmd == "css":
            css = Document.load(a.file).export_css()
            if a.out:
                with open(a.out, "w", encoding="utf-8") as f: f.write(css)
                print("已导出 CSS:", a.out)
            else: print(css, end="")
        elif a.cmd == "audit":
            r = designmd.audit_document(Document.load(a.file))
            print(f"布局评审 {r['score']}/100（{r['grade']}），{len(r['issues'])} 条问题")
            for i in r["issues"]:
                print(f"  [{i['level']}] {i['message']}")
            if not r["issues"]: print("  没发现可计算的问题（审美仍需人眼）")
        elif a.cmd == "variants":
            if a.action == "list":
                for s in designmd.variant_specs():
                    print(s["component"], s["state"], s["size"])
            else:
                doc = Document.load(a.args[0])
                ids = designmd.insert_variant(doc, a.args[1], a.args[2], a.args[3], x=a.x, y=a.y)
                doc.save(a.args[4]); print(f"已插入变体 {a.args[1]}/{a.args[2]}/{a.args[3]}（{len(ids)} 元素）-> {a.args[4]}")
        elif a.cmd == "presets":
            if a.action == "list":
                for k, s in designmd.BUILTIN_SYSTEMS.items():
                    print(k, s["name"], "主色", s["roles"]["primary"], "背景", s["roles"]["background"])
            else:
                doc = Document.load(a.args[0])
                system = designmd.BUILTIN_SYSTEMS.get(a.args[1])
                if not system: raise ValueError(f"预设可选 {tuple(designmd.BUILTIN_SYSTEMS)}")
                n = designmd.apply_design_system(doc, system, recolor=True)
                doc.save(a.args[2]); print(f"已应用预设 {a.args[1]}（{n} 令牌）-> {a.args[2]}")
        elif a.cmd == "autolayout":
            doc = Document.load(a.file)
            vis = [e for e in doc.elements if not e.get("hidden")]
            r = autolayout.layout(vis, width=a.width, height=a.height, direction=a.direction,
                                  gap=a.gap, padding=a.padding, justify=a.justify, align=a.align, wrap=a.wrap)
            by_id = {e["id"]: e for e in r["elements"]}
            doc.elements = [by_id.get(e["id"], e) for e in doc.elements]
            doc.save(a.out); print(f"已 Auto Layout {len(vis)} 元素 {r['width']:.0f}x{r['height']:.0f} {r['lines']} 行 -> {a.out}")
            if a.css: print(autolayout.to_css(a.direction, a.gap, a.padding, a.justify, a.align, a.wrap))
    except (ValueError, KeyError, OSError, IndexError) as ex:
        print("错误：", ex, file=sys.stderr); return 1
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
