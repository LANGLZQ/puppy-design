# 小狗设计 puppy-design v1.4.0

本地矢量/白板设计工具，纯标准库+tkinter，无广告、无会员、无账号，文件全在本机。

## 功能
- 形状：矩形/椭圆/直线/箭头/文本/手绘笔迹，拖拽绘制，形状可带标签文字
- 选择/拖动移动/删除（Delete），图层上移/下移/置顶/置底（核心 API）
- 撤销/重做（Ctrl+Z/Y，100 步），左/右/顶/底/居中对齐，网格吸附（snap）
- JSON 保存/打开（开放格式，v1.0 旧文件兼容），真导出 SVG（含箭头 marker、文本转义）
- **画布缩放/平移（v1.1）**：滚轮以光标为中心缩放（10%–800% 档位）、平移工具/右键/中键拖动画布、
  缩放按钮+百分比+重置视图（0 键）；缩放后绘制/选中/拖动坐标自动换算
- **形状旋转（v1.1）**：R/Shift+R ±15°、角度输入对话框、旋转后选中判定与包围盒正确、
  SVG 导出带 `rotate()` transform、PNG 光栅化支持旋转
- **组件/模板库（v1.1）**：内置按钮/卡片/导航栏/输入框/徽章/对话框一键插入（自动成组）；
  选中元素可存为自定义组件，随项目 JSON 持久化，也可导出/导入独立组件库文件复用
- **分组与复制（v1.1）**：Shift+点击多选、成组/解组（Ctrl+G / Ctrl+Shift+G）、整组移动、
  原地复制（Ctrl+D，偏移 +20,+20）、复制/粘贴（Ctrl+C/V）
- **PNG 导出（v1.1）**：纯标准库光栅化（矩形/椭圆/直线/箭头/手绘，含旋转，zlib 编码），
  可选倍率 `--scale`；**文本无字体引擎不渲染字形，画虚线占位框**，带文字的图请用 SVG
- **设计令牌（v1.2，学 Penpot/Figma Variables）**：color.primary/size.title 等令牌，
  元素引用令牌后改令牌值联动更新；DTCG 风格（$value/$type）导入导出
- **翻转/均布/网格（v1.2，学 tldraw/Figma/draw.io）**：水平/垂直翻转（箭头方向同步镜像）、
  等距均布（首尾不动或固定间距）、网格整理
- **隐藏/锁定图层+场景搜索+小地图（v1.2，学 Inkscape/Excalidraw/tldraw）**：
  隐藏元素不导出（SVG/PNG）、锁定不可点选拖动、按文字搜索选中、右下小地图看全画布与视口
- **DESIGN.md 设计系统（v1.3，学 awesome-design-md/Stitch）**：导入解析颜色角色/字体/字号阶梯/间距/圆角令牌并一键应用（引用令牌元素联动、背景同步）；把当前画布沉淀导出 9 节 DESIGN.md；3 套原创预设（清爽蓝/暖纸/深色专业）
- **布局评审（v1.3，学 hallmark audit/taste-skill）**：WCAG 对比度真计算（文本 vs 下层填充/背景）、对齐近失、4px 间距网格、字号/颜色种类、越界、文本重叠、eyebrow 小标签，评分+逐条问题，只报告不改稿
- **组件变体（v1.3，学 OpenUI 生成式 UI 的本地规则版）**：按钮/徽章/输入框/卡片 × 5 状态 × 3 尺寸共 60 种变体一键生成插入，可套设计系统角色色
- **箭头绑定+肘形（v1.4，学 Excalidraw/tldraw）**：箭头两端绑元素归一化锚点，移动/对齐/翻转/均布/旋转自动跟随，删目标解绑不跳走、复制绑定随复制；肘形正交折线，选中 2 个一键连接
- **画板 frame（v1.4，学 Figma/Penpot/Sketch/Canva）**：9 种尺寸预设（手机/平板/桌面/笔记本/幻灯片/方形/竖屏/横幅/A4），插入置底、拖动带内容、单画板 SVG/PNG 裁剪导出
- **Flex 布局+Auto Layout（v1.4，学 Penpot/Figma/Sketch Stacks）**：文档内 flex 按顺序排布（换行/交叉轴对齐/主轴分布/padding，绑定同步）；独立 autolayout 引擎另有 hug/fill/stretch/约束缩放/等价 CSS
- **菱形+CSS 检查导出（v1.4）**：菱形流程图形状；导出 CSS（令牌进 :root 变量、元素绝对定位类），颜色清单进 info
- GUI：工具栏分组、选中高亮、状态栏提示；CLI：demo/info/list/export/export-png/components/insert-component/search/tokens/arrange/designmd/audit/variants/presets/connect/frames/flex/autolayout/css

## 用法
```bash
python puppy_design.py            # 图形界面
python puppy_design.py demo --out ./out   # 生成示例 JSON+SVG+PNG
python puppy_design.py info out/demo.puppy-design.json
python puppy_design.py export out/demo.puppy-design.json out.svg
python puppy_design.py export-png out/demo.puppy-design.json out.png --scale 2
python puppy_design.py components                      # 列组件库
python puppy_design.py insert-component in.json card out.json --x 700 --y 100
python puppy_design.py search out/demo.puppy-design.json 开始
python puppy_design.py tokens out/demo.puppy-design.json export
python puppy_design.py tokens out/demo.puppy-design.json set color.primary '#dc2626'
python puppy_design.py arrange in.json out.json --mode distribute-x
python puppy_design.py designmd export in.json DESIGN.md
python puppy_design.py designmd import DESIGN.md out.json --project in.json
python puppy_design.py audit in.json
python puppy_design.py variants insert in.json button danger lg out.json
python puppy_design.py presets apply in.json dark-pro out.json
python puppy_design.py list out/demo.puppy-design.json
python puppy_design.py connect in.json <起始id> <目标id> out.json --type elbow
python puppy_design.py frames list
python puppy_design.py frames add in.json out.json --preset phone
python puppy_design.py frames export-svg in.json <画板id> frame.svg
python puppy_design.py flex in.json out.json --direction row --gap 16 --wrap --container 700
python puppy_design.py autolayout in.json out.json --direction row --gap 16 --css
python puppy_design.py css in.json out.css
python -m unittest discover -s tests -v
```

## 诚实短板
单机单文件（画板分屏，无多页文档）：无多人协作/原型交互；自动布局为平铺排布（无容器嵌套树/主轴 fill 进文档内 flex，独立引擎有）、箭头绑定不做避障绕线、设计令牌只有颜色/尺寸联动（无主题模式/别名引用链，见 RESEARCH）、
组件是「插入即独立副本」无主组件联动更新（变体为生成式插入，非实例联动）、DESIGN.md 解析只认常见表格/列表/CSS变量写法（散文描述不解析）、评审只算可计算项不判审美、无贝塞尔/布尔运算/图片元素、
PNG 文本只画占位框（无字体引擎）、椭圆旋转在 GUI 用多边形近似、
GUI 未在 Windows/macOS 真机验证（Linux Xvfb 冒烟过）。
