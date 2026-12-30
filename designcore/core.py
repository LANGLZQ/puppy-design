"""小狗设计核心：文档/图层/撤销/对齐/视图变换/旋转/分组/复制/组件/JSON/SVG。
纯标准库，自己写的实现（只借鉴同类工具交互思路，不抄代码）。"""
import copy, json, math, uuid
from xml.sax.saxutils import escape

KINDS = ("rect", "ellipse", "line", "arrow", "text", "pen", "frame", "diamond")
VERSION = "1.4.0"
ZOOM_LEVELS = (0.1, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0)
# 画板尺寸预设（学 Figma/Penpot board、Sketch frame、Canva 平台尺寸预设；尺寸为通用规格）
FRAME_PRESETS = {
    "phone": ("手机 390×844", 390, 844), "tablet": ("平板 820×1180", 820, 1180),
    "desktop": ("桌面 1440×900", 1440, 900), "laptop": ("笔记本 1280×800", 1280, 800),
    "slide": ("幻灯片 1280×720", 1280, 720), "square": ("方形图 1080×1080", 1080, 1080),
    "story": ("竖屏图 1080×1920", 1080, 1920), "banner": ("横幅 1500×500", 1500, 500),
    "a4": ("A4 794×1123", 794, 1123),
}
def elbow_points(e):
    """肘形箭头正交折线点（学 Excalidraw/tldraw elbow routing，自写）：
    主轴方向先走一半再拐弯；退化时返回两端点。"""
    x, y, x2, y2 = e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]
    if abs(e["w"]) >= abs(e["h"]):
        mx = (x + x2) / 2; pts = [(x, y), (mx, y), (mx, y2), (x2, y2)]
    else:
        my = (y + y2) / 2; pts = [(x, y), (x, my), (x2, my), (x2, y2)]
    out = []
    for pt in pts:
        if not out or pt != out[-1]: out.append(pt)
    return out

def snap(v, grid=10):
    return float(v) if grid <= 0 else round(v / grid) * grid

def _new_id(): return uuid.uuid4().hex[:8]

def rotate_point(px, py, cx, cy, deg):
    """点绕中心旋转 deg 度（顺时针为正，与 SVG rotate 一致）。"""
    r = math.radians(deg); c, s = math.cos(r), math.sin(r)
    dx, dy = px - cx, py - cy
    return cx + dx * c - dy * s, cy + dx * s + dy * c

def element_center(e): return e["x"] + e["w"] / 2, e["y"] + e["h"] / 2

def rotated_bbox(e):
    """旋转后轴对齐包围盒 (x,y,w,h)。"""
    x, y, w, h = e["x"], e["y"], e["w"], e["h"]
    x0, x1 = min(x, x + w), max(x, x + w); y0, y1 = min(y, y + h), max(y, y + h)
    deg = e.get("rotation", 0) or 0
    if not deg % 360: return x0, y0, x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    pts = [rotate_point(px, py, cx, cy, deg) for px, py in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)

class Viewport:
    """视图变换：screen = canvas*zoom + offset。"""
    def __init__(self, zoom=1.0, offset_x=0.0, offset_y=0.0):
        self.zoom = self._clamp(zoom); self.offset_x = float(offset_x); self.offset_y = float(offset_y)
    @staticmethod
    def _clamp(z): return max(ZOOM_LEVELS[0], min(ZOOM_LEVELS[-1], float(z)))
    def canvas_to_screen(self, x, y): return x * self.zoom + self.offset_x, y * self.zoom + self.offset_y
    def screen_to_canvas(self, x, y): return (x - self.offset_x) / self.zoom, (y - self.offset_y) / self.zoom
    def screen_delta_to_canvas(self, dx, dy): return dx / self.zoom, dy / self.zoom
    def pan_by(self, dx, dy):
        self.offset_x += dx; self.offset_y += dy; return self
    def set_zoom(self, zoom, center_screen=(0, 0)):
        """缩放并保持 center_screen 处画布点不动（滚轮以光标为中心）。"""
        cx, cy = self.screen_to_canvas(*center_screen)
        self.zoom = self._clamp(zoom)
        self.offset_x = center_screen[0] - cx * self.zoom
        self.offset_y = center_screen[1] - cy * self.zoom
        return self
    def zoom_by(self, factor, center_screen=(0, 0)): return self.set_zoom(self.zoom * factor, center_screen)
    def zoom_step(self, direction, center_screen=(0, 0)):
        if direction > 0:
            nxt = [z for z in ZOOM_LEVELS if z > self.zoom + 1e-9]
            target = nxt[0] if nxt else ZOOM_LEVELS[-1]
        else:
            prv = [z for z in ZOOM_LEVELS if z < self.zoom - 1e-9]
            target = prv[-1] if prv else ZOOM_LEVELS[0]
        return self.set_zoom(target, center_screen)
    def reset(self):
        self.zoom, self.offset_x, self.offset_y = 1.0, 0.0, 0.0; return self
    def zoom_percent(self): return round(self.zoom * 100)

def minimap_layout(doc_width, doc_height, view, screen_w, screen_h,
                   map_w=180, map_h=120):
    """小地图模型（学 Excalidraw/tldraw minimap）：画布等比缩进小地图，
    返回缩放、内容框与当前视口框（小地图坐标，均已钳制在框内）。"""
    dw, dh = max(1.0, float(doc_width)), max(1.0, float(doc_height))
    scale = min(map_w / dw, map_h / dh)
    cw, ch = dw * scale, dh * scale
    ox, oy = (map_w - cw) / 2, (map_h - ch) / 2
    vx0, vy0 = view.screen_to_canvas(0, 0)
    vx1, vy1 = view.screen_to_canvas(max(1, screen_w), max(1, screen_h))
    def _clamp(v, lo, hi): return max(lo, min(hi, v))
    rx0 = _clamp(ox + min(vx0, vx1) * scale, ox, ox + cw)
    ry0 = _clamp(oy + min(vy0, vy1) * scale, oy, oy + ch)
    rx1 = _clamp(ox + max(vx0, vx1) * scale, ox, ox + cw)
    ry1 = _clamp(oy + max(vy0, vy1) * scale, oy, oy + ch)
    return {"scale": scale, "content": (ox, oy, cw, ch),
            "viewport": (rx0, ry0, max(2.0, rx1 - rx0), max(2.0, ry1 - ry0))}

