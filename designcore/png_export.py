"""纯标准库 PNG 光栅化导出：矩形/椭圆/直线/箭头/手绘（含旋转），zlib 编码 PNG。
诚实短板：无字体引擎，文本不渲染字形——文本元素画虚线占位框，形状标签不画。
要带文字的图请用 SVG 导出。自己写的实现。"""
import math, struct, zlib
from .core import rotate_point, rotated_bbox, element_center, elbow_points

MAX_DIM = 4000

def parse_color(c, default=(31, 41, 55)):
    if not c or c == "none": return None
    c = c.strip().lstrip("#")
    try:
        if len(c) == 3: c = "".join(ch * 2 for ch in c)
        if len(c) == 6: return tuple(int(c[i:i+2], 16) for i in (0, 2, 4))
    except ValueError:
        return default
    return default

class Raster:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes(bg) * (w * h))
    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i+3] = bytes(rgb)
    def get(self, x, y):
        i = (y * self.w + x) * 3
        return tuple(self.buf[i:i+3])
    def stamp(self, x, y, r, rgb):
        r = max(0, int(round(r)))
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r + r:
                    self.set(int(round(x)) + dx, int(round(y)) + dy, rgb)
    def line(self, x0, y0, x1, y1, width, rgb):
        steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 2))
        r = max(0.5, width / 2)
        for i in range(steps + 1):
            t = i / steps
            self.stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r - 0.5, rgb)

def _draw_filled(raster, e, scale):
    """rect/ellipse：遍历旋转包围盒，逆旋转到本地坐标判内外（支持旋转）。"""
    fill = parse_color(e["fill"]); stroke = parse_color(e["stroke"]) or (31, 41, 55)
    sw = max(1.0, e["stroke_width"] * scale)
    bx, by, bw, bh = rotated_bbox(e)
    cx, cy = element_center(e); deg = e.get("rotation", 0) or 0
    x0, y0 = e["x"], e["y"]; w, h = abs(e["w"]), abs(e["h"])
    if w <= 0 or h <= 0: return
    for py in range(max(0, int(by * scale) - 2), min(raster.h, int((by + bh) * scale) + 3)):
        for px in range(max(0, int(bx * scale) - 2), min(raster.w, int((bx + bw) * scale) + 3)):
            lx, ly = (px + 0.5) / scale, (py + 0.5) / scale
            if deg % 360: lx, ly = rotate_point(lx, ly, cx, cy, -deg)
            if e["kind"] in ("rect", "frame"):
                if not (x0 <= lx <= x0 + w and y0 <= ly <= y0 + h): continue
                edge = min(lx - x0, x0 + w - lx, ly - y0, y0 + h - ly) * scale < sw
            elif e["kind"] == "diamond":
                v = abs(lx - cx) / (w / 2) + abs(ly - cy) / (h / 2)
                if v > 1: continue
                edge = v > 1 - sw / max(1.0, min(w, h) / 2 * scale)
            else:  # ellipse
                rx, ry = w / 2, h / 2
                v = ((lx - cx) / rx) ** 2 + ((ly - cy) / ry) ** 2
                if v > 1: continue
                inner = max(0.0, 1 - sw / max(1.0, min(rx, ry) * scale))
                edge = v > inner * inner
            rgb = stroke if edge else fill
            if rgb: raster.set(px, py, rgb)

def _rot(e, x, y):
    deg = e.get("rotation", 0) or 0
    if not deg % 360: return x, y
    cx, cy = element_center(e)
    return rotate_point(x, y, cx, cy, deg)

def render(doc, scale=1.0):
    if not (0.1 <= scale <= 4): raise ValueError("PNG scale 须在 0.1–4 之间")
    W, H = int(round(doc.width * scale)), int(round(doc.height * scale))
    if W <= 0 or H <= 0 or W > MAX_DIM or H > MAX_DIM:
        raise ValueError(f"PNG 尺寸 {W}x{H} 超出上限 {MAX_DIM}")
    bg = parse_color(doc.background) or (255, 255, 255)
    r = Raster(W, H, bg)
    for e in doc.elements:
        if e.get("hidden"): continue
        stroke = parse_color(e["stroke"]) or (31, 41, 55)
        sw = max(1.0, e["stroke_width"] * scale)
        kind = e["kind"]
        if kind in ("rect", "ellipse", "frame", "diamond"):
            _draw_filled(r, e, scale)
        elif kind in ("line", "arrow"):
            if e.get("arrow_type") == "elbow":
                pts = [_rot(e, px, py) for px, py in elbow_points(e)]
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    r.line(ax * scale, ay * scale, bx * scale, by * scale, sw, stroke)
                ax, ay = pts[-2] if len(pts) > 1 else pts[0]; bx, by = pts[-1]
            else:
                ax, ay = _rot(e, e["x"], e["y"]); bx, by = _rot(e, e["x"] + e["w"], e["y"] + e["h"])
                r.line(ax * scale, ay * scale, bx * scale, by * scale, sw, stroke)
            if kind == "arrow":
                ang = math.atan2(by - ay, bx - ax); size = 14
                for da in (math.radians(155), math.radians(-155)):
                    hx, hy = bx + size * math.cos(ang + da), by + size * math.sin(ang + da)
                    r.line(bx * scale, by * scale, hx * scale, hy * scale, sw, stroke)
        elif kind == "pen" and len(e["points"]) > 1:
            pts = [_rot(e, p[0], p[1]) for p in e["points"]]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                r.line(ax * scale, ay * scale, bx * scale, by * scale, sw, stroke)
        elif kind == "text":
            # 无字体引擎：虚线占位框标注文本位置（诚实标注，见 README）
            w = max(e["w"], 40); h = max(e["h"], e["font_size"] + 6)
            corners = [_rot(e, e["x"], e["y"]), _rot(e, e["x"] + w, e["y"]),
                       _rot(e, e["x"] + w, e["y"] + h), _rot(e, e["x"], e["y"] + h)]
            for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
                steps = max(1, int(max(abs(bx - ax), abs(by - ay)) / 6))
                for i in range(0, steps, 2):  # 虚线
                    t0, t1 = i / steps, min(1, (i + 1) / steps)
                    r.line((ax + (bx - ax) * t0) * scale, (ay + (by - ay) * t0) * scale,
                           (ax + (bx - ax) * t1) * scale, (ay + (by - ay) * t1) * scale, 1, (156, 163, 175))
    return r

def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

def png_bytes(doc, scale=1.0):
    r = render(doc, scale)
    raw = b"".join(b"\x00" + bytes(r.buf[y * r.w * 3:(y + 1) * r.w * 3]) for y in range(r.h))
    ihdr = struct.pack(">IIBBBBB", r.w, r.h, 8, 2, 0, 0, 0)  # 8bit RGB
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")), (r.w, r.h)

def export_png(doc, path, scale=1.0):
    data, size = png_bytes(doc, scale)
    with open(path, "wb") as f: f.write(data)
    return path, size
