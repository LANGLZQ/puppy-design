# 调研 RESEARCH（2026-12-22，网络+GitHub，只学思路不抄代码）

## 搜了谁、抽什么、落地什么
| 对象 | 抽的优点 | 落地 |
|---|---|---|
| Penpot（MPL-2.0，GitHub penpot/penpot） | 基于开放标准 SVG、图层/对齐、文件自托管不锁厂商 | SVG 真导出为一等公民、图层顺序、开放 JSON |
| Excalidraw（MIT，GitHub excalidraw/excalidraw） | 打开即画布、矩形/椭圆/箭头/线/手绘/文本、撤销、导出 PNG/SVG/JSON 开放格式、单键工具 | 同款工具集+手绘笔迹+撤销重做+JSON/SVG 双导出 |
| tldraw（Apache-2.0 系 SDK） | 箭头吸附、形状+富文本、干净几何渲染、导出 SVG/PNG/JSON | 箭头 marker、形状标签、网格吸附 snap |
| Figma（商业 SaaS） | 组件/自动布局/原型/协作是标杆，但按席位收费、云端锁定 | 只学「对齐/图层」基础交互，不学收费与云锁定 |
| draw.io/diagrams.net（对照） | 导出格式全、XML 可嵌图 | 提醒：源文件与导出分离保存（JSON 源+SVG 导出） |

## 没做什么及理由
- 多人实时协作/组件系统/设计令牌/自动布局/原型：需服务端与大工程，v1 本地单机先把画布做真。
- PNG 导出：纯标准库无矢量光栅化，硬凑会糊；SVG 是真矢量，转换工具成熟。
- 手绘抖动风/压感笔：Excalidraw/tldraw 的标志性体验，tkinter 无压感 API，先做平滑笔迹。
许可证：以上均为思路借鉴，代码全部自己写，未复制任何项目代码/素材。

---

# v1.1.0 轮换调研（2026-12-22，网络+GitHub，只学思路不抄代码）

## 搜了谁、抽什么、落地什么
| 对象 | 抽的优点（本轮新查） | 落地 |
|---|---|---|
| Excalidraw（MIT，GitHub excalidraw/excalidraw，查其 CHANGELOG/Excalidraw+ 更新） | 近期加 minimap、zoom 菜单（放大/缩小/适屏/重置）、Ctrl+滚轮以光标为中心缩放、右键平移、Alt 拖拽复制、PNG 高清导出、元素成组后整组选中 | Viewport 档位缩放+光标中心缩放+右键/中键平移+重置视图；duplicate 偏移复制；成组后点任一成员扩选整组；PNG 导出带倍率 |
| tldraw（查对比资料） | 无限画布 pan+zoom+minimap、Frames+grouping、导出 PNG/SVG/JSON、形状库 | 分组模型（group_id/整组移动/解组）+框选 API；PNG/SVG/JSON 三导出齐 |
| Penpot（查官方组件/资产库文档） | 组件=可复用图层组、主组件+实例、资产库拖入画布、Ctrl+K 建组件、组件可分组/分离实例 | 内置组件模板（按钮/卡片/导航栏/输入框/徽章/对话框）一键插入自动成组；选中存为自定义组件持久化进项目+独立组件库文件。未做主组件联动（见下） |
| Figma（查与 Penpot 对比资料） | 组件变体/属性、Auto Layout、Variables/设计令牌、原型是标杆，但云端+按席位收费 | 只学「组件复用+旋转/缩放基础交互」，不学收费云锁定；变体/自动布局未做 |

## 没做什么及理由
- 主组件联动更新/变体/实例覆盖（Penpot/Figma 核心）：需实例引用与属性覆盖模型，v1.1 先做
  「插入即独立副本」的可复用模板，避免半成品联动把用户文件改坏；后续轮换再做。
- minimap 小地图：Excalidraw/tldraw 都有，但本工具单画布尺寸有限，缩放档位+重置已够用，
  优先级低于旋转/组件/PNG。