def _tpl(kind, x, y, w, h, text="", stroke="#1f2937", fill="#dbeafe", sw=2, fs=16):
    return {"kind": kind, "x": x, "y": y, "w": w, "h": h, "text": text, "points": [],
            "stroke": stroke, "fill": fill, "stroke_width": sw, "font_size": fs,
            "rotation": 0, "group_id": None, "hidden": False, "locked": False,
            "token_refs": {}, "bind_start": None, "bind_end": None, "arrow_type": "straight"}

BUILTIN_COMPONENTS = {
    "button": {"label": "按钮", "elements": [
        _tpl("rect", 0, 0, 160, 48, "", stroke="#2563eb", fill="#2563eb"),
        _tpl("text", 58, 13, 60, 24, "按钮", stroke="#ffffff", fill="none")]},
    "card": {"label": "卡片", "elements": [
        _tpl("rect", 0, 0, 280, 180, "", stroke="#d1d5db", fill="#ffffff"),
        _tpl("rect", 0, 0, 280, 64, "", stroke="#d1d5db", fill="#eff6ff"),
        _tpl("text", 20, 20, 200, 28, "卡片标题", fill="none", fs=20),
        _tpl("text", 20, 84, 240, 60, "卡片正文内容……", stroke="#6b7280", fill="none", fs=14)]},
    "navbar": {"label": "导航栏", "elements": [
        _tpl("rect", 0, 0, 720, 56, "", stroke="#111827", fill="#111827"),
        _tpl("text", 20, 16, 120, 28, "小狗设计", stroke="#ffffff", fill="none", fs=18),
        _tpl("text", 480, 18, 60, 24, "首页", stroke="#d1d5db", fill="none", fs=15),
        _tpl("text", 560, 18, 60, 24, "功能", stroke="#d1d5db", fill="none", fs=15),
        _tpl("text", 640, 18, 60, 24, "关于", stroke="#d1d5db", fill="none", fs=15)]},
    "input": {"label": "输入框", "elements": [
        _tpl("text", 0, 0, 120, 22, "标签", fill="none", fs=14),
        _tpl("rect", 0, 28, 260, 42, "", stroke="#9ca3af", fill="#ffffff"),
        _tpl("text", 12, 39, 200, 22, "请输入……", stroke="#9ca3af", fill="none", fs=14)]},
    "badge": {"label": "徽章", "elements": [
        _tpl("ellipse", 0, 0, 72, 32, "", stroke="#059669", fill="#d1fae5"),
        _tpl("text", 18, 6, 40, 20, "新品", stroke="#065f46", fill="none", fs=13)]},
    "dialog": {"label": "对话框", "elements": [
        _tpl("rect", 0, 0, 360, 220, "", stroke="#d1d5db", fill="#ffffff"),
        _tpl("text", 24, 20, 240, 30, "确认操作？", fill="none", fs=20),
        _tpl("text", 24, 66, 312, 50, "此操作不可撤销，请确认。", stroke="#6b7280", fill="none", fs=14),
        _tpl("rect", 168, 156, 80, 40, "", stroke="#9ca3af", fill="#f3f4f6"),
        _tpl("text", 192, 166, 40, 22, "取消", fill="none", fs=15),
        _tpl("rect", 260, 156, 80, 40, "", stroke="#dc2626", fill="#dc2626"),
        _tpl("text", 284, 166, 40, 22, "确定", stroke="#ffffff", fill="none", fs=15)]},
}

def _normalize(e):
    e = dict(e)
    e.setdefault("id", _new_id()); e.setdefault("text", ""); e.setdefault("points", [])
    e.setdefault("stroke", "#1f2937"); e.setdefault("fill", "#dbeafe")
    e.setdefault("stroke_width", 2); e.setdefault("font_size", 18)
    e.setdefault("rotation", 0); e.setdefault("group_id", None)
    e.setdefault("hidden", False); e.setdefault("locked", False)
    e.setdefault("token_refs", {}); e.setdefault("bind_start", None)
    e.setdefault("bind_end", None); e.setdefault("arrow_type", "straight")
    for k in ("x", "y", "w", "h"): e[k] = float(e.get(k, 0))
    return e

