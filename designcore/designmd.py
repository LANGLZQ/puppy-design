"""设计系统文档与布局评审（v1.3 新增，独立模块）。

思路借鉴（只学思路、实现自写，不复制任何品牌 DESIGN.md 内容）：
- awesome-design-md / Google Stitch DESIGN.md：一个 Markdown 文件装下整套
  设计系统（颜色角色/字体层级/组件/布局/Do's & Don'ts），本模块做它的
  本地解析器与导出器，解析出的令牌可一键应用到画布。
- OpenUI（生成式 UI）：「描述→即时生成组件」落到本地规则版——组件变体
  矩阵（状态×尺寸）一键生成插入，不依赖大模型/API。
- taste-skill / hallmark（审美规范与设计评审）：把「反 AI 味」口号变成
  可计算的检查——WCAG 对比度、对齐近失、间距网格、字号/颜色种类、
  越界/重叠，给分数+逐条问题清单（audit 只报告不改稿）。
纯标准库。
"""
import copy, math, re
from collections import Counter

_HEX = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
_ROLE_HINTS = [
    ("primary", ("primary", "主色", "品牌色", "brand", "accent", "强调")),
    ("background", ("background", "背景", "canvas", "bg")),
    ("surface", ("surface", "卡片", "card", "panel")),
    ("text", ("text", "正文", "foreground", "ink", "标题色")),
    ("muted", ("muted", "次要", "secondary text", "灰", "subtle")),
    ("danger", ("danger", "error", "错误", "危险", "red")),
    ("success", ("success", "成功", "green")),
    ("border", ("border", "边框", "divider", "line")),
]

def normalize_hex(value):
    v = str(value).strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3}", v):
        return "#" + "".join(c * 2 for c in v[1:])
    if re.fullmatch(r"#[0-9a-f]{6}", v):
        return v
    raise ValueError(f"不是合法颜色（要 #rrggbb）：{value!r}")

def _slug(name):
    s = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", "-", str(name).strip().lower()).strip("-")
    return s or "color"

def _role_for(name):
    low = str(name).lower()
    for role, hints in _ROLE_HINTS:
        if any(h in low for h in hints):
            return role
    return None

