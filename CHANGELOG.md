# 更新日志

## v1.4.0（2026-12-23 晚轮）
广搜 Figma/Penpot 2.20/Excalidraw/tldraw/Canva/Sketch 2026.4/Lunacy/Graphite/
Inkscape 逐家抽优点落地（见 RESEARCH.md 本轮追加），含助手五同轮 autolayout
引擎（见下方其记录）：
- 箭头绑定+肘形路由：归一化锚点、移动/对齐/翻转/均布/旋转全跟随、删目标
  解绑不跳走、复制绑定重映射；connect 一键连接，SVG/PNG/GUI 同步。
- 画板 frame：9 种尺寸预设（手机/平板/桌面/幻灯片/方形/竖屏/横幅/A4 等）、
  插入置底不盖内容、拖动带内容、单画板 SVG/PNG 裁剪导出。
- Flex 布局（文档内，顺序/换行/对齐/分布/padding，绑定同步）+ 菱形元素 +
  CSS 检查导出（令牌变量+定位类）+ 颜色清单；CLI list/connect/frames/flex/css。
- 自检修复：画板后插入盖住内容（改置底，PNG 像素验证）。
- 测试 58 → 80 个全过（+助手五 autolayout 5 + 本轮 v14 17）；CLI 真跑
  demo/list/connect/frames/flex/css/autolayout，GUI Xvfb 冒烟过。

## 本轮优化（2026-12-23晚，不升版）
- 新模块 designcore/autolayout.py：Auto Layout(row/col/gap/padding/justify/align/wrap/hug/fill)+约束缩放+CSS导出；CLI autolayout

## v1.3.0（2026-12-23）
广搜 awesome-design-md/OpenUI/taste-skill/hallmark 逐家抽优点落地
（见 RESEARCH.md 本轮追加），新模块 designcore/designmd.py：
- DESIGN.md 导入解析（颜色角色/字体/字号/间距/圆角，表格/列表/CSS变量
  三种写法）+ 一键应用令牌联动+背景同步；画布沉淀导出 9 节 DESIGN.md；
  3 套原创设计系统预设。CLI designmd/presets，GUI 导入/导出按钮。
- 布局评审 audit：WCAG 对比度真计算、对齐近失、间距网格/均匀度、
  字号/颜色种类、越界、文本重叠、eyebrow 检测，评分+问题清单。
- 组件变体生成：4 组件×5 状态×3 尺寸=60 种，可套设计系统色。CLI variants。
- 测试 41 → 58 个全过；CLI 真跑 demo/designmd/audit/presets/variants。

## v1.2.0（2026-12-23 早轮）
广搜 Penpot 2.20/Excalidraw/tldraw 5.7/Figma/draw.io/Lucidchart/Miro/Canva/
Inkscape/Graphite/Pencil 逐家抽优点落地（见 RESEARCH.md 本轮追加）：
- 设计令牌：set/apply/delete，元素 token_refs 联动更新，DTCG 风格导入导出，
  随项目 JSON 持久化+撤销；CLI tokens list/export/import/set。
- 翻转（水平/垂直，箭头/手绘/旋转同步镜像）、等距均布（等间距/固定间距）、
  网格整理；GUI 按钮+CLI arrange。
- 隐藏/锁定图层（不可点选/框选，隐藏不进 SVG/PNG）、场景文本搜索、
  小地图模型+GUI 右下小地图（元素缩略+视口框）。
- 修复：箭头水平翻转端点公式（自检抓到）；旧 JSON 兼容。
- 测试 33 → 41 个全过；CLI 真跑 demo/search/tokens/arrange，GUI Xvfb 冒烟过。

## v1.1.0（2026-12-22）
- 画布缩放/平移：Viewport 视图变换模型（档位 10%–800%、屏幕↔画布换算、滚轮以光标为中心），
  GUI 滚轮/按钮缩放+平移工具/右键拖动，缩放后绘制/选中/拖动坐标正确。
- 形状旋转：rotation 属性、旋转包围盒、旋转后选中判定、SVG `rotate()` transform，
  GUI R/Shift+R 与角度输入。
- 组件/模板库：内置按钮/卡片/导航栏/输入框/徽章/对话框一键插入（自动成组）；
  选中存为自定义组件，随项目 JSON 持久化 + 独立组件库文件导入导出；CLI components/insert-component。
- 分组与复制：Shift 多选、框选 API、成组/解组/整组移动、duplicate 偏移复制、复制/粘贴。
- PNG 导出：纯标准库光栅化基础形状（含旋转）+ zlib 编码，CLI export-png --scale；
  文本无字体引擎，诚实画虚线占位框（带字用 SVG）。
- 修复：GUI 拖拽移动现在整段一步撤销（此前拖动不进撤销栈）；v1.0 JSON 向后兼容。
- 测试 33 个全过（新增 23：视图/旋转/组件/分组/复制/PNG 像素校验）。短板见 README。

## v1.0.0（2026-12-22）
- 首版：本地矢量/白板设计：形状/手绘/文本/图层/对齐/JSON/SVG（无广告）
- 纯标准库+tkinter，中文界面，无广告无会员无弹窗。
- CLI+GUI+单测+PyInstaller 打包工作流齐备。短板见 README。