- 自动布局/设计令牌/原型/多人协作：同 v1 理由，需大工程/服务端，本地单机先不做。
- PNG 文本字形：纯标准库无字体引擎，硬画点阵中文不可读；诚实画虚线占位框，带字用 SVG。
- 贝塞尔/布尔运算/图片元素：本轮五项已满，留后续轮换。
许可证：以上均为思路借鉴，代码与组件模板全部自己写，未复制任何项目代码/素材/模板。

---
# v1.2.0 早轮调研（2026-12-23，browser.search 实查，只学思路不抄代码）
来源：Penpot 2.20 发布文（alternativeto）、2026 开源 Figma 替代横评
（ledevaugmente/swaptosaas）、Figma/Penpot 设计令牌与 DTCG 2025.10 综述
（fullstack.solidiq/socrea）、Excalidraw vs tldraw 对比（dalao，含 tldraw
5.7 命令面板/形状翻转、Excalidraw 场景搜索/肘形箭头）、tldraw 官方
release notes、2026 图表工具榜单（cysoro/adziq：diagrams.net/Lucidchart/
Miro/Canva/Visio）、Inkscape/Graphite/Pencil 横评（forgepc/opensourcepicks）。
| 对象 | 抽的优点 | 落地 |
|---|---|---|
| Penpot 2.19/2.20 | 设计令牌一等公民、共享令牌库、令牌可读 API 进 CI | 本地令牌+元素联动+DTCG 导入导出 |
| Figma | Variables/Auto Layout/Grid/Check designs 查硬编码 | 令牌联动、均布/网格整理（容器式布局未做） |
| Excalidraw | 场景搜索、minimap、命令面板 | 文本搜索选中、小地图 |
| tldraw 5.7 | 形状级翻转、命令面板、动作门控 | 水平/垂直翻转（含箭头镜像） |
| draw.io/Lucidchart/Miro/Canva | 免费无账号本地文件、形状库、均布对齐、模板 | 保持本地优先；均布/网格 |
| Inkscape/Graphite/Pencil | 图层隐藏/锁定、节点编辑、导出多格式 | 隐藏/锁定图层；贝塞尔节点未做 |
没做：多人协作/原型/主组件变体/容器式 Auto Layout/贝塞尔布尔/图片元素
（大工程或需字体/图像引擎）；不学云锁定/按席位收费/广告。代码全自写，
未复制 Penpot(MPL)/Excalidraw(MIT)/tldraw 等任何代码素材。

---
# v1.3.0 调研（2026-12-23，browser.search 实查，只学思路不抄代码/不复制品牌文件）
搜了：awesome-design-md（VoltAgent，DESIGN.md 9 节结构：视觉主题/颜色角色/
字体/组件/布局/层级/Do's&Don'ts/响应式/Agent提示，源自 Google Stitch）、
OpenUI（wandb/openui，Apache-2.0，自然语言描述→实时生成 UI→导出
React/Svelte）、taste-skill（Leonxlnx，MIT，艺术指导+浏览器自检反 AI 味）、
hallmark（Nutlope，MIT，audit/redesign/study 三动词、Floor/Reflex/Finish
三层门禁、对比度等硬底线、eyebrow/紫蓝渐变等 AI 味检测）。
| 对象 | 抽的优点 | 落地 |
|---|---|---|
| awesome-design-md/Stitch | 一个 Markdown 装整套设计系统，颜色带角色 | DESIGN.md 解析器（表格/列表/CSS变量）+令牌一键应用+画布导出 9 节 |
| OpenUI | 描述→即时生成组件 | 本地规则版组件变体矩阵 60 种一键生成（无大模型） |
| taste-skill | 反通用 AI 页、交付前自检 | 评审检查项（eyebrow/种类收敛）进 audit |
| hallmark | audit 只报告不改稿、对比度硬底线、三层门禁 | audit 评分+error/warn/info 分级、WCAG 真计算 |
没做及理由：自然语言生成任意 UI（需大模型/API，违离线纯标准库定位，变体矩阵
替代）；复制 134 份品牌 DESIGN.md（品牌资产/不偷，预设全部原创）；浏览器渲染
评审（tkinter 画布无 DOM，改几何/颜色可计算检查）；主组件实例联动（仍未做）。
许可证：思路借鉴，代码与预设全部自写，未复制上述项目代码/文档/品牌色板。