# ---------------- DESIGN.md 解析 ----------------
def parse_design_md(text):
    """解析 DESIGN.md 文本 -> 设计系统 dict。

    支持常见写法：颜色表格行、- **名称** (#hex)、--color-x: #hex;
    字体 font-family / 字体：X、字号表 16px、间距 scale 4/8/16、
    --spacing-md: 16px、border-radius / 圆角 8px。解析不到的字段为空，
    不瞎编。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("DESIGN.md 内容为空")
    system = {"name": "未命名设计系统", "colors": {}, "roles": {},
              "font_family": "", "font_sizes": [], "spacing": [],
              "radius": None, "sections": []}
    lines = text.splitlines()
    section = ""
    for raw in lines:
        line = raw.strip()
        m = re.match(r"#\s+(.+)", line)
        if m and system["name"] == "未命名设计系统":
            system["name"] = re.sub(r"\s*design(\.md)?\s*$", "", m.group(1),
                                    flags=re.I).strip() or m.group(1)
            continue
        m = re.match(r"#{2,3}\s+(?:\d+[.、]\s*)?(.+)", line)
        if m:
            section = m.group(1).strip()
            system["sections"].append(section)
            continue
        # CSS 变量
        m = re.search(r"--([\w-]+)\s*:\s*([^;]+);?", line)
        if m:
            var, val = m.group(1).lower(), m.group(2).strip()
            hexm = _HEX.search(val)
            if hexm and ("color" in var or _role_for(var)):
                name = re.sub(r"^color[-_]", "", var)
                _add_color(system, name, hexm.group(0))
                continue
            num = re.search(r"([\d.]+)\s*px", val)
            if num and ("spacing" in var or "space" in var or "gap" in var):
                system["spacing"].append(float(num.group(1))); continue
            if num and "radius" in var:
                system["radius"] = float(num.group(1)); continue
            if "font" in var and "family" in var:
                system["font_family"] = val.strip("`'\""); continue
        # 颜色：表格行 / 列表行，名称在 hex 之前
        hexm = _HEX.search(line)
        if hexm and ("color" in section.lower() or "颜色" in section
                     or "palette" in section.lower() or "|" in line
                     or line.startswith(("-", "*"))):
            before = line[:hexm.start()]
            name = re.sub(r"[|*`#:\-—–()（）\[\]]", " ", before).strip()
            name = re.sub(r"\s+", " ", name)
            # 表格首列优先
            cells = [c.strip(" *`") for c in line.strip("|").split("|")]
            if len(cells) > 1 and cells[0] and not _HEX.search(cells[0]):
                name = cells[0]
            if name and len(name) <= 40 and not re.fullmatch(r"[\d.\s]+", name):
                _add_color(system, name, hexm.group(0))
        # 字体
        m = re.search(r"(?:font-family|字体|字體)\s*[:：]\s*`?([^`|;，,]+)", line, re.I)
        if m and not system["font_family"]:
            system["font_family"] = m.group(1).strip(" `'\"")
        # 字号（字体章节或 font-size 行）
        if "typograph" in section.lower() or "字体" in section or "font-size" in line:
            for num in re.findall(r"([\d.]+)\s*px", line):
                v = float(num)
                if 8 <= v <= 96:
                    system["font_sizes"].append(v)
        # 间距阶梯
        if ("spacing" in section.lower() or "间距" in section
                or "layout" in section.lower() or "布局" in section):
            if re.search(r"spacing|间距|scale|阶梯|grid|网格", line, re.I):
                for num in re.findall(r"([\d.]+)\s*(?:px)?\b", line.split(":", 1)[-1]):
                    v = float(num)
                    if 2 <= v <= 128:
                        system["spacing"].append(v)
        m = re.search(r"(?:border-radius|圆角|radius)\s*[:：]?\s*([\d.]+)\s*px", line, re.I)
        if m:
            system["radius"] = float(m.group(1))
    system["font_sizes"] = sorted(set(system["font_sizes"]))
    system["spacing"] = sorted(set(system["spacing"]))
    return system

def _add_color(system, name, hex_value):
    key = _slug(name)
    try:
        value = normalize_hex(hex_value)
    except ValueError:
        return
    if key not in system["colors"]:
        system["colors"][key] = value
    role = _role_for(name) or _role_for(key)
    if role and role not in system["roles"]:
        system["roles"][role] = value

def system_to_tokens(system):
    """设计系统 -> 画布令牌 dict（color.primary / font.size.1 / spacing.2…）。"""
    tokens = {}
    for role, value in system.get("roles", {}).items():
        tokens[f"color.{role}"] = value
    for name, value in system.get("colors", {}).items():
        tokens.setdefault(f"color.{name}", value)
    for i, size in enumerate(system.get("font_sizes", [])):
        tokens[f"font.size.{i + 1}"] = size
    if system.get("font_family"):
        tokens["font.family"] = system["font_family"]
    for i, sp in enumerate(system.get("spacing", [])):
        tokens[f"spacing.{i + 1}"] = sp
    if system.get("radius") is not None:
        tokens["radius.default"] = system["radius"]
    return tokens

def apply_design_system(doc, system, recolor=False):
    """一键应用：令牌写入 doc（引用令牌的元素联动，复用既有 set_token）、
    背景色同步；recolor=True 时把矩形/椭圆的旧主色填充换成新主色。
    返回应用的令牌数。"""
    tokens = system_to_tokens(system)
    if not tokens:
        raise ValueError("这个设计系统里没解析到颜色/字体/间距令牌，没法应用")
    old_primary = doc.tokens.get("color.primary")
    for name, value in tokens.items():
        doc.set_token(name, value)
    bg = system.get("roles", {}).get("background")
    if bg:
        doc.background = bg
    if recolor and system.get("roles", {}).get("primary"):
        new_primary = system["roles"]["primary"]
        for e in doc.elements:
            if old_primary and e.get("fill") == old_primary:
                e["fill"] = new_primary
            if e["kind"] in ("rect", "ellipse") and not e.get("token_refs"):
                pass  # 不乱改没引用令牌的元素，避免毁稿
    return len(tokens)

# ---------------- DESIGN.md 导出 ----------------
def export_design_md(doc, name=None):
    """把当前画布沉淀成 9 节 DESIGN.md（颜色按使用频次+令牌、字号、
    间距按元素间隙统计），供 AI 助手/同事照着做一致 UI。"""
    title = name or doc.name or "未命名设计"
    color_counts = Counter()
    for e in doc.elements:
        for key in ("fill", "stroke"):
            v = e.get(key)
            if v and v != "none":
                try:
                    color_counts[normalize_hex(v)] += 1
                except ValueError:
                    pass
    token_colors = {k[6:]: v for k, v in doc.tokens.items()
                    if k.startswith("color.") and isinstance(v, str)}
    sizes = sorted({float(e.get("font_size", 18)) for e in doc.elements
                    if e["kind"] == "text"})
    gaps = _element_gaps(doc)
    spacing = sorted({round(g) for g in gaps if 2 <= g <= 128})[:8] or [4, 8, 16, 24, 32]
    lines = [f"# {title} DESIGN.md", "",
             "> 由小狗设计 puppy-design 从画布自动沉淀；颜色/字号/间距均来自真实元素统计。", "",
             "## 1. Visual Theme & Atmosphere 视觉主题",
             f"画布 {doc.width}×{doc.height}，背景 `{doc.background}`，共 {len(doc.elements)} 个元素。", "",
             "## 2. Color Palette & Roles 颜色与角色", "",
             "| 名称 | 颜色 | 角色/用量 |", "|---|---|---|"]
    seen = set()
    for role, value in sorted(token_colors.items()):
        try:
            value = normalize_hex(value)
        except ValueError:
            continue
        lines.append(f"| {role} | `{value}` | 令牌 color.{role} |")
        seen.add(value)
    for value, count in color_counts.most_common():
        if value not in seen:
            lines.append(f"| color-{value[1:]} | `{value}` | 画布中使用 {count} 次 |")
    lines += ["", "## 3. Typography Rules 字体规则", ""]
    family = doc.tokens.get("font.family", "")
    if family:
        lines.append(f"- font-family: {family}")
    if sizes:
        lines.append("- 字号阶梯：" + " / ".join(f"{s:g}px" for s in sizes))
    else:
        lines.append("- 画布暂无文本元素，字号未定。")
    lines += ["", "## 4. Component Stylings 组件样式", ""]
    comps = doc.list_components() if hasattr(doc, "list_components") else []
    if comps:
        for c in comps:
            lines.append(f"- {c['name']}（{c['label']}，{c['elements']} 个元素）")
    else:
        lines.append("- 暂无组件。")
    lines += ["", "## 5. Layout Principles 布局原则", "",
              "- 间距阶梯（px）：" + " / ".join(str(s) for s in spacing),
              "- 元素左边缘尽量对齐到同一竖线；间距优先取阶梯值，别随手拖。", "",
              "## 6. Depth & Elevation 层级",
              "- 用填充色深浅区分层级，不用重阴影堆叠。", "",
              "## 7. Do's and Don'ts 要与不要",
              "- 要：正文与背景对比度 ≥ 4.5:1（WCAG AA）；一屏主色只突出一个主行动。",
              "- 不要：紫蓝渐变+发光光斑、三张一模一样的卡片、每行标题上方都加小标签。", "",
              "## 8. Responsive Behavior 响应式",
              "- 窄屏时多列改单列，间距阶梯降一档，字号不低于 12px。", "",
              "## 9. Agent Prompt Guide 给 AI 助手的提示",
              f"照本文件做 UI：主色取 color.primary，字号只用第 3 节阶梯，"
              f"间距只用第 5 节阶梯，背景 `{doc.background}`。", ""]
    return "\n".join(lines)

def _element_gaps(doc):
    els = [e for e in doc.elements if not e.get("hidden")]
    gaps = []
    by_row = sorted(els, key=lambda e: (round(e["y"] / 20), e["x"]))
    for a, b in zip(by_row, by_row[1:]):
        if abs(a["y"] - b["y"]) < 20:
            gap = b["x"] - (a["x"] + a["w"])
            if gap > 0:
                gaps.append(gap)
    by_col = sorted(els, key=lambda e: (round(e["x"] / 20), e["y"]))
    for a, b in zip(by_col, by_col[1:]):
        if abs(a["x"] - b["x"]) < 20:
            gap = b["y"] - (a["y"] + a["h"])
            if gap > 0:
                gaps.append(gap)
    return gaps

# ---------------- 内置设计系统预设（原创，非品牌复刻） ----------------
BUILTIN_SYSTEMS = {
    "clean-blue": {"name": "清爽蓝（原创预设）",
                   "colors": {}, "font_family": "PingFang SC, Microsoft YaHei, sans-serif",
                   "font_sizes": [12, 14, 16, 20, 28], "spacing": [4, 8, 16, 24, 32, 48],
                   "radius": 8, "sections": [],
                   "roles": {"primary": "#2563eb", "background": "#ffffff",
                             "surface": "#eff6ff", "text": "#1f2937",
                             "muted": "#6b7280", "danger": "#dc2626",
                             "success": "#059669", "border": "#d1d5db"}},
    "warm-paper": {"name": "暖纸（原创预设）",
                   "colors": {}, "font_family": "Songti SC, SimSun, serif",
                   "font_sizes": [13, 15, 18, 24, 34], "spacing": [6, 12, 20, 32, 48],
                   "radius": 4, "sections": [],
                   "roles": {"primary": "#b45309", "background": "#fffaf0",
                             "surface": "#fef3c7", "text": "#292524",
                             "muted": "#78716c", "danger": "#b91c1c",
                             "success": "#15803d", "border": "#e7e5e4"}},
    "dark-pro": {"name": "深色专业（原创预设）",
                 "colors": {}, "font_family": "PingFang SC, Microsoft YaHei, sans-serif",
                 "font_sizes": [12, 14, 16, 22, 32], "spacing": [4, 8, 12, 20, 32],
                 "radius": 10, "sections": [],
                 "roles": {"primary": "#38bdf8", "background": "#0f172a",
                           "surface": "#1e293b", "text": "#f1f5f9",
                           "muted": "#94a3b8", "danger": "#f87171",
                           "success": "#34d399", "border": "#334155"}},
}

# ---------------- WCAG 对比度 ----------------
def relative_luminance(hex_color):
    v = normalize_hex(hex_color)[1:]
    channels = []
    for i in (0, 2, 4):
        c = int(v[i:i + 2], 16) / 255.0
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def contrast_ratio(fg, bg):
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)

def wcag_grade(ratio, large_text=False):
    if ratio >= 7:
        return "AAA"
    if ratio >= (3 if large_text else 4.5):
        return "AA"
    return "不达标"

# ---------------- 布局评审（audit） ----------------
def audit_document(doc):
    """可计算的布局评审：对比度/对齐近失/间距网格/字号与颜色种类/
    越界/文本重叠/小字。返回 {score, grade, issues:[...], stats}，
    只报告不改稿（学 hallmark audit）。"""
    issues = []
    els = [e for e in doc.elements if not e.get("hidden")]
    def add(level, code, message, eid=None):
        issues.append({"level": level, "code": code, "message": message,
                       "element_id": eid})
    # 对比度：文本色 vs 其下方最近的填充形状，否则 vs 画布背景
    for e in els:
        if e["kind"] != "text" or not (e.get("text") or "").strip():
            continue
        fg = e.get("stroke") or "#1f2937"
        bg = doc.background
        cx, cy = e["x"] + e["w"] / 2, e["y"] + e["h"] / 2
        for under in els:
            if under is e or under["kind"] not in ("rect", "ellipse"):
                continue
            if (under["x"] <= cx <= under["x"] + under["w"]
                    and under["y"] <= cy <= under["y"] + under["h"]
                    and under.get("fill") not in (None, "none")):
                bg = under["fill"]
        try:
            ratio = contrast_ratio(fg, bg)
        except ValueError:
            continue
        large = float(e.get("font_size", 18)) >= 24
        if wcag_grade(ratio, large) == "不达标":
            add("error", "contrast",
                f"文本「{e['text'][:12]}」对比度 {ratio:.2f}:1 不达标"
                f"（{'大字需≥3' if large else '正文需≥4.5'}，{fg} on {bg}）", e["id"])
        if float(e.get("font_size", 18)) < 12:
            add("warn", "tiny-font",
                f"文本「{e['text'][:12]}」字号 {e['font_size']:g}px 小于 12px，难读", e["id"])
    # 对齐近失：左边缘差 2~8px（想对齐没对齐）
    lefts = sorted((e["x"], e["id"]) for e in els if e["kind"] != "pen")
    for (x1, id1), (x2, id2) in zip(lefts, lefts[1:]):
        if 2 <= x2 - x1 <= 8:
            add("warn", "align-near-miss",
                f"两个元素左边缘差 {x2 - x1:g}px（{x1:g} vs {x2:g}），像想对齐没对齐", id2)
    # 间距网格：间隙不在 4 的倍数附近
    gaps = _element_gaps(doc)
    off_grid = [g for g in gaps if min(g % 4, 4 - g % 4) > 1]
    if gaps and len(off_grid) / len(gaps) > 0.5:
        add("warn", "spacing-off-grid",
            f"{len(off_grid)}/{len(gaps)} 个元素间隙不在 4px 网格上，间距显随手")
    if len(gaps) >= 3:
        mean = sum(gaps) / len(gaps)
        var = sum((g - mean) ** 2 for g in gaps) / len(gaps)
        if mean > 0 and math.sqrt(var) / mean > 0.9:
            add("info", "spacing-uneven",
                f"元素间隙忽大忽小（均值 {mean:.0f}px，波动系数 "
                f"{math.sqrt(var) / mean:.2f}），看看是不是该统一")
    # 种类过多
    sizes = {float(e.get("font_size", 18)) for e in els if e["kind"] == "text"}
    if len(sizes) > 4:
        add("warn", "font-size-variety",
            f"用了 {len(sizes)} 种字号（{sorted(sizes)}），建议收敛到 ≤4 档阶梯")
    colors = set()
    for e in els:
        for k in ("fill", "stroke"):
            if e.get(k) and e[k] != "none":
                colors.add(str(e[k]).lower())
    if len(colors) > 8:
        add("warn", "color-variety",
            f"用了 {len(colors)} 种颜色，建议收敛到设计令牌里的 ≤8 种")
    # 越界与文本重叠
    for e in els:
        if (e["x"] < 0 or e["y"] < 0 or e["x"] + e["w"] > doc.width
                or e["y"] + e["h"] > doc.height):
            add("error", "out-of-canvas",
                f"元素 {e['kind']}「{(e.get('text') or '')[:10]}」超出画布边界", e["id"])
    texts = [e for e in els if e["kind"] == "text"]
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
            oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
            if ox > 4 and oy > 4:
                add("warn", "text-overlap",
                    f"文本「{a['text'][:10]}」与「{b['text'][:10]}」重叠", b["id"])
    # AI 味小标签：多个全大写短文本（eyebrow）
    eyebrows = [e for e in texts if e.get("text", "").strip()
                and e["text"].strip().isupper() and len(e["text"].strip()) <= 16
                and e["text"].strip().isascii()]
    if len(eyebrows) >= 3:
        add("info", "eyebrow-overuse",
            f"{len(eyebrows)} 处全大写小标签（eyebrow），是典型 AI 味排版，考虑删减")
    penalty = sum({"error": 15, "warn": 6, "info": 2}[i["level"]] for i in issues)
    score = max(0, 100 - penalty)
    grade = "优" if score >= 90 else "良" if score >= 75 else "中" if score >= 55 else "差"
    return {"score": score, "grade": grade, "issues": issues,
            "stats": {"elements": len(els), "font_sizes": sorted(sizes),
                      "colors": len(colors), "gaps": [round(g, 1) for g in gaps]}}

# ---------------- 组件变体生成（OpenUI 思路的本地规则版） ----------------
VARIANT_STATES = {
    "primary": {"fill": "#2563eb", "stroke": "#2563eb", "text": "#ffffff"},
    "secondary": {"fill": "#f3f4f6", "stroke": "#d1d5db", "text": "#1f2937"},
    "danger": {"fill": "#dc2626", "stroke": "#dc2626", "text": "#ffffff"},
    "success": {"fill": "#059669", "stroke": "#059669", "text": "#ffffff"},
    "disabled": {"fill": "#e5e7eb", "stroke": "#e5e7eb", "text": "#9ca3af"},
}
VARIANT_SIZES = {"sm": 0.75, "md": 1.0, "lg": 1.35}
VARIANT_COMPONENTS = ("button", "badge", "input", "card")

def variant_specs():
    return [{"component": c, "state": s, "size": z}
            for c in VARIANT_COMPONENTS for s in VARIANT_STATES
            for z in VARIANT_SIZES]

def insert_variant(doc, component, state="primary", size="md", x=100, y=100,
                   system=None):
    """按 状态×尺寸 生成组件变体并插入画布（成组）。给了设计系统时
    primary/danger/success 用系统角色色。返回新元素 id 列表。"""
    from .core import BUILTIN_COMPONENTS
    if component not in VARIANT_COMPONENTS:
        raise ValueError(f"变体只支持 {VARIANT_COMPONENTS}，收到 {component!r}")
    if state not in VARIANT_STATES:
        raise ValueError(f"状态可选 {tuple(VARIANT_STATES)}，收到 {state!r}")
    if size not in VARIANT_SIZES:
        raise ValueError(f"尺寸可选 {tuple(VARIANT_SIZES)}，收到 {size!r}")
    palette = dict(VARIANT_STATES[state])
    if system:
        roles = system.get("roles", {})
        if state in roles:
            palette["fill"] = palette["stroke"] = roles[state]
        if state == "secondary" and roles.get("surface"):
            palette["fill"] = roles["surface"]
        if state == "secondary" and roles.get("text"):
            palette["text"] = roles["text"]
    scale = VARIANT_SIZES[size]
    templates = copy.deepcopy(BUILTIN_COMPONENTS[component]["elements"])
    ids = []
    for tpl in templates:
        kind = tpl["kind"]
        fill, stroke = tpl["fill"], tpl["stroke"]
        if kind in ("rect", "ellipse"):
            # 主形状（第一个）上状态色，其余保持原样但边框跟随
            if not ids:
                fill, stroke = palette["fill"], palette["stroke"]
            elif component == "card":
                pass
            else:
                stroke = palette["stroke"]
        elif kind == "text":
            stroke = palette["text"] if component in ("button", "badge") else stroke
        el = doc.add(kind, x + tpl["x"] * scale, y + tpl["y"] * scale,
                     tpl["w"] * scale, tpl["h"] * scale, text=tpl["text"],
                     stroke=stroke, fill=fill,
                     stroke_width=tpl["stroke_width"],
                     font_size=max(10, round(tpl["font_size"] * scale)))
        ids.append(el["id"])
    if len(ids) > 1:
        doc.group(ids)
    return ids