class Document:
    def __init__(self, name="未命名设计", width=1200, height=800, background="#ffffff"):
        self.name, self.width, self.height, self.background = name, int(width), int(height), background
        self.elements = []; self.custom_components = {}; self.tokens = {}
        self._undo, self._redo = [], []

    def _snapshot(self):
        return (copy.deepcopy(self.elements),
                copy.deepcopy(self.custom_components),
                copy.deepcopy(self.tokens))
    def _restore(self, s):
        self.elements, self.custom_components = s[0], s[1]
        self.tokens = s[2] if len(s) > 2 else {}
    def _push(self):
        self._undo.append(self._snapshot()); self._redo.clear()
        if len(self._undo) > 100: self._undo.pop(0)
    def push_history(self): self._push()  # GUI 拖拽开始前调用，整段一步撤销
    def undo(self):
        if not self._undo: return False
        self._redo.append(self._snapshot()); self._restore(self._undo.pop()); return True
    def redo(self):
        if not self._redo: return False
        self._undo.append(self._snapshot()); self._restore(self._redo.pop()); return True

    def add(self, kind, x=0, y=0, w=120, h=80, text="", points=None, stroke="#1f2937",
            fill="#dbeafe", stroke_width=2, font_size=18, rotation=0, group_id=None):
        if kind not in KINDS: raise ValueError(f"未知形状 {kind}，可选 {KINDS}")
        self._push()
        el = {"id": _new_id(), "kind": kind, "x": float(x), "y": float(y), "w": float(w),
              "h": float(h), "text": text, "points": points or [], "stroke": stroke,
              "fill": fill, "stroke_width": stroke_width, "font_size": font_size,
              "rotation": float(rotation) % 360, "group_id": group_id,
              "hidden": False, "locked": False, "token_refs": {},
              "bind_start": None, "bind_end": None, "arrow_type": "straight"}
        if kind == "pen" and el["points"]:
            xs = [p[0] for p in el["points"]]; ys = [p[1] for p in el["points"]]
            el.update(x=min(xs), y=min(ys), w=max(xs)-min(xs), h=max(ys)-min(ys))
        self.elements.append(el); return el
    def get(self, eid):
        for e in self.elements:
            if e["id"] == eid: return e
        raise KeyError(f"元素不存在: {eid}")
    def delete(self, eid):
        self.get(eid); self._push()
        self.elements = [e for e in self.elements if e["id"] != eid]
        self.sync_bindings()
    def delete_many(self, ids):
        ids = [i for i in ids if any(e["id"] == i for e in self.elements)]
        if not ids: return 0
        self._push(); drop = set(ids)
        self.elements = [e for e in self.elements if e["id"] not in drop]
        self.sync_bindings(); return len(ids)
    @staticmethod
    def _shift(e, dx, dy):
        e["x"] += dx; e["y"] += dy
        if e["points"]: e["points"] = [[p[0]+dx, p[1]+dy] for p in e["points"]]
    def move(self, eid, dx, dy, grid=0):
        """移动元素；组内元素则整组移动。"""
        e = self.get(eid); self._push()
        if grid:
            dx = snap(e["x"] + dx, grid) - e["x"]; dy = snap(e["y"] + dy, grid) - e["y"]
        targets = self.group_members(e["group_id"]) if e.get("group_id") else [e]
        for t in targets + self._frame_contents(targets):
            self._shift(t, dx, dy)
        self.sync_bindings()
        return e
    def move_many(self, ids, dx, dy):
        els = [self.get(i) for i in ids]; self._push()
        for e in els + self._frame_contents(els): self._shift(e, dx, dy)
        self.sync_bindings()
        return els
    def set_text(self, eid, text):
        e = self.get(eid); self._push(); e["text"] = text; return e

    # ---- 旋转 ----
    def set_rotation(self, eid, degrees):
        e = self.get(eid); self._push(); e["rotation"] = float(degrees) % 360
        self.sync_bindings(); return e
    def rotate_by(self, ids, delta):
        if isinstance(ids, str): ids = [ids]
        els = [self.get(i) for i in ids]; self._push()
        for e in els: e["rotation"] = (e.get("rotation", 0) + delta) % 360
        self.sync_bindings()
        return els

    # ---- 分组 ----
    def group(self, ids):
        els = [self.get(i) for i in dict.fromkeys(ids)]
        if len(els) < 2: raise ValueError("成组至少选 2 个元素")
        self._push(); gid = "g" + _new_id()
        for e in els: e["group_id"] = gid
        return gid
    def ungroup(self, group_id=None, ids=None):
        if ids: gids = {self.get(i).get("group_id") for i in ids} - {None}
        elif group_id: gids = {group_id}
        else: raise ValueError("ungroup 需要 group_id 或 ids")
        members = [e for e in self.elements if e.get("group_id") in gids]
        if not members: return 0
        self._push()
        for e in members: e["group_id"] = None
        return len(members)
    def group_members(self, group_id):
        return [e for e in self.elements if group_id and e.get("group_id") == group_id]
    def groups(self):
        out = {}
        for e in self.elements:
            if e.get("group_id"): out.setdefault(e["group_id"], []).append(e["id"])
        return out
    def move_group(self, group_id, dx, dy):
        members = self.group_members(group_id)
        if not members: raise KeyError(f"组不存在: {group_id}")
        self._push()
        for e in members + self._frame_contents(members): self._shift(e, dx, dy)
        self.sync_bindings()
        return members
    def expand_selection(self, ids):
        want = set(ids)
        gids = {e["group_id"] for e in self.elements if e["id"] in want and e.get("group_id")}
        return [e["id"] for e in self.elements if e["id"] in want or e.get("group_id") in gids]

    # ---- 复制/粘贴/原地复制 ----
    def copy(self, ids):
        if isinstance(ids, str): ids = [ids]
        return copy.deepcopy([self.get(i) for i in ids])
    def paste(self, clipboard, dx=20, dy=20):
        if not clipboard: return []
        self._push(); new = []; group_map = {}
        id_map = {src.get("id"): _new_id() for src in clipboard}
        for src in clipboard:
            e = _normalize(copy.deepcopy(src)); e["id"] = id_map[src.get("id")]
            for key in ("bind_start", "bind_end"):
                b = e.get(key)
                if b:
                    e[key] = ({**b, "id": id_map[b["id"]]}
                              if b.get("id") in id_map else None)
            if e.get("group_id"):
                group_map.setdefault(e["group_id"], "g" + _new_id())
                e["group_id"] = group_map[e["group_id"]]
            self._shift(e, dx, dy); self.elements.append(e); new.append(e)
        self.sync_bindings()
        return new
    def duplicate(self, ids, dx=20, dy=20):
        return self.paste(self.copy(ids), dx, dy)

    # ---- 组件库 ----
    def list_components(self):
        out = [{"name": k, "label": v["label"], "builtin": True, "elements": len(v["elements"])}
               for k, v in BUILTIN_COMPONENTS.items()]
        out += [{"name": k, "label": v.get("label", k), "builtin": False, "elements": len(v["elements"])}
                for k, v in self.custom_components.items()]
        return out
    def insert_component(self, name, x=100, y=100):
        comp = BUILTIN_COMPONENTS.get(name) or self.custom_components.get(name)
        if comp is None:
            raise KeyError(f"组件不存在: {name}，可用 {[c['name'] for c in self.list_components()]}")
        self._push(); gid = "g" + _new_id(); new = []
        for src in comp["elements"]:
            e = _normalize(copy.deepcopy(src)); e["id"] = _new_id(); e["group_id"] = gid
            self._shift(e, x, y); self.elements.append(e); new.append(e)
        if len(new) == 1: new[0]["group_id"] = None
        return new
    def save_as_component(self, name, ids, label=None):
        name = (name or "").strip()
        if not name: raise ValueError("组件名不能为空")
        if name in BUILTIN_COMPONENTS: raise ValueError(f"{name} 是内置组件名，请换一个")
        if isinstance(ids, str): ids = [ids]
        els = [self.get(i) for i in ids]
        if not els: raise ValueError("没有选中元素，无法保存组件")
        boxes = [rotated_bbox(e) for e in els]
        ox, oy = min(b[0] for b in boxes), min(b[1] for b in boxes)
        templates = []
        for e in els:
            t = copy.deepcopy(e); t.pop("id", None); t["group_id"] = None
            t["x"] -= ox; t["y"] -= oy
            if t["points"]: t["points"] = [[p[0]-ox, p[1]-oy] for p in t["points"]]
            templates.append(t)
        self._push()
        self.custom_components[name] = {"label": label or name, "elements": templates}
        return self.custom_components[name]
    def delete_custom_component(self, name):
        if name not in self.custom_components: raise KeyError(f"自定义组件不存在: {name}")
        self._push(); del self.custom_components[name]
    def save_component_library(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"format": "puppy-design-components", "version": VERSION,
                       "components": self.custom_components}, f, ensure_ascii=False, indent=2)
        return path
    def load_component_library(self, path):
        with open(path, encoding="utf-8") as f: d = json.load(f)
        if d.get("format") != "puppy-design-components": raise ValueError("不是小狗设计组件库文件")
        self._push()
        for name, comp in d.get("components", {}).items():
            if name not in BUILTIN_COMPONENTS: self.custom_components[name] = comp
        return list(self.custom_components)

    # ---- 图层 ----
    def _reorder(self, eid, delta):
        i = next(i for i, e in enumerate(self.elements) if e["id"] == eid); j = i + delta
        if not (0 <= j < len(self.elements)): return False
        self._push(); self.elements[i], self.elements[j] = self.elements[j], self.elements[i]; return True
    def bring_forward(self, eid): return self._reorder(eid, 1)
    def send_backward(self, eid): return self._reorder(eid, -1)
    def bring_to_front(self, eid):
        e = self.get(eid); self._push(); self.elements.remove(e); self.elements.append(e)
    def send_to_back(self, eid):
        e = self.get(eid); self._push(); self.elements.remove(e); self.elements.insert(0, e)

    # ---- 选择/对齐 ----
    def _hit(self, e, x, y):
        deg = e.get("rotation", 0) or 0
        if deg % 360:
            cx, cy = element_center(e); x, y = rotate_point(x, y, cx, cy, -deg)
        pad = 6 if e["kind"] in ("line", "arrow", "pen") else 0
        return (min(e["x"], e["x"]+e["w"]) - pad <= x <= max(e["x"], e["x"]+e["w"]) + pad and
                min(e["y"], e["y"]+e["h"]) - pad <= y <= max(e["y"], e["y"]+e["h"]) + pad)
    def select_at(self, x, y):
        for e in reversed(self.elements):
            if e.get("hidden") or e.get("locked"):
                continue  # 隐藏/锁定图层不可点选（学 Inkscape/Figma 图层开关）
            if self._hit(e, x, y): return e
        return None
    def select_in_rect(self, x, y, w, h):
        x0, x1, y0, y1 = min(x, x+w), max(x, x+w), min(y, y+h), max(y, y+h)
        out = []
        for e in self.elements:
            if e.get("hidden") or e.get("locked"):
                continue
            bx, by, bw, bh = rotated_bbox(e)
            if bx <= x1 and bx+bw >= x0 and by <= y1 and by+bh >= y0: out.append(e["id"])
        return out
    def align(self, ids, mode):
        els = [self.get(i) for i in ids]
        if len(els) < 2: raise ValueError("对齐至少选 2 个元素")
        self._push()
        if mode == "left":
            v = min(e["x"] for e in els)
            for e in els: self._shift(e, v - e["x"], 0)
        elif mode == "right":
            v = max(e["x"]+e["w"] for e in els)
            for e in els: self._shift(e, v - (e["x"]+e["w"]), 0)
        elif mode == "top":
            v = min(e["y"] for e in els)
            for e in els: self._shift(e, 0, v - e["y"])
        elif mode == "bottom":
            v = max(e["y"]+e["h"] for e in els)
            for e in els: self._shift(e, 0, v - (e["y"]+e["h"]))
        elif mode == "center_x":
            v = sum(e["x"]+e["w"]/2 for e in els)/len(els)
            for e in els: self._shift(e, v - (e["x"]+e["w"]/2), 0)
        elif mode == "center_y":
            v = sum(e["y"]+e["h"]/2 for e in els)/len(els)
            for e in els: self._shift(e, 0, v - (e["y"]+e["h"]/2))
        else: raise ValueError(f"未知对齐方式 {mode}")
        self.sync_bindings()
        return els


    # ---- v1.2：隐藏/锁定、场景搜索、翻转、均布/网格、设计令牌 ----
    def set_hidden(self, ids, hidden=True):
        if isinstance(ids, str): ids = [ids]
        els = [self.get(i) for i in ids]; self._push()
        for e in els: e["hidden"] = bool(hidden)
        return els
    def set_locked(self, ids, locked=True):
        if isinstance(ids, str): ids = [ids]
        els = [self.get(i) for i in ids]; self._push()
        for e in els: e["locked"] = bool(locked)
        return els
    def search_text(self, query):
        """场景文本搜索（学 Excalidraw scene search）：子串不分大小写。"""
        q = (query or "").strip().lower()
        if not q: return []
        return [e["id"] for e in self.elements
                if q in (e.get("text") or "").lower()]
    def flip(self, ids, axis="horizontal"):
        """绕选中包围盒中心水平/垂直翻转（学 tldraw 5.7 shape flip）。
        线/箭头端点互换方向，手绘点逐点镜像，旋转角同步镜像。"""
        if axis not in ("horizontal", "vertical"):
            raise ValueError("axis 只能是 horizontal/vertical")
        if isinstance(ids, str): ids = [ids]
        els = [self.get(i) for i in ids]
        if not els: raise ValueError("没有选中元素，无法翻转")
        boxes = [(min(e["x"], e["x"]+e["w"]), min(e["y"], e["y"]+e["h"]),
                  max(e["x"], e["x"]+e["w"]), max(e["y"], e["y"]+e["h"]))
                 for e in els]
        cx = (min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2
        cy = (min(b[1] for b in boxes) + max(b[3] for b in boxes)) / 2
        self._push()
        for e in els:
            if axis == "horizontal":
                if e["kind"] in ("line", "arrow"):
                    e["x"] = 2 * cx - e["x"]; e["w"] = -e["w"]
                else:
                    e["x"] = 2 * cx - (e["x"] + e["w"])
                if e["points"]:
                    e["points"] = [[2 * cx - p[0], p[1]] for p in e["points"]]
                e["rotation"] = (180 - (e.get("rotation", 0) or 0)) % 360
            else:
                if e["kind"] in ("line", "arrow"):
                    e["y"] = 2 * cy - e["y"]; e["h"] = -e["h"]
                else:
                    e["y"] = 2 * cy - (e["y"] + e["h"])
                if e["points"]:
                    e["points"] = [[p[0], 2 * cy - p[1]] for p in e["points"]]
                e["rotation"] = (-(e.get("rotation", 0) or 0)) % 360
            if e["kind"] == "pen" and e["points"]:
                xs = [p[0] for p in e["points"]]; ys = [p[1] for p in e["points"]]
                e.update(x=min(xs), y=min(ys),
                         w=max(xs)-min(xs), h=max(ys)-min(ys))
        self.sync_bindings()
        return els
    def distribute(self, ids, axis="x", gap=None):
        """等距均布（学 Figma Auto Layout / draw.io distribute）：
        gap=None 时首尾不动、中间等间距；给 gap 时从首个起按固定间距排。
        返回实际间距。至少 3 个（固定 gap 时至少 2 个）。"""
        if axis not in ("x", "y"): raise ValueError("axis 只能是 x/y")
        els = [self.get(i) for i in ids]
        if len(els) < (2 if gap is not None else 3):
            raise ValueError("均布至少选 3 个元素（固定间距至少 2 个）")
        pos, size = ("x", "w") if axis == "x" else ("y", "h")
        els.sort(key=lambda e: e[pos] + e[size] / 2)
        if gap is None:
            span = (els[-1][pos] + abs(els[-1][size])) - els[0][pos]
            gap = (span - sum(abs(e[size]) for e in els)) / (len(els) - 1)
        self._push(); cur = els[0][pos]
        for e in els:
            d = cur - e[pos]
            self._shift(e, d if axis == "x" else 0, d if axis == "y" else 0)
            cur += abs(e[size]) + gap
        self.sync_bindings()
        return gap
    def arrange_grid(self, ids, cols=3, gap_x=24, gap_y=24):
        """网格整理（学 Figma Grid Layout 基础）：等大单元格行优先排列。"""
        els = [self.get(i) for i in ids]
        if not els: raise ValueError("没有选中元素")
        cols = max(1, int(cols))
        cell_w = max(abs(e["w"]) for e in els)
        cell_h = max(abs(e["h"]) for e in els)
        ox = min(e["x"] for e in els); oy = min(e["y"] for e in els)
        self._push()
        for i, e in enumerate(els):
            tx = ox + (i % cols) * (cell_w + gap_x)
            ty = oy + (i // cols) * (cell_h + gap_y)
            self._shift(e, tx - e["x"], ty - e["y"])
        self.sync_bindings()
        return els
    # 设计令牌（学 Penpot/Figma Variables + DTCG 2025.10 格式思路，自写）
    @staticmethod
    def _token_type(value):
        if isinstance(value, str) and value.startswith("#"): return "color"
        if isinstance(value, (int, float)): return "dimension"
        return "string"
    def set_token(self, name, value):
        """设/改令牌；引用它的元素同步更新（联动，非一次性拷贝）。"""
        name = (name or "").strip()
        if not name or any(c in name for c in " \t\n"):
            raise ValueError("令牌名不能为空或含空白")
        self._push(); self.tokens[name] = value
        for e in self.elements:
            for prop, ref in (e.get("token_refs") or {}).items():
                if ref == name: e[prop] = value
        return name
    def delete_token(self, name):
        if name not in self.tokens: raise KeyError(f"令牌不存在: {name}")
        self._push(); del self.tokens[name]
        for e in self.elements:
            refs = e.get("token_refs") or {}
            for prop in [p for p, r in refs.items() if r == name]:
                del refs[prop]  # 元素保留当前值，只解除联动
    def apply_token(self, ids, name, prop="fill"):
        if name not in self.tokens: raise KeyError(f"令牌不存在: {name}")
        if prop not in ("fill", "stroke", "font_size", "stroke_width"):
            raise ValueError(f"令牌不能应用到 {prop}")
        value = self.tokens[name]; ttype = self._token_type(value)
        if prop in ("fill", "stroke") and ttype != "color":
            raise ValueError(f"令牌 {name} 是 {ttype}，不能用作颜色")
        if prop in ("font_size", "stroke_width") and ttype != "dimension":
            raise ValueError(f"令牌 {name} 是 {ttype}，不能用作尺寸")
        if isinstance(ids, str): ids = [ids]
        els = [self.get(i) for i in ids]; self._push()
        for e in els:
            e[prop] = value
            e.setdefault("token_refs", {})[prop] = name
        return els
    def export_tokens(self):
        """导出 DTCG 风格嵌套 JSON（点号分层，$value/$type）。"""
        out = {}
        for name in sorted(self.tokens):
            node = out
            parts = name.split(".")
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            value = self.tokens[name]
            node[parts[-1]] = {"$value": value,
                               "$type": self._token_type(value)}
        return out
    def import_tokens(self, data):
        """导入 DTCG 风格或扁平 {name: value}；返回导入数量。"""
        flat = {}
        def walk(node, prefix):
            if isinstance(node, dict) and "$value" in node:
                flat[".".join(prefix)] = node["$value"]
            elif isinstance(node, dict):
                for k, v in node.items():
                    if not k.startswith("$"): walk(v, prefix + [k])
            elif prefix:
                flat[".".join(prefix)] = node
        walk(data or {}, [])
        if not flat: raise ValueError("没有可导入的令牌")
        self._push()
        for name, value in flat.items():
            self.tokens[name] = value
            for e in self.elements:
                for prop, ref in (e.get("token_refs") or {}).items():
                    if ref == name: e[prop] = value
        return len(flat)

    # ---- v1.4：箭头绑定/肘形、画板、Flex 布局、CSS 检查 ----
    def _anchor_point(self, target, anchor):
        ax, ay = anchor
        x0 = min(target["x"], target["x"]+target["w"])
        y0 = min(target["y"], target["y"]+target["h"])
        px, py = x0 + ax*abs(target["w"]), y0 + ay*abs(target["h"])
        deg = target.get("rotation", 0) or 0
        if deg % 360:
            cx, cy = element_center(target)
            px, py = rotate_point(px, py, cx, cy, deg)
        return px, py
    def sync_bindings(self):
        """绑定端点跟随目标（学 Excalidraw/tldraw arrow binding）；
        目标已删则解绑但保留当前端点，不让箭头跳走。"""
        by_id = {e["id"]: e for e in self.elements}
        for e in self.elements:
            if e["kind"] not in ("arrow", "line"): continue
            sx, sy, ex, ey = e["x"], e["y"], e["x"]+e["w"], e["y"]+e["h"]
            for key, is_start in (("bind_start", True), ("bind_end", False)):
                b = e.get(key)
                if not b: continue
                t = by_id.get(b.get("id"))
                if t is None or t is e:
                    e[key] = None; continue
                px, py = self._anchor_point(t, (b.get("ax", .5), b.get("ay", .5)))
                if is_start: sx, sy = px, py
                else: ex, ey = px, py
            e["x"], e["y"], e["w"], e["h"] = sx, sy, ex-sx, ey-sy
    @staticmethod
    def _check_anchor(a):
        if a is None: return (0.5, 0.5)
        ax, ay = float(a[0]), float(a[1])
        if not (0 <= ax <= 1 and 0 <= ay <= 1):
            raise ValueError("锚点须在 0-1 之间（相对目标包围盒）")
        return ax, ay
    def bind_arrow(self, arrow_id, start_id=None, end_id=None,
                   start_anchor=(1, .5), end_anchor=(0, .5), arrow_type=None):
        e = self.get(arrow_id)
        if e["kind"] not in ("arrow", "line"):
            raise ValueError("只有箭头/直线可绑定")
        if arrow_type is not None and arrow_type not in ("straight", "elbow"):
            raise ValueError("arrow_type 只能是 straight/elbow")
        binds = {}
        for key, tid, anch in (("bind_start", start_id, start_anchor),
                               ("bind_end", end_id, end_anchor)):
            if tid is None: continue
            if tid == arrow_id: raise ValueError("箭头不能绑定自己")
            self.get(tid)
            ax, ay = self._check_anchor(anch)
            binds[key] = {"id": tid, "ax": ax, "ay": ay}
        if not binds and arrow_type is None:
            raise ValueError("至少给 start_id 或 end_id")
        self._push(); e.update(binds)
        if arrow_type: e["arrow_type"] = arrow_type
        self.sync_bindings(); return e
    def unbind_arrow(self, arrow_id, which="both"):
        e = self.get(arrow_id)
        if which not in ("start", "end", "both"):
            raise ValueError("which 只能是 start/end/both")
        self._push()
        if which in ("start", "both"): e["bind_start"] = None
        if which in ("end", "both"): e["bind_end"] = None
        return e
    def connect(self, start_id, end_id, arrow_type="elbow", text=""):
        """一键连接两元素（流程图）：自动选相对锚点，移动任一端箭头跟随。"""
        if arrow_type not in ("straight", "elbow"):
            raise ValueError("arrow_type 只能是 straight/elbow")
        a, b = self.get(start_id), self.get(end_id)
        if start_id == end_id: raise ValueError("不能连接元素到自己")
        acx, acy = element_center(a); bcx, bcy = element_center(b)
        if abs(bcx-acx) >= abs(bcy-acy):
            sa, ea = ((1, .5), (0, .5)) if bcx >= acx else ((0, .5), (1, .5))
        else:
            sa, ea = ((.5, 1), (.5, 0)) if bcy >= acy else ((.5, 0), (.5, 1))
        arrow = self.add("arrow", acx, acy, bcx-acx, bcy-acy, text=text, fill="none")
        arrow["bind_start"] = {"id": start_id, "ax": sa[0], "ay": sa[1]}
        arrow["bind_end"] = {"id": end_id, "ax": ea[0], "ay": ea[1]}
        arrow["arrow_type"] = arrow_type
        self.sync_bindings(); return arrow
    def add_frame(self, preset=None, x=60, y=60, w=None, h=None, name=None):
        """画板（学 Figma frame/Penpot board/Sketch frame/Canva 尺寸预设）。"""
        if preset is not None:
            if preset not in FRAME_PRESETS:
                raise ValueError(f"画板预设可选 {tuple(FRAME_PRESETS)}")
            label, pw, ph = FRAME_PRESETS[preset]
            w = pw if w is None else w; h = ph if h is None else h
            name = name or label
        w = 800 if w is None else w; h = 600 if h is None else h
        if w <= 0 or h <= 0: raise ValueError("画板宽高须为正")
        el = self.add("frame", x, y, w, h, text=name or "画板",
                      stroke="#9ca3af", fill="#ffffff", stroke_width=1, font_size=14)
        self.elements.remove(el); self.elements.insert(0, el)  # 画板置底不盖内容
        return el
    def frames(self):
        return [e for e in self.elements if e["kind"] == "frame"]
    def elements_in_frame(self, frame_id):
        f = self.get(frame_id)
        if f["kind"] != "frame": raise ValueError("目标不是画板")
        x0, y0 = min(f["x"], f["x"]+f["w"]), min(f["y"], f["y"]+f["h"])
        x1, y1 = x0+abs(f["w"]), y0+abs(f["h"])
        out = []
        for e in self.elements:
            if e is f or e["kind"] == "frame": continue
            cx, cy = element_center(e)
            if x0 <= cx <= x1 and y0 <= cy <= y1: out.append(e)
        return out
    def _frame_contents(self, els):
        extra = []
        for e in els:
            if e["kind"] == "frame":
                extra += [c for c in self.elements_in_frame(e["id"])
                          if c not in els and c not in extra]
        return extra
    def flex_layout(self, ids, direction="row", gap=16, padding=0,
                    align="start", justify="start", wrap=False,
                    container_size=None, origin=None):
        """Flex 自动布局（学 Penpot Flex/Figma Auto Layout/Sketch Stacks）：
        按给定顺序排布，支持换行、交叉轴对齐、主轴分布与内边距。
        与均布/网格不同：顺序即布局顺序，尺寸不一也能对齐。"""
        if direction not in ("row", "column"):
            raise ValueError("direction 只能是 row/column")
        if align not in ("start", "center", "end"):
            raise ValueError("align 只能是 start/center/end")
        if justify not in ("start", "center", "end", "space-between"):
            raise ValueError("justify 只能是 start/center/end/space-between")
        if gap < 0 or padding < 0: raise ValueError("gap/padding 不能为负")
        els = [self.get(i) for i in dict.fromkeys(ids)]
        if not els: raise ValueError("没有选中元素，无法布局")
        row = direction == "row"
        def main(e): return abs(e["w"] if row else e["h"])
        def cross(e): return abs(e["h"] if row else e["w"])
        ox, oy = origin if origin else (
            min(min(e["x"], e["x"]+e["w"]) for e in els),
            min(min(e["y"], e["y"]+e["h"]) for e in els))
        inner = None
        if container_size is not None:
            inner = float(container_size) - 2*padding
            if inner <= 0: raise ValueError("container_size 须大于两倍 padding")
        lines, cur, cur_main = [], [], 0.0
        for e in els:
            need = main(e) if not cur else cur_main + gap + main(e)
            if wrap and inner is not None and cur and need > inner:
                lines.append(cur); cur, cur_main = [e], main(e)
            else:
                cur.append(e); cur_main = need
        if cur: lines.append(cur)
        self._push()
        cross_pos = (oy if row else ox) + padding
        total_cross = 0.0; max_main = 0.0
        for line in lines:
            line_main = sum(main(e) for e in line) + gap*(len(line)-1)
            line_cross = max(cross(e) for e in line)
            avail = inner if inner is not None else line_main
            extra = max(0.0, avail - line_main)
            if justify == "center": start_off, add_gap = extra/2, 0.0
            elif justify == "end": start_off, add_gap = extra, 0.0
            elif justify == "space-between" and len(line) > 1:
                start_off, add_gap = 0.0, extra/(len(line)-1)
            else: start_off, add_gap = 0.0, 0.0
            pos = (ox if row else oy) + padding + start_off
            for e in line:
                off = {"start": 0.0, "center": (line_cross-cross(e))/2,
                       "end": line_cross-cross(e)}[align]
                tx = pos if row else cross_pos + off
                ty = cross_pos + off if row else pos
                mx = min(e["x"], e["x"]+e["w"]); my = min(e["y"], e["y"]+e["h"])
                self._shift(e, tx-mx, ty-my)
                pos += main(e) + gap + add_gap
            cross_pos += line_cross + gap
            total_cross += line_cross + gap
            max_main = max(max_main, line_main)
        self.sync_bindings()
        used_cross = total_cross - gap + 2*padding if lines else 2*padding
        used_main = (container_size if container_size is not None
                     else max_main + 2*padding)
        return {"lines": len(lines),
                "width": used_main if row else used_cross,
                "height": used_cross if row else used_main}
    def color_usage(self):
        """全图颜色清单（学 Sketch selection colors）：fill/stroke 计数。"""
        from collections import Counter
        c = Counter()
        for e in self.elements:
            if e.get("hidden"): continue
            for k in ("fill", "stroke"):
                v = (e.get(k) or "").lower()
                if v and v != "none": c[v] += 1
        return dict(c.most_common())
    def export_css(self):
        """CSS 检查导出（学 Penpot Inspect/Lunacy/Sketch Copy CSS，自写）：
        令牌进 :root 变量，元素绝对定位类名 el-<id>。"""
        lines = ["/* puppy-design CSS 导出（本地生成，无外部资源） */", ":root {"]
        for name in sorted(self.tokens):
            v = self.tokens[name]
            if isinstance(v, (int, float)): v = f"{v:g}px"
            lines.append(f"  --{name.replace('.', '-')}: {v};")
        lines += ["}", f".canvas {{ position: relative; width: {self.width}px; "
                  f"height: {self.height}px; background: {self.background}; "
                  f"overflow: hidden; font-family: sans-serif; }}"]
        for e in self.elements:
            if e.get("hidden"): continue
            x = min(e["x"], e["x"]+e["w"]); y = min(e["y"], e["y"]+e["h"])
            props = ["position: absolute", f"left: {x:g}px", f"top: {y:g}px",
                     f"width: {abs(e['w']):g}px", f"height: {abs(e['h']):g}px",
                     f"font-size: {e['font_size']:g}px"]
            if e["kind"] in ("rect", "ellipse", "diamond", "frame"):
                fill = e["fill"] if e["fill"] != "none" else "transparent"
                props.append(f"background: {fill}")
                style = "dashed" if e["kind"] == "frame" else "solid"
                props.append(f"border: {e['stroke_width']:g}px {style} {e['stroke']}")
                props.append("box-sizing: border-box")
                if e["kind"] == "ellipse": props.append("border-radius: 50%")
                elif e["kind"] == "rect": props.append("border-radius: 6px")
                elif e["kind"] == "diamond":
                    props.append("clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%)")
                elif e["kind"] == "frame": props.append("overflow: hidden")
            elif e["kind"] == "text":
                props.append(f"color: {e['stroke']}")
            else:
                props.append(f"/* {e['kind']} 仅导出包围盒，线条请用 SVG */")
                props.append(f"color: {e['stroke']}")
            deg = e.get("rotation", 0) or 0
            if deg % 360: props.append(f"transform: rotate({deg:g}deg)")
            label = (e.get("text") or e["kind"]).replace("*/", "")[:30]
            lines.append(f".el-{e['id']} {{ /* {label} */ " + "; ".join(props) + "; }")
        return "\n".join(lines) + "\n"

    # ---- 持久化/SVG/PNG ----
    def to_dict(self):
        return {"format": "puppy-design", "version": VERSION, "name": self.name,
                "width": self.width, "height": self.height, "background": self.background,
                "elements": self.elements, "components": self.custom_components,
                "tokens": self.tokens}
    @classmethod
    def from_dict(cls, d):
        if d.get("format") != "puppy-design": raise ValueError("不是小狗设计 JSON 文件")
        doc = cls(d.get("name", "未命名"), d.get("width", 1200), d.get("height", 800), d.get("background", "#ffffff"))
        for e in d.get("elements", []):
            if e.get("kind") not in KINDS: raise ValueError(f"未知元素类型 {e.get('kind')}")
            doc.elements.append(_normalize(e))
        doc.custom_components = d.get("components", {}) or {}
        doc.tokens = d.get("tokens", {}) or {}
        return doc
    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        return path
    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f: return cls.from_dict(json.load(f))
    def to_svg(self, _els=None, _vb=None, _w=None, _h=None):
        W = _w if _w is not None else self.width
        H = _h if _h is not None else self.height
        vb = _vb or f"0 0 {self.width} {self.height}"
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:g}" height="{H:g}" '
               f'viewBox="{vb}">',
               f'<rect x="{vb.split()[0]}" y="{vb.split()[1]}" width="{W:g}" height="{H:g}" fill="{escape(self.background)}"/>',
               '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">'
               '<path d="M0,0 L8,3 L0,6 Z" fill="context-stroke"/></marker></defs>']
        for e in (self.elements if _els is None else _els):
            if e.get("hidden"): continue
            s, fl, sw = escape(e["stroke"]), escape(e["fill"]), e["stroke_width"]
            x, y, w, h = e["x"], e["y"], e["w"], e["h"]; parts = []
            if e["kind"] == "rect":
                parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fl}" stroke="{s}" stroke-width="{sw}"/>')
            elif e["kind"] == "ellipse":
                parts.append(f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{abs(w)/2}" ry="{abs(h)/2}" fill="{fl}" stroke="{s}" stroke-width="{sw}"/>')
            elif e["kind"] == "frame":
                parts.append(f'<rect x="{x}" y="{y}" width="{abs(w)}" height="{abs(h)}" fill="{fl}" stroke="{s}" stroke-width="{sw}" stroke-dasharray="8 5"/>')
                if e["text"]:
                    parts.append(f'<text x="{x}" y="{y-6}" font-size="{e["font_size"]}" fill="{s}" font-family="sans-serif">{escape(e["text"])}</text>')
            elif e["kind"] == "diamond":
                pts = f"{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}"
                parts.append(f'<polygon points="{pts}" fill="{fl}" stroke="{s}" stroke-width="{sw}"/>')
            elif e["kind"] in ("line", "arrow"):
                marker = ' marker-end="url(#arrow)"' if e["kind"] == "arrow" else ""
                if e.get("arrow_type") == "elbow":
                    pts = " ".join(f"{px:g},{py:g}" for px, py in elbow_points(e))
                    parts.append(f'<polyline points="{pts}" fill="none" stroke="{s}" stroke-width="{sw}"{marker}/>')
                else:
                    parts.append(f'<line x1="{x}" y1="{y}" x2="{x+w}" y2="{y+h}" stroke="{s}" stroke-width="{sw}"{marker}/>')
            elif e["kind"] == "text":
                parts.append(f'<text x="{x}" y="{y+e["font_size"]}" font-size="{e["font_size"]}" fill="{s}" '
                             f'font-family="sans-serif">{escape(e["text"])}</text>')
            elif e["kind"] == "pen" and e["points"]:
                pts = " ".join(f"{p[0]},{p[1]}" for p in e["points"])
                parts.append(f'<polyline points="{pts}" fill="none" stroke="{s}" stroke-width="{sw}" '
                             f'stroke-linecap="round" stroke-linejoin="round"/>')
            if e["kind"] in ("rect", "ellipse", "diamond") and e["text"]:
                parts.append(f'<text x="{x+w/2}" y="{y+h/2}" font-size="{e["font_size"]}" fill="{s}" '
                             f'text-anchor="middle" dominant-baseline="middle" font-family="sans-serif">{escape(e["text"])}</text>')
            deg = e.get("rotation", 0) or 0
            if deg % 360 and parts:
                cx, cy = element_center(e)
                out.append(f'<g transform="rotate({deg:g} {cx:g} {cy:g})">' + "".join(parts) + "</g>")
            else:
                out.extend(parts)
        out.append("</svg>"); return "\n".join(out)
    def export_svg(self, path):
        with open(path, "w", encoding="utf-8") as f: f.write(self.to_svg())
        return path
    def export_png(self, path, scale=1.0):
        from .png_export import export_png
        return export_png(self, path, scale=scale)
    def frame_svg(self, frame_id):
        f = self.get(frame_id)
        if f["kind"] != "frame": raise ValueError("目标不是画板")
        x0, y0 = min(f["x"], f["x"]+f["w"]), min(f["y"], f["y"]+f["h"])
        return self.to_svg(_els=self.elements_in_frame(frame_id),
                           _vb=f"{x0:g} {y0:g} {abs(f['w']):g} {abs(f['h']):g}",
                           _w=abs(f["w"]), _h=abs(f["h"]))
    def export_frame_svg(self, frame_id, path):
        with open(path, "w", encoding="utf-8") as fh: fh.write(self.frame_svg(frame_id))
        return path
    def export_frame_png(self, frame_id, path, scale=1.0):
        f = self.get(frame_id)
        if f["kind"] != "frame": raise ValueError("目标不是画板")
        x0, y0 = min(f["x"], f["x"]+f["w"]), min(f["y"], f["y"]+f["h"])
        tmp = Document(f.get("text") or "画板", int(abs(f["w"])), int(abs(f["h"])),
                       f["fill"] if f["fill"] != "none" else self.background)
        for e in self.elements_in_frame(frame_id):
            c = _normalize(copy.deepcopy(e)); self._shift(c, -x0, -y0)
            c["bind_start"] = c["bind_end"] = None
            tmp.elements.append(c)
        return tmp.export_png(path, scale=scale)

def demo_document():
    d = Document("示例流程图")
    d.add("rect", 80, 80, 200, 90, text="开始")
    d.add("ellipse", 420, 80, 200, 90, text="处理", fill="#fef3c7")
    d.connect(d.elements[0]["id"], d.elements[1]["id"], "elbow")
    d.add("text", 80, 230, 300, 30, text="小狗设计 v1.4 示例（箭头绑定+肘形）", fill="none")
    d.add("pen", points=[[80, 300], [160, 340], [240, 300], [320, 340]], fill="none")
    d.insert_component("button", 80, 400)
    r = d.add("rect", 420, 400, 160, 80, text="旋转我", fill="#dcfce7", rotation=15)
    d.set_token("color.primary", "#2563eb"); d.set_token("size.title", 20)
    d.apply_token([r["id"]], "color.primary", "stroke")
    return d