## 本轮 2026-12-23 晚（助手五）
搜：Figma(Auto Layout/约束/变量/变体)、Penpot(Flex/Grid/令牌,MPL)、Excalidraw(白板)、tldraw、Lunacy、Pixso、Onlook、Graphite/Inkscape、GitHub figcraft/open-pencil/design-forge(Auto Layout→flexbox映射/Hug-Fill-Fixed/约束)。
抽优点落地（自写）：autolayout引擎 row/col+gap+padding+justify(space-between/around)+align(stretch)+wrap+hug/fill、约束缩放(left/right/center/stretch/scale)、等价CSS导出；CLI autolayout。
不学：协作云/付费席位。短板：非容器嵌套树，排的是选中/可见元素平铺。

---
# v1.4.0 调研（2026-12-23 晚轮，browser.search 多轮实查，只学思路不抄代码）
搜了：Figma（Auto Layout 向 CSS 靠拢、frame、Variables）、Penpot 2.20
（GitHub penpot/penpot、Flex/Grid 布局指南、board 容器、令牌 API）、
Excalidraw（GitHub excalidraw/excalidraw：arrow binding 跟随形状、elbow
肘形箭头、frames 单独导出、菱形流程图）、tldraw（GitHub tldraw/tldraw
bindings 文档：归一化锚点、删目标解绑、复制时绑定随复制、多页/frame）、
Canva（平台尺寸预设模板、frame 导出）、Sketch 2026.4 Ghent（component
variants、sections 超级画板、selection colors、Copy CSS inspect）、
Lunacy/Graphite/Inkscape/OpenPencil 横评（CSS/SVG 代码导出、布尔/贝塞尔、
本地优先）。助手五同轮另搜 Pixso/Onlook/figcraft 等并落地 autolayout 引擎。
| 对象 | 抽的优点 | 落地 |
|---|---|---|
| Excalidraw/tldraw | 箭头绑定归一化锚点、移动跟随、肘形正交路由、删目标不跳走、复制绑定重映射 | bind_start/bind_end+sync_bindings 全操作钩子、connect 一键连接、elbow_points，SVG/PNG/GUI 同步 |
| Figma/Penpot/Sketch/Canva | frame/board 容器、设备/平台尺寸预设、单画板导出、拖动画板带内容 | frame 元素+9 种预设（手机/平板/桌面/幻灯片/方形/竖屏/横幅/A4）、置底不盖内容、单板 SVG/PNG 裁剪导出 |
| Penpot Flex/Figma Auto Layout/Sketch Stacks | 顺序排布、换行、交叉轴对齐、主轴分布、padding | 文档内 flex_layout（带绑定同步，GUI/CLI flex）；与助手五 autolayout 引擎（hug/fill/stretch/约束）互补并存 |
| Penpot Inspect/Lunacy/Sketch | Copy CSS、selection colors | export_css（令牌 :root 变量+元素定位类）、color_usage，CLI css/list、info 带画板/绑定/颜色 |
| Excalidraw/tldraw geo | 菱形流程图形状 | diamond 元素（SVG polygon/PNG 填充/GUI 工具/CSS clip-path） |
没做及理由：多人协作/原型/主组件实例联动（大工程）；贝塞尔节点/布尔运算/
图片元素（需路径与图像引擎，留后续）；多页文档（画板已覆盖单文件多屏，
多页会动全部持久化结构）；AI 生成（违离线纯标准库）。不学云锁定/按席位
收费/广告会员。代码全自写，未复制上述项目代码/素材/模板。
