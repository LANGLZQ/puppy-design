"""tkinter 画布 GUI：工具栏、拖拽绘制、缩放平移、多选/分组/复制、组件库、旋转、保存/导出。
所有鼠标坐标经 Viewport 换算到画布坐标，缩放后绘制/选中依然准确。"""
import math
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from .core import (Document, Viewport, demo_document, minimap_layout,
                   rotate_point, element_center)

TOOLS = [("select", "选择"), ("pan", "平移"), ("rect", "矩形"), ("ellipse", "椭圆"),
         ("diamond", "菱形"), ("line", "直线"), ("arrow", "箭头"), ("text", "文本"), ("pen", "手绘")]

class App:
    def __init__(self, root):
        self.root = root; root.title("小狗设计 puppy-design v1.4.0")
        root.geometry("1160x780"); root.configure(bg="#f3f4f6")
        self.doc = demo_document(); self.tool = "select"
        self.view = Viewport(); self.selected_ids = []; self.clipboard = []
        self.start = None; self.pen_points = []; self.drag_last = None
        self.pan_last = None; self._drag_pushed = False
        bar = tk.Frame(root, bg="#ffffff", pady=6); bar.pack(fill="x")
        self.tool_btns = {}
        for key, label in TOOLS:
            b = tk.Button(bar, text=label, command=lambda k=key: self.set_tool(k), relief="flat", padx=9)
            b.pack(side="left", padx=2); self.tool_btns[key] = b
        tk.Label(bar, text=" | ", bg="#ffffff").pack(side="left")
        for label, fn in [("撤销", self.undo), ("重做", self.redo), ("删除", self.delete),
                          ("复制", self.duplicate), ("成组", self.group_sel), ("解组", self.ungroup_sel),
                          ("旋转+15°", lambda: self.rotate_sel(15)), ("旋转…", self.rotate_dialog),
                          ("上移层", lambda: self.layer(1)), ("下移层", lambda: self.layer(-1)),
                          ("左对齐", lambda: self.align("left")), ("顶对齐", lambda: self.align("top")),
                          ("翻转↔", lambda: self.flip_sel("horizontal")),
                          ("翻转↕", lambda: self.flip_sel("vertical")),
                          ("横均布", lambda: self.distribute_sel("x")),
                          ("纵均布", lambda: self.distribute_sel("y")),
                          ("隐藏", self.hide_sel), ("锁定", self.lock_sel),
                          ("搜索", self.search_sel)]:
            tk.Button(bar, text=label, command=fn, relief="flat", padx=7).pack(side="left", padx=1)
        self.snap_var = tk.BooleanVar(value=True)
        tk.Checkbutton(bar, text="网格吸附", variable=self.snap_var, bg="#ffffff").pack(side="left")
        bar2 = tk.Frame(root, bg="#ffffff", pady=4); bar2.pack(fill="x")
        for label, fn in [("新建", self.new), ("打开 JSON", self.open_file), ("保存 JSON", self.save_file),
                          ("导出 SVG", self.export_svg), ("导出 PNG", self.export_png)]:
            tk.Button(bar2, text=label, command=fn, relief="flat", padx=9).pack(side="left", padx=2)
        tk.Label(bar2, text=" 组件：", bg="#ffffff").pack(side="left")
        self.comp_var = tk.StringVar(value="button")
        self.comp_menu = tk.OptionMenu(bar2, self.comp_var, "button")
        self.comp_menu.pack(side="left")
        tk.Button(bar2, text="插入组件", command=self.insert_component, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="存为组件", command=self.save_as_component, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="布局评审", command=self.audit_doc, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="导出DESIGN.md", command=self.export_designmd, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="导入DESIGN.md", command=self.import_designmd, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="插入变体", command=self.insert_variant_gui, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="连接选中", command=self.connect_sel, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="Flex横排", command=lambda: self.flex_sel("row"), relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="Flex竖排", command=lambda: self.flex_sel("column"), relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="加画板", command=self.add_frame_gui, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Button(bar2, text="导出CSS", command=self.export_css_gui, relief="flat", padx=8).pack(side="left", padx=2)
        tk.Label(bar2, text=" | 缩放：", bg="#ffffff").pack(side="left")
        tk.Button(bar2, text="－", command=lambda: self.zoom_step(-1), relief="flat", padx=8).pack(side="left")
        self.zoom_label = tk.Label(bar2, text="100%", bg="#ffffff", width=6); self.zoom_label.pack(side="left")
        tk.Button(bar2, text="＋", command=lambda: self.zoom_step(1), relief="flat", padx=8).pack(side="left")
        tk.Button(bar2, text="重置视图", command=self.reset_view, relief="flat", padx=8).pack(side="left", padx=2)
        self.canvas = tk.Canvas(root, bg="white", highlightthickness=1, highlightbackground="#d1d5db")
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.status = tk.Label(root, anchor="w", bg="#e5e7eb",
                               text="就绪：滚轮缩放、Shift+点击多选、Ctrl+D 复制、R 旋转、右下小地图看全画布")
        self.status.pack(fill="x")
        c = self.canvas
        c.bind("<ButtonPress-1>", self.on_press); c.bind("<B1-Motion>", self.on_drag)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<ButtonPress-3>", self.on_pan_start); c.bind("<B3-Motion>", self.on_pan_drag)
        c.bind("<ButtonPress-2>", self.on_pan_start); c.bind("<B2-Motion>", self.on_pan_drag)
        c.bind("<MouseWheel>", self.on_wheel)
        c.bind("<Button-4>", lambda e: self.on_wheel(e, 1)); c.bind("<Button-5>", lambda e: self.on_wheel(e, -1))
        root.bind("<Delete>", lambda e: self.delete())
        root.bind("<Control-z>", lambda e: self.undo()); root.bind("<Control-y>", lambda e: self.redo())
        root.bind("<Control-d>", lambda e: self.duplicate())
        root.bind("<Control-c>", lambda e: self.copy_sel()); root.bind("<Control-v>", lambda e: self.paste_sel())
        root.bind("<Control-g>", lambda e: self.group_sel())
        root.bind("<Control-G>", lambda e: self.ungroup_sel())
        root.bind("<Key-r>", lambda e: self.rotate_sel(15)); root.bind("<Key-R>", lambda e: self.rotate_sel(-15))
        root.bind("<Key-plus>", lambda e: self.zoom_step(1)); root.bind("<Key-minus>", lambda e: self.zoom_step(-1))
        root.bind("<Key-0>", lambda e: self.reset_view())
        self.refresh_components(); self.set_tool("select"); self.redraw()

    @property
    def selected(self): return self.selected_ids[-1] if self.selected_ids else None

    def set_tool(self, k):
        self.tool = k
        for key, b in self.tool_btns.items():
            b.configure(bg="#2563eb" if key == k else "#e5e7eb", fg="white" if key == k else "black")
        self.canvas.configure(cursor="fleur" if k == "pan" else "")
        self.status.configure(text=f"当前工具：{dict(TOOLS)[k]}（缩放 {self.view.zoom_percent()}%）")

    def refresh_components(self):
        menu = self.comp_menu["menu"]; menu.delete(0, "end")
        names = [c["name"] for c in self.doc.list_components()]
        for n in names:
            menu.add_command(label=n, command=lambda v=n: self.comp_var.set(v))
        if self.comp_var.get() not in names: self.comp_var.set(names[0])

    # ---- 视图 ----
    def _center_screen(self):
        return max(1, self.canvas.winfo_width()) / 2, max(1, self.canvas.winfo_height()) / 2
    def zoom_step(self, direction, center=None):
        self.view.zoom_step(direction, center or self._center_screen()); self.redraw()
        self.status.configure(text=f"缩放 {self.view.zoom_percent()}%")
    def reset_view(self):
        self.view.reset(); self.redraw(); self.status.configure(text="视图已重置（100%）")
    def on_wheel(self, ev, direction=None):
        d = direction if direction is not None else (1 if ev.delta > 0 else -1)
        self.zoom_step(d, center=(ev.x, ev.y))
    def on_pan_start(self, ev): self.pan_last = (ev.x, ev.y)
    def on_pan_drag(self, ev):
        if self.pan_last:
            self.view.pan_by(ev.x - self.pan_last[0], ev.y - self.pan_last[1])
            self.pan_last = (ev.x, ev.y); self.redraw()

    # ---- 绘制（画布坐标 -> 屏幕坐标，含旋转）----
    def _s(self, x, y): return self.view.canvas_to_screen(x, y)
    def _rot_pts(self, e, pts):
        deg = e.get("rotation", 0) or 0
        if deg % 360:
            cx, cy = element_center(e)
            pts = [rotate_point(px, py, cx, cy, deg) for px, py in pts]
        return [self._s(px, py) for px, py in pts]
    def redraw(self):
        c = self.canvas; c.delete("all")
        self.zoom_label.configure(text=f"{self.view.zoom_percent()}%")
        if self.snap_var.get():
            x0, y0 = self.view.screen_to_canvas(0, 0)
            x1, y1 = self.view.screen_to_canvas(max(1600, c.winfo_width()), max(1000, c.winfo_height()))
            gx = math.floor(x0 / 40) * 40
            while gx <= x1:
                sx, _ = self._s(gx, 0); c.create_line(sx, 0, sx, max(1000, c.winfo_height()), fill="#f3f4f6"); gx += 40
            gy = math.floor(y0 / 40) * 40
            while gy <= y1:
                _, sy = self._s(0, gy); c.create_line(0, sy, max(1600, c.winfo_width()), sy, fill="#f3f4f6"); gy += 40
        z = self.view.zoom
        for e in self.doc.elements:
            if e.get("hidden"): continue
            x, y, w, h = e["x"], e["y"], e["w"], e["h"]
            sel = e["id"] in self.selected_ids
            outline = "#dc2626" if sel else e["stroke"]
            width = max(1, (3 if sel else e["stroke_width"]) * z)
            fs = max(6, int(e["font_size"] * z)); deg = e.get("rotation", 0) or 0
            if e["kind"] == "rect":
                pts = self._rot_pts(e, [(x, y), (x+w, y), (x+w, y+h), (x, y+h)])
                c.create_polygon([v for p in pts for v in p], fill=e["fill"], outline=outline, width=width)
            elif e["kind"] == "ellipse":
                pts = self._rot_pts(e, [(x+w/2 + w/2*math.cos(t), y+h/2 + h/2*math.sin(t))
                                        for t in [i * math.pi / 18 for i in range(36)]])
                c.create_polygon([v for p in pts for v in p], fill=e["fill"], outline=outline, width=width, smooth=True)
            elif e["kind"] == "frame":
                pts = self._rot_pts(e, [(x, y), (x+w, y), (x+w, y+h), (x, y+h)])
                c.create_polygon([v for p in pts for v in p], fill=e["fill"],
                                 outline=outline, width=width, dash=(8, 5))
                (ax, ay), = self._rot_pts(e, [(x, y-8)])
                c.create_text(ax, ay, text=e["text"], anchor="sw", fill=e["stroke"], font=("", fs))
            elif e["kind"] == "diamond":
                pts = self._rot_pts(e, [(x+w/2, y), (x+w, y+h/2), (x+w/2, y+h), (x, y+h/2)])
                c.create_polygon([v for p in pts for v in p], fill=e["fill"], outline=outline, width=width)
            elif e["kind"] in ("line", "arrow"):
                if e.get("arrow_type") == "elbow":
                    from .core import elbow_points
                    pts = self._rot_pts(e, elbow_points(e))
                    c.create_line([v for p in pts for v in p], fill=outline, width=width,
                                  arrow="last" if e["kind"] == "arrow" else None)
                else:
                    (ax, ay), (bx, by) = self._rot_pts(e, [(x, y), (x+w, y+h)])
                    c.create_line(ax, ay, bx, by, fill=outline, width=width,
                                  arrow="last" if e["kind"] == "arrow" else None)
            elif e["kind"] == "text":
                (ax, ay), = self._rot_pts(e, [(x, y)])
                c.create_text(ax, ay, text=e["text"], anchor="nw", fill=outline,
                              font=("", fs), angle=-deg)
            elif e["kind"] == "pen" and len(e["points"]) > 1:
                pts = self._rot_pts(e, [(p[0], p[1]) for p in e["points"]])
                c.create_line([v for p in pts for v in p], fill=outline, width=width, smooth=True)
            if e["kind"] in ("rect", "ellipse", "diamond") and e["text"]:
                (ax, ay), = self._rot_pts(e, [(x+w/2, y+h/2)])
                c.create_text(ax, ay, text=e["text"], fill=e["stroke"], font=("", fs), angle=-deg)

        self._draw_minimap()
    def _draw_minimap(self):
        """右下小地图（学 Excalidraw/tldraw）：元素缩略+当前视口框。"""
        c = self.canvas
        W, H = max(200, c.winfo_width()), max(200, c.winfo_height())
        mw, mh, pad = 180, 120, 10
        x0, y0 = W - mw - pad, H - mh - pad
        lay = minimap_layout(self.doc.width, self.doc.height, self.view,
                             W, H, mw, mh)
        c.create_rectangle(x0, y0, x0 + mw, y0 + mh, fill="#f9fafb",
                           outline="#9ca3af")
        ox, oy, cw, ch = lay["content"]; sc = lay["scale"]
        c.create_rectangle(x0 + ox, y0 + oy, x0 + ox + cw, y0 + oy + ch,
                           fill="white", outline="#d1d5db")
        for e in self.doc.elements:
            if e.get("hidden"): continue
            c.create_rectangle(x0 + ox + e["x"] * sc, y0 + oy + e["y"] * sc,
                               x0 + ox + (e["x"] + abs(e["w"])) * sc,
                               y0 + oy + (e["y"] + abs(e["h"])) * sc,
                               fill="#bfdbfe", outline="")
        vx, vy, vw, vh = lay["viewport"]
        c.create_rectangle(x0 + vx, y0 + vy, x0 + vx + vw, y0 + vy + vh,
                           outline="#2563eb", width=2)

    # ---- 鼠标（屏幕 -> 画布）----
    def on_press(self, ev):
        cx, cy = self.view.screen_to_canvas(ev.x, ev.y)
        if self.tool == "pan":
            self.pan_last = (ev.x, ev.y); return
        if self.tool == "select":
            e = self.doc.select_at(cx, cy)
            shift = bool(ev.state & 0x0001)
            if e:
                ids = self.doc.expand_selection([e["id"]])
                if shift:
                    cur = set(self.selected_ids)
                    self.selected_ids = [i for i in self.selected_ids if i not in ids] \
                        if set(ids) <= cur else self.selected_ids + [i for i in ids if i not in cur]
                else:
                    self.selected_ids = ids
            elif not shift:
                self.selected_ids = []
            self.drag_last = (cx, cy); self._drag_pushed = False
            self.status.configure(text=f"已选中 {len(self.selected_ids)} 个元素" if self.selected_ids else "未选中元素")
            self.redraw(); return
        if self.tool == "text":
            t = simpledialog.askstring("文本", "输入文本：", parent=self.root)
            if t:
                el = self.doc.add("text", cx, cy, 200, 30, text=t, fill="none")
                self.selected_ids = [el["id"]]; self.redraw()
            return
        self.start = (cx, cy); self.pen_points = [[cx, cy]]
    def on_drag(self, ev):
        if self.tool == "pan":
            self.on_pan_drag(ev); return
        cx, cy = self.view.screen_to_canvas(ev.x, ev.y)
        if self.tool == "select" and self.selected_ids and self.drag_last:
            dx, dy = cx - self.drag_last[0], cy - self.drag_last[1]
            if dx or dy:
                if not self._drag_pushed:
                    self.doc.push_history(); self._drag_pushed = True
                sel = [self.doc.get(i) for i in self.selected_ids]
                for e in sel + self.doc._frame_contents(sel):
                    if not e.get("locked"): Document._shift(e, dx, dy)
                self.doc.sync_bindings()
                self.drag_last = (cx, cy); self.redraw()
            return
        if self.tool == "pen" and self.start:
            self.pen_points.append([cx, cy])
            if len(self.pen_points) > 1:
                p = self.pen_points
                ax, ay = self._s(*p[-2]); bx, by = self._s(*p[-1])
                self.canvas.create_line(ax, ay, bx, by, fill="#1f2937", width=2)
    def on_release(self, ev):
        if self.tool in ("select", "text", "pan") or not self.start: return
        cx, cy = self.view.screen_to_canvas(ev.x, ev.y)
        x0, y0 = self.start; self.start = None
        if self.tool == "pen":
            if len(self.pen_points) > 1:
                el = self.doc.add("pen", points=self.pen_points, fill="none")
                self.selected_ids = [el["id"]]
        else:
            w, h = cx - x0, cy - y0
            if abs(w) < 4 and abs(h) < 4: w, h = 140, 90
            if self.tool in ("rect", "ellipse", "diamond"):
                x, y, w, h = min(x0, x0+w), min(y0, y0+h), abs(w), abs(h)
                t = simpledialog.askstring("标签", "形状文字（可留空）：", parent=self.root) or ""
                el = self.doc.add(self.tool, x, y, w, h, text=t)
            else:
                el = self.doc.add(self.tool, x0, y0, w, h, fill="none")
            self.selected_ids = [el["id"]]
        self.status.configure(text=f"已添加元素，共 {len(self.doc.elements)} 个"); self.redraw()

    # ---- 操作 ----
    def _prune_selection(self):
        alive = {e["id"] for e in self.doc.elements}
        self.selected_ids = [i for i in self.selected_ids if i in alive]
    def undo(self): self.doc.undo(); self._prune_selection(); self.refresh_components(); self.redraw()
    def redo(self): self.doc.redo(); self._prune_selection(); self.refresh_components(); self.redraw()
    def delete(self):
        if self.selected_ids:
            n = self.doc.delete_many(self.selected_ids); self.selected_ids = []; self.redraw()
            self.status.configure(text=f"已删除 {n} 个元素（可撤销）")
    def duplicate(self):
        if self.selected_ids:
            new = self.doc.duplicate(self.selected_ids)
            self.selected_ids = [e["id"] for e in new]; self.redraw()
            self.status.configure(text=f"已复制 {len(new)} 个元素（偏移 +20,+20）")
    def copy_sel(self):
        if self.selected_ids:
            self.clipboard = self.doc.copy(self.selected_ids)
            self.status.configure(text=f"已复制 {len(self.clipboard)} 个元素到剪贴板")
    def paste_sel(self):
        if self.clipboard:
            new = self.doc.paste(self.clipboard)
            self.selected_ids = [e["id"] for e in new]; self.redraw()
            self.status.configure(text=f"已粘贴 {len(new)} 个元素")
    def group_sel(self):
        if len(self.selected_ids) >= 2:
            gid = self.doc.group(self.selected_ids); self.redraw()
            self.status.configure(text=f"已成组（{len(self.selected_ids)} 个，拖动整组移动）")
        else:
            self.status.configure(text="成组需先 Shift+点击选中至少 2 个元素")
    def ungroup_sel(self):
        if self.selected_ids:
            n = self.doc.ungroup(ids=self.selected_ids); self.redraw()
            self.status.configure(text=f"已解组 {n} 个元素" if n else "选中元素不在组内")
    def rotate_sel(self, delta):
        if self.selected_ids:
            self.doc.rotate_by(self.selected_ids, delta); self.redraw()
            e = self.doc.get(self.selected)
            self.status.configure(text=f"旋转 {e.get('rotation', 0):g}°")
    def rotate_dialog(self):
        if not self.selected_ids: return
        cur = self.doc.get(self.selected).get("rotation", 0)
        v = simpledialog.askfloat("旋转", "角度（度，0–360）：", initialvalue=cur, parent=self.root)
        if v is not None:
            self.doc.push_history()
            for eid in self.selected_ids: self.doc.get(eid)["rotation"] = v % 360
            self.redraw(); self.status.configure(text=f"旋转 {v % 360:g}°")
    def insert_component(self):
        name = self.comp_var.get()
        cx, cy = self.view.screen_to_canvas(*self._center_screen())
        try:
            new = self.doc.insert_component(name, cx - 80, cy - 40)
        except KeyError as ex:
            messagebox.showerror("插入失败", str(ex)); return
        self.selected_ids = [e["id"] for e in new]; self.redraw()
        self.status.configure(text=f"已插入组件 {name}（{len(new)} 个元素，整组移动）")
    def save_as_component(self):
        if not self.selected_ids:
            self.status.configure(text="先选中元素再存为组件"); return
        name = simpledialog.askstring("存为组件", "组件名（英文/中文均可）：", parent=self.root)
        if not name: return
        try:
            self.doc.save_as_component(name, self.selected_ids)
        except ValueError as ex:
            messagebox.showerror("保存失败", str(ex)); return
        self.refresh_components(); self.comp_var.set(name)
        self.status.configure(text=f"已保存自定义组件 {name}（随项目 JSON 持久化）")
    def layer(self, d):
        if self.selected:
            (self.doc.bring_forward if d > 0 else self.doc.send_backward)(self.selected); self.redraw()
    def align(self, mode):
        ids = self.selected_ids if len(self.selected_ids) >= 2 else [e["id"] for e in self.doc.elements]
        if len(ids) >= 2: self.doc.align(ids, mode); self.redraw()
    def flip_sel(self, axis):
        if self.selected_ids:
            self.doc.flip(self.selected_ids, axis); self.redraw()
            self.status.configure(text="已翻转选中元素")
    def distribute_sel(self, axis):
        if len(self.selected_ids) >= 3:
            gap = self.doc.distribute(self.selected_ids, axis); self.redraw()
            self.status.configure(text=f"已等距均布（间距 {gap:g}）")
        else:
            self.status.configure(text="均布需 Shift+点击选中至少 3 个元素")
    def hide_sel(self):
        if not self.selected_ids:
            hidden = [e["id"] for e in self.doc.elements if e.get("hidden")]
            if hidden:
                self.doc.set_hidden(hidden, False); self.redraw()
                self.status.configure(text=f"已显示全部 {len(hidden)} 个隐藏元素")
            else:
                self.status.configure(text="先选中元素再隐藏（无选中时点此显示全部隐藏）")
            return
        if self.selected_ids:
            self.doc.set_hidden(self.selected_ids, True)
            self.selected_ids = []; self.redraw()
            self.status.configure(text="已隐藏（导出不含；无选中时再点「隐藏」显示全部）")
    def lock_sel(self):
        if self.selected_ids:
            cur = self.doc.get(self.selected).get("locked")
            self.doc.set_locked(self.selected_ids, not cur); self.redraw()
            self.status.configure(text="已解锁" if cur else "已锁定（不可点选/拖动）")
    def search_sel(self):
        q = simpledialog.askstring("搜索文本", "输入要找的文字：", parent=self.root)
        if not q: return
        ids = [i for i in self.doc.search_text(q)
               if not self.doc.get(i).get("hidden")
               and not self.doc.get(i).get("locked")]
        self.selected_ids = ids; self.redraw()
        self.status.configure(text=f"找到 {len(ids)} 个匹配元素" if ids
                              else "没找到匹配文字")
    def connect_sel(self):
        ids = [i for i in self.selected_ids
               if self.doc.get(i)["kind"] not in ("arrow", "line", "frame")]
        if len(ids) != 2:
            self.status.configure(text="连接需 Shift+点击选中恰好 2 个元素"); return
        ar = self.doc.connect(ids[0], ids[1], "elbow")
        self.selected_ids = [ar["id"]]; self.redraw()
        self.status.configure(text="已用肘形箭头绑定连接（移动任一端箭头跟随）")
    def flex_sel(self, direction):
        ids = [i for i in self.selected_ids if self.doc.get(i)["kind"] != "frame"]
        if len(ids) < 2:
            self.status.configure(text="Flex 需 Shift+点击选中至少 2 个元素"); return
        r = self.doc.flex_layout(ids, direction=direction, gap=16, align="center")
        self.redraw()
        self.status.configure(text=f"已 Flex {'横排' if direction=='row' else '竖排'} {len(ids)} 个（{r['width']:g}x{r['height']:g}）")
    def add_frame_gui(self):
        from .core import FRAME_PRESETS
        preset = simpledialog.askstring(
            "加画板", "预设 " + "/".join(FRAME_PRESETS) + "：",
            initialvalue="phone", parent=self.root)
        if not preset: return
        try:
            f = self.doc.add_frame(preset.strip(), x=60, y=60)
        except ValueError as ex:
            messagebox.showerror("加画板失败", str(ex)); return
        self.selected_ids = [f["id"]]; self.redraw()
        self.status.configure(text=f"已加画板 {f['text']}（拖动画板带内容一起走）")
    def export_css_gui(self):
        p = filedialog.asksaveasfilename(defaultextension=".css", filetypes=[("CSS", "*.css")])
        if p:
            with open(p, "w", encoding="utf-8") as f: f.write(self.doc.export_css())
            self.status.configure(text=f"已导出 CSS {p}")
    def audit_doc(self):
        from .designmd import audit_document
        r = audit_document(self.doc)
        body = "\n".join(f"[{i['level']}] {i['message']}" for i in r["issues"]) or "没发现可计算的问题"
        messagebox.showinfo("布局评审", f"评分 {r['score']}/100（{r['grade']}）\n\n{body}")
        self.status.configure(text=f"布局评审 {r['score']}/100，{len(r['issues'])} 条问题")
    def export_designmd(self):
        from .designmd import export_design_md
        p = filedialog.asksaveasfilename(defaultextension=".md", initialfile="DESIGN.md",
                                         filetypes=[("Markdown", "*.md")])
        if p:
            with open(p, "w", encoding="utf-8") as f: f.write(export_design_md(self.doc))
            self.status.configure(text=f"已导出 DESIGN.md {p}")
    def import_designmd(self):
        from .designmd import parse_design_md, apply_design_system
        p = filedialog.askopenfilename(filetypes=[("DESIGN.md", "*.md")])
        if p:
            try:
                with open(p, encoding="utf-8") as f: system = parse_design_md(f.read())
                n = apply_design_system(self.doc, system, recolor=True)
                self.redraw(); self.status.configure(
                    text=f"已应用设计系统「{system['name']}」{n} 个令牌")
            except Exception as ex: messagebox.showerror("导入失败", str(ex))
    def insert_variant_gui(self):
        from .designmd import insert_variant, VARIANT_STATES
        state = simpledialog.askstring("组件变体", "状态 primary/secondary/danger/success/disabled：",
                                       initialvalue="primary", parent=self.root)
        if not state: return
        size = simpledialog.askstring("组件变体", "尺寸 sm/md/lg：",
                                      initialvalue="md", parent=self.root)
        if not size: return
        try:
            ids = insert_variant(self.doc, "button", state.strip(), size.strip(), x=120, y=120)
            self.selected_ids = ids; self.redraw()
            self.status.configure(text=f"已插入按钮变体 {state}/{size}")
        except Exception as ex: messagebox.showerror("插入失败", str(ex))
    def new(self):
        if messagebox.askyesno("新建", "清空当前画布？未保存内容会丢失。"):
            self.doc = Document(); self.selected_ids = []; self.view.reset()
            self.refresh_components(); self.redraw()
    def open_file(self):
        p = filedialog.askopenfilename(filetypes=[("小狗设计 JSON", "*.json")])
        if p:
            try:
                self.doc = Document.load(p); self.selected_ids = []
                self.refresh_components(); self.redraw(); self.status.configure(text=f"已打开 {p}")
            except Exception as ex: messagebox.showerror("打开失败", str(ex))
    def save_file(self):
        p = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if p: self.doc.save(p); self.status.configure(text=f"已保存 {p}")
    def export_svg(self):
        p = filedialog.asksaveasfilename(defaultextension=".svg", filetypes=[("SVG", "*.svg")])
        if p: self.doc.export_svg(p); self.status.configure(text=f"已导出 SVG {p}")
    def export_png(self):
        p = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")])
        if p:
            _, size = self.doc.export_png(p); self.redraw()
            self.status.configure(text=f"已导出 PNG {p}（{size[0]}x{size[1]}，文本为占位框）")

def run_gui(doc=None):
    root = tk.Tk(); App(root); root.mainloop(); return 0
