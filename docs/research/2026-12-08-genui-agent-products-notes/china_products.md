# 国内厂商 Agent 产品的生成式界面（Generative UI）能力——研究笔记（截至 2026-12-08）

> 阅读前须知（核实程度）：
> - 本环境的网络策略只允许搜索，绝大多数网页无法直接打开（x.ant.design、www.qbitai.com、ifanr.com 三个站点尝试抓取均解析失败，之后按要求不再逐站尝试）。因此**除标注「[已核实]」的条目外，其余条目全部依据搜索结果摘要，未对原始页面核实**（not verified against the primary page）。
> - 「[已核实]」只有一类：通过 npm 包注册表直接下载并阅读的包内文档与版本元数据（`@ant-design/x-card`、`@ant-design/x-skill`、`@antv/gpt-vis`、`@antv/mcp-server-chart`、`@larksuite/cli`、`dingtalk-workspace-cli`、`@agenui/react` 的版本与发布日期）。
> - 搜索摘要有时没有指明某句话出自哪个链接；这类条目写明「来源页未能逐一对应」，并列出候选链接。
> - 日期早于 2026 年的信息都标了年份，使用时请当作背景而非现状。

## 一、界面是怎么来的：模型生成代码、声明式卡片/组件协议，还是开发者预置模板由模型填参数？

### Takeaway
国内产品同时存在三条路线，并且常在同一家公司内并存：(a) 面向个人/办公的通用 Agent（扣子空间、豆包 AI 编程/豆包工作、Kimi 网站、Manus、秒哒、灵光闪应用）几乎都是**模型生成代码（HTML/全栈应用）再托管或沙箱预览**；(b) IM/协同平台（飞书卡片、钉钉 AI 卡片、企业微信模板卡片、扣子卡片）是**开发者预置卡片模板 + 变量，由模型或工作流填参数**；(c) 2026 年新出现的一批**声明式组件协议实现**——蚂蚁 Ant Design X 的 `x-card`（A2UI v0.8/v0.9）、高德与千问 C 端团队的 AGenUI（A2UI，三端原生）、字节 Lynx 的 A2UI 渲染器、腾讯云 ADP 的 Widget（模型输出 JSON 结构由平台渲染）与 MCP Apps（HTML 资源放隔离 iframe）。与「固定声明式组件目录 + 按引用绑定数据」最接近的是 (c)，但 (c) 多数仍处于框架/SDK 或演示阶段，尚未见到在大型消费级产品中全面落地的公开证据。

### Cited Findings

**蚂蚁集团开源（Ant Design X / AntV）**
- [已核实] `@ant-design/x-card` 是「基于 A2UI 协议的动态卡片渲染组件，让 AI Agent 能够通过结构化的 JSON 消息流，动态构建和渲染交互式界面」；同时支持 A2UI v0.8（标为「已弃用，仅用于兼容」）与 v0.9（「推荐使用」），按消息里有没有 `version` 字段自动判别 — 包内文档 `skills-zh/x-card/reference/INTRODUCTION.md`，[npm: @ant-design/x-skill 2.10.0](https://www.npmjs.com/package/@ant-design/x-skill)；官网对应页 [x.ant.design/x-cards/introduce-cn](https://x.ant.design/x-cards/introduce-cn)（官网页未能打开）
- [已核实] `@ant-design/x-card` 首个 npm 版本是 2.5.0（2026-03-31），之后 2.6.0（04-17）、2.7.0（04-30）、2.8.0（06-08）、2.9.0（07-28）、2.10.0（2026-10-29，当前 latest）— [npm: @ant-design/x-card](https://www.npmjs.com/package/@ant-design/x-card)
- [已核实] x-card 实现的核心命令是 `createSurface` / `updateComponents` / `updateDataModel` / `deleteSurface`；组件采用邻接表（扁平列表，按 id 引用子节点）；Catalog 是一份 JSON Schema，定义 Agent 在某个 Surface 上可用的组件类型，Card 按 Catalog 校验收到的组件属性；自定义 Catalog 用 `registerCatalog()` 本地注册（`local://` URI），远程 Catalog 以 URL 作为 `catalogId` 由 Box 自动获取并缓存，文档提示远程加载「存在延迟和网络依赖」 — 包内 `INTRODUCTION.md`、`CATALOG.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] x-card 文档自己对比了两条路线：A2UI「仅使用预定义组件目录（Catalog），无代码执行风险」，而 AI 生成 HTML「可能包含恶意脚本，存在注入风险」「需等待完整响应」「每个 HTML 界面需单独调试」 — 包内 `INTRODUCTION.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] `@ant-design/x` 版本线：1.0.0（2024-11-22）、2.0.0（2025-11-22）、2.10.0（2026-10-29） — [npm: @ant-design/x](https://www.npmjs.com/package/@ant-design/x)
- Ant Design X 2.0 依赖升级到 Ant Design V6，改为 monorepo，拆分为 `@ant-design/x`、`@ant-design/x-markdown`、`@ant-design/x-sdk`；SDK 层提供 `useXChat`、Chat Provider，内置 OpenAI、DeepSeek 等 Provider — [OSCHINA：Ant Design X V2 发布](https://www.oschina.net/comment/news/387069)
- [已核实] `@antv/gpt-vis` 自述为「面向 AI Agent 和应用的开源可视化库。用 JSON 或 Syntax 渲染图表」；1.0.0 于 2026-04-29 发布（0.1.0 为 2024-11-14），当前 1.4.1（2026-11-27）；框架无关（原生 JS / React / Vue / Angular）；提供「类 Markdown 语法」（`vis line` + `data` 列表）供 LLM 直接生成；26 种图表；流式渲染（把累计输出反复传给 `render()`）；对不完整、格式异常的数据容错；基于 G2、G6、T8 — 包内 `README.zh-CN.md`，[npm: @antv/gpt-vis](https://www.npmjs.com/package/@antv/gpt-vis)、[GitHub: antvis/GPT-Vis](https://github.com/antvis/GPT-Vis)
- [已核实] `@antv/mcp-server-chart`（0.9.10，2026-09-21）是「使用 AntV 生成图表的 MCP 服务器」，每种图表一个工具（`generate_line_chart`、`generate_bar_chart`、`generate_sankey_chart`、`generate_spreadsheet` 等），返回的是**图表图片 URL**（`resultObj: string The chart image url`），不是可交互组件 — 包内 `README.md`，[npm: @antv/mcp-server-chart](https://www.npmjs.com/package/@antv/mcp-server-chart)
- 蚂蚁「灵光」App（2025-11-18 上线）的「闪应用」：一句话生成可编辑、可交互、可分享的小应用，报道称最快 30 秒；另有报道称图表、动画、小应用等组件「都由模型根据对话情境即时生成」，且闪应用可直接调用大模型等后端能力 — [华尔街见闻](https://wallstreetcn.com/articles/3759594)、[爱范儿](https://www.ifanr.com/1644854)、[36氪](https://www.36kr.com/p/3566906740931716)（均为 2025-11 的报道）

**千问 App / 阿里云百炼 / 高德**
- AGenUI：高德与千问 C 端应用团队于 2026 年 5 月开源，定位「首个覆盖 iOS、安卓、鸿蒙三端的原生 A2UI 框架」；云侧由 Agent Skill 生成 A2UI JSON，端侧用跨平台 C++ Core 做协议解析、状态管理、布局计算后渲染为原生组件；内置 22 个基础组件、45 项 CSS 属性，Theme 系统用 Design Token 统一样式；流式架构，组件到达即挂载 — [量子位 2026-05](https://www.qbitai.com/2026/05/416864.html)
- [已核实] AGenUI 的 npm 包 `@agenui/react`（「React renderer for A2UI」）当前版本 0.9.0-beta.40（2026-09-03），`agenui-studio` 0.1.5（2026-07-29，「Local A2UI protocol generation studio」），许可证 Apache-2.0，仓库 [github.com/AGenUI/AGenUI](https://github.com/AGenUI/AGenUI) — [npm: @agenui/react](https://www.npmjs.com/package/@agenui/react)
- 千问 App 点外卖流程（媒体实测，2026 年初）：发出「帮我点一份咖啡」后，千问先声明使用淘宝闪购服务并二次确认地址，再推荐附近店铺，用户筛选下单，支付通过支付宝完成，全程不跳转其他 App — [财联社](https://www.cls.cn/detail/2258421)、[界面新闻](https://m.jiemian.com/article/13889938.html)
- 2026-01-15 千问 App 发布会：宣布全面接入淘宝、支付宝、淘宝闪购、飞猪、高德等阿里生态业务，上线超 400 项「AI 办事」功能；「任务助理」在 App 和 Web 端定向邀测，覆盖应用开发、Office 办公、咨询调研、生活办事（来源页未能逐一对应） — [澎湃新闻](https://m.thepaper.cn/newsDetail_forward_32393627)、[凤凰网财经](https://finance.ifeng.com/c/8pvmuEGgArs)、[人人都是产品经理](https://www.woshipm.com/ai/6326538.html)
- 百炼：智能体与工作流可发布为「组件」供其他智能体调用（指能力复用，不是界面组件） — [阿里云开发者社区](https://developer.aliyun.com/article/1664913)
- 百炼渠道限制：分享渠道（魔笔、钉钉、微信、组件、音视频实时互动）均为 Agent 1.0 智能体应用的功能，Agent 2.0 智能体应用仅支持 API 调用 — [阿里云帮助中心：分享应用](https://help.aliyun.com/zh/model-studio/share-an-application)
- 百炼把问数能力（析言 GBI）接入钉钉时，是用钉钉的卡片承载结果 — [阿里云帮助中心：钉钉客户端（卡片）中集成析言 GBI 问答功能](https://help.aliyun.com/zh/model-studio/dingtalk-card-integrates-xiyan-gbi-question-and-answer-function)

**豆包 / 扣子（字节跳动）**
- 豆包 AI 编程（2025 年 3 月）：支持 HTML 代码实时预览和交互、Python 代码直接运行、报错一键修复 — [IT之家 2025-03](https://www.ithome.com/0/839/142.htm)
- 豆包 AI 编程的可视化编辑（2025 年报道）：生成页面后可在画布上点选元素，拖拽位置、改尺寸/字体/配色，背后实时生成标准前端代码 — [AIbase](https://news.aibase.com/zh/news/22311)
- 豆包工作（2026-08-25 上线）：独立桌面客户端与新品牌，把豆包原有「工作任务」功能独立出来；文档、表格、PPT、网页、应用、多模态生成、电脑操作都在范围内；「网页可以直接带数据库，生成完就是一个上线可用的服务」；提供本地电脑和云电脑两种运行方式 — [爱范儿实测](https://ifanr.com/1676539)、[飞书官网文章](https://www.feishu.cn/content/article/7677519271848610746)
- 扣子空间网页生成（2025 年）：在 coze.cn 点「网页」标签，输入需求即生成网页并实时预览；2025-09 时扣子空间已覆盖 AI 写作、PPT、设计、Excel、网页、播客 — [AI工具集教程 2025-07](https://ai-bot.cn/ai-tutorials-2025072401/)、[36氪 2025-09](https://www.36kr.com/p/3457962457470345)
- 扣子 2.0（2026-01-19）：整合 Agent Skill、Agent Plan、Agent Coding、Agent Office；扣子开发平台升级为「扣子编程」，定位云端 Vibe Coding 开发平台，支持构建智能体、工作流、网站、移动应用并一键部署 — [IT之家](https://www.ithome.com/0/914/507.htm)、[科技日报](https://www.stdaily.com/web/gdxw/2026-01/19/content_463739.html)
- 扣子「卡片」（开发平台功能，2024 年教程）：由布局组件和基础组件构成，本质是让输出格式更好看；属于**开发者预置模板 + 变量绑定**；当时消息卡片只在豆包客户端、飞书客户端生效，只有工作流和插件能添加卡片 — [掘金 2024](https://juejin.cn/post/7382511904683966490)、[掘金：Coze 消息卡片详解](https://juejin.cn/post/7564242167972659234)
- 字节 Lynx 于 2026-06-08 发布 A2UI 渲染器（`@lynx-js/genui/a2ui`），从 A2UI 0.9 起支持，默认组件库基于 lynx-ui（按钮、列表、对话框等），在后台线程解析协议消息、主线程提交 UI 更新 — [Lynx 官方博客](https://lynxjs.org/blog/lynx-a2ui)

**飞书**
- Aily 发出的飞书卡片可包含输入框、下拉框、按钮等交互组件，用户操作后可触发 Aily 技能；官方把它拆成两类技能配合：一类接收自然语言并发送卡片，另一类响应卡片交互 — [飞书官网：通过飞书卡片消息调用 Aily 技能](https://www.feishu.cn/content/zsw2fhky)
- 飞书卡片 JSON 2.0 需显式声明版本号「2.0」；按钮可直接放进 `elements`，也可嵌套在分栏、表单容器、折叠面板、循环容器、交互容器中；2.0 不再支持旧版 `action` 交互模块 — [飞书开放平台：按钮组件（JSON 2.0）](https://open.feishu.cn/document/uAjLw4CM/ukzMukzMukzM/feishu-cards/card-json-v2-components/interactive-components/button.md)
- 飞书卡片搭建工具支持为卡片配置变量（模板 + 变量的用法） — [飞书开放平台：配置卡片变量](https://open.feishu.cn/document/feishu-cards/feishu-card-cardkit/configure-card-variables.md)
- 飞书多维表格「AI 页面搭建」：从数据表一键生成网页（企业官网、活动落地页、门店自检页等），页面内容由数据表驱动 — [飞书官网文章](https://www.feishu.cn/content/article/7681634169878334426)
- 飞书多维表格「AI 智能搭建助手」（2025-12 文章）：输入指令后由 AI 创建多张数据表、调整字段、添加记录，举例 CRM、项目管理、门店管理等 — [飞书官网文章](https://www.feishu.cn/content/article/7588081416752106693)
- 飞书妙搭：官方称可根据业务需求输出原型并开发系统，结合平台基础服务实现数据存储、功能操作和权限管控（来源页未能逐一对应） — [飞书官网文章](https://www.feishu.cn/content/article/7597741503372512473)

**钉钉**
- 钉钉流式回复依赖「AI 卡片」：在「开发工具 > 卡片搭建」新建卡片，类型选 AI 卡片，保存并发布后拿到 TemplateId；需开通互动卡片实例写权限（`Card.Instance.Write`）与 AI 卡片流式更新权限（`Card.Streaming.Write`），机器人用 Stream 模式收消息 — [阿里云帮助中心：AgentTeams 钉钉渠道配置指南](https://help.aliyun.com/zh/document_detail/3042538.html)、[CSDN：OpenClaw 接入钉钉机器人](https://damodev.csdn.net/69a2921a54b52172bc5e1825.html)
- 钉钉 AI 表格助理（2025-09-23 上线）：用自然语言描述需求，自动生成表格、自动化工作流和数据仪表盘，搭建过程中可设定公式并生成图表 — [快科技 2025-09](https://news.mydrivers.com/1/1076/1076328.htm)
- 钉钉 2025-12-23 发布 AI 钉钉 1.1「木兰」与 Agent OS（钉钉 ONE、DingTalk Real、AI 搜问、悟空 Agent、DEAP 平台），同时升级 AI 表格 — [阿里云开发者社区](https://developer.aliyun.com/article/1696769)
- 悟空（2026-03-17 发布，邀测）：企业级 AI 原生工作平台，可原生调用钉钉审批、日程、通讯录等；钉钉为此重写底层并全面 CLI 化，让智能体直接调用钉钉能力而不是模拟点击界面 — [腾讯新闻](https://news.qq.com/rain/a/20260317A04DDF00)、[IT之家](https://www.ithome.com/0/929/762.htm)、[人人都是产品经理评测](https://www.woshipm.com/ai/6359136.html)

**腾讯**
- 腾讯云智能体开发平台（ADP）Widget：「一种可以嵌入应用对话窗口页面中的交互式自定义展示卡片」，不是完整页面；创建方式四种：官方模板、代码、自然语言生成、导入 Widget 文件；内置澄清、信息收集、数据展示类组件，通过属性（Props）设置样式与行为 — [腾讯云文档：Widget 概述](https://www.tencentcloud.com/zh/document/product/1254/77384)、[腾讯云文档（国内站）](https://cloud.tencent.com/document/product/1759/126973)
- 2026 年 1 月媒体报道：腾讯云 ADP「国内首发 AI 原生 Widget」，模型输出结构化描述（JSON Schema），平台渲染为表单、按钮等组件，并把交互结果回传智能体；兼容 OpenAI 生态的 Widget 接入规范；已在 ADP 和腾讯元器上线，计划扩展到 QQ 浏览器等 — [量子位 2026-01](https://www.qbitai.com/2026/01/370069.html)（媒体转述）
- 腾讯云有 MCP Apps 接入指南：交互界面是一份以 MCP Resource 暴露的 HTML，URI 建议 `ui://` 前缀，MIME 为 `text/html;profile=mcp-app`；tool 定义里用 `_meta.ui.resourceUri` 关联界面；界面运行在隔离 iframe，CSP 由资源的 `resource_meta.ui.csp` 生成；对话端遵循官方 ext-apps 协议（specification 2026-01-26） — [腾讯云文档：MCP Apps 接入指南](https://cloud.tencent.com/document/product/1759/139882)
- 企业微信智能机器人：支持流式消息回复、模板卡片消息、流式 + 卡片组合回复和更新模板卡片（文档最后更新 2025-10-13）；API 模式机器人文档（最后更新 2026-03-13）列出智能表格工具（新建文档/智能表格、子表、字段与记录的增删改查） — [企业微信开发者中心 101031](https://developer.work.weixin.qq.com/document/path/101031)、[企业微信开发者中心 101468](https://developer.work.weixin.qq.com/document/path/101468)
- 元宝（2026 年）：7 月起搜索政务民生问题会给出对应微信小程序快捷链接；7-15 与京东 AI Agent 打通小程序生态，回答里匹配商品卡片，点击跳转京东购物小程序；10 月推出技能市场 — [东方财富 2026-07-01](https://finance.eastmoney.com/a/202607013790342994.html)、[东方财富 2026-07-15](https://finance.eastmoney.com/a/202607153807340231.html)

**百度**
- 秒哒 3.0（2026 年 5 月，百度 Create 大会）：推出秒哒 App，在 Web 应用、小程序之外支持用自然语言生成原生 App；3.5（2026 年 7 月，WAIC）新增 SEO Agent、iOS App 一键打包、多应用共享后端、一句话生成 Skill、数据库多环境隔离、后端资源分级 — [扬子晚报网 2026-05](https://www.yzwb.net/news/kj/202605/t20260513_352444.html)、[同花顺 2026-07-21](https://stock.10jqka.com.cn/20260721/c678318972.shtml)
- 秒哒架构（测评文章说法）：基于文心大模型，需求模型、代码模型、UI 模型协同 — [人人都是产品经理](https://www.woshipm.com/operate/6362785.html)
- 百度搜索的生成式 UI 项目 CosUI：百度在 W3C 2026-09 深圳活动的演讲材料提到，CosUI 2025 年开源，路径从标准 Markdown 到自定义 DSL、再到结构化交互 — [W3C 演讲 PDF](https://www.w3.org/2026/09/web-ai-ccf-shenzhen/gao-applying-generative-UI-in-search_en.pdf)

**Kimi / 智谱 / Manus**
- Kimi 网站（Kimi Websites）：Kimi Agent 的全栈建站功能，基于 K2.6 模型，从文字、设计图、截图或录屏生成网站并部署上线（Vibe Coding）；Kimi Agent 可调用 20 多种工具 — [Kimi 帮助中心：网站功能介绍](https://www.kimi.com/zh-cn/help/websites/websites-overview)、[Kimi Agent 介绍](https://www.kimi.com/zh-cn/help/agent/agent-overview)
- 智谱 AutoGLM 沉思（2025 年 3 月发布）：能自主浏览和操作网页，完成从检索、分析到生成报告的流程 — [界面新闻 2025](https://m.jiemian.com/article/12545477.html)、[阿里云开发者社区转载 2025](https://developer.aliyun.com/article/1659563)
- Manus（官网页眉显示「现已成为 Meta 的一部分」）：数据可视化/仪表盘以**生成的网页或 Web 应用**交付；网站生成器覆盖研究、生成、预览、部署，可生成前端、后端、数据库和托管配置，支持用户登录与第三方 API 集成 — [Manus：AI 仪表盘生成器](https://manus.im/zh-cn/tools/ai-dashboard-builder)、[Manus：AI 网站生成器](https://manus.im/zh-cn/tools/ai-website-generator)（厂商自述）

### Inferences
- 路线归类（据上述发现推断）：
  - 模型生成代码：豆包 AI 编程、豆包工作、扣子空间网页、扣子编程、Kimi 网站、Manus、秒哒、灵光闪应用、飞书多维表格 AI 页面搭建/妙搭。
  - 预置模板填参数：扣子卡片、飞书卡片（搭建工具 + 变量）、钉钉 AI 卡片（TemplateId）、企业微信模板卡片、腾讯 ADP Widget 的「模板/代码/导入」三种创建方式。
  - 声明式协议（模型按组件目录输出 JSON）：Ant Design X x-card、AGenUI、Lynx A2UI 渲染器、腾讯 ADP Widget 的「自然语言生成」方式。
  - HTML 资源 + 隔离 iframe：腾讯云 MCP Apps 接入。
- 与「固定声明式组件目录、数据按引用绑定、平台算数」的内部平台相比：A2UI 系实现在「只能用目录里的组件、无代码执行」这一点上一致，但数据模型由 Agent 写入（见第二节），不是平台按结果引用计算。
- 消费级 App 里的交易卡片（千问点外卖、豆包商品卡、元宝商品卡）从报道描述看更像业务方预置的原生卡片由 Agent 选用并填充，而不是模型自由生成界面；但没有一手技术说明可以证实。

### Gaps
- 千问 App 线上「AI 办事」卡片到底是不是用 AGenUI/A2UI 渲染：量子位报道只说「已完成生成式 UI 链路的 Demo 验证，将进一步推动在真实应用中落地」，未见已上线的证据。
- 豆包 App、抖音是否在线上用了 Lynx 的 A2UI 渲染器：只查到渲染器发布，未查到产品落地报道。
- 扣子卡片在 2026 年的现状（是否仍只在豆包、飞书渠道生效；扣子 2.0 之后是否保留）：未检索到 coze.cn 官方文档，现有资料是 2024 年的第三方教程。「扣子 UI Builder」未检索到任何资料。
- 扣子空间的「探索模式 / 规划模式（先出计划，用户确认后分步执行）」出现在搜索摘要里，但未能确定出自哪个页面。
- 飞书卡片 JSON 2.0 的图表组件（chart）官方文档未检索到，只有第三方工具页提到 schema 2.0 支持 chart、table、column_set。
- 智谱清言 2026 年的网页生成/交互图表能力、文心 App 的生成式界面能力、元宝的网页/应用生成能力：均未检索到可靠来源。
- 钉钉开放平台 AI 卡片的官方接口文档（变量、回调字段）未检索到，仅有阿里云帮助文档和第三方教程的间接描述。

## 二、数据怎么进入界面，数值由谁计算？

### Takeaway
多数产品里**数值是模型（或模型写的代码）算出来、连同界面一起产出的**：生成网页类产品把数据写进代码或由沙箱脚本处理；A2UI 类协议把数据放进 Agent 下发的「数据模型」，文档甚至建议 Agent 端先把显示值格式化好；卡片模板类则由工作流/插件的输出变量填充。明确声明「统计值由 SDK/平台计算」的只有 GPT-Vis 的分析标注（均值、极值、排名等），以及多维表格/AI 表格这类仪表盘（数值由表格引擎从底表聚合）。没有检索到哪一家公开宣称「模型只给结果引用和字段名、数字一律由平台计算」这样的整体约束。

### Cited Findings
- [已核实] A2UI / x-card：每个 Surface 有独立 JSON 数据模型；组件属性可以是字面值或 `{ path: "/json/pointer" }` 绑定（RFC 6901）；列表用 `template` + `dataBinding` 遍历数组；数据由 Agent 通过 `updateDataModel` 下发，更新数据即可触发重渲染而不必重发组件定义 — 包内 `INTRODUCTION.md`、`DATA_BINDING.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] x-card 文档的「性能优化建议」明确写「预计算显示值：Agent 端格式化数据（货币、日期等）」，示例为 Agent 发送 `price: '$19.99'` 而非 `19.99` — 包内 `INTRODUCTION.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] GPT-Vis：图表数据以 JSON `data` 数组或 Syntax 文本内联给出（由调用方/模型提供数据行）；但「28 种分析能力」里的统计参考「由 SDK 计算」——示例写明「均值为 110.5 万元……统计参考由 SDK 计算，目标值由配置提供」 — 包内 `README.zh-CN.md`，[npm: @antv/gpt-vis](https://www.npmjs.com/package/@antv/gpt-vis)
- [已核实] `@antv/mcp-server-chart`：参数形如 `{ "type": "line", "data": [{ "time": "2025-05", "value": 512 }, …] }`，由模型在工具参数里给出数据行；默认把请求发到 `https://antv-studio.alipay.com/api/gpt-vis` 渲染成图片；可用 `VIS_REQUEST_SERVER` 指向自建的 GPT-Vis-SSR 服务；私有部署「目前不支持地理可视化」的三个工具（`geographic-district-map`、`geographic-path-map`、`geographic-pin-map`） — 包内 `README.md`，[npm: @antv/mcp-server-chart](https://www.npmjs.com/package/@antv/mcp-server-chart)
- 扣子卡片：在变量面板建变量（列表场景用数组类型并打开「循环渲染」），在工作流里用「绑定卡片数据」把卡片变量与工作流结束节点的输出变量逐一匹配；文本占位符为 `${变量}` 形式；卡片不能单独使用，需配合插件或工作流等数据来源 — [掘金 2024 教程](https://juejin.cn/post/7382511904683966490)、[CSDN 博客](https://blog.csdn.net/hongkid/article/details/141157534)
- 飞书多维表格仪表盘：新版仪表盘提供指标卡、排行榜、面积图、雷达图等组件；多维表格已支持 20 万行，文中称 12 月试点 100 万行（文章年份未确认） — [飞书官网：五大多维表格新模块](https://www.feishu.cn/content/five-new-multidimensional-table-modules-feishu)
- 飞书 aily 任务模式：可基于用户数据生成可视化图表并输出数据洞察，也能把数据沉淀到多维表格 — [飞书官网：aily 任务模式](https://www.feishu.cn/content/article/7585126677299137754)
- 飞书低代码平台页面展示/修改多维表格数据：需先配置数据请求，再配置触发事件，页面初始化时才加载数据 — [飞书低代码平台文档](https://www.feishu.cn/content/137710114294)
- 钉钉 AI 表格：导入原始数据后可自动清洗、分组、统计并给出趋势对比可视化（运营类文章说法）；报道称 AI 表格突破「1000 万热行」 — [人人都是产品经理](https://www.woshipm.com/ai/6280992.html)、[阿里云开发者社区](https://developer.aliyun.com/article/1688231)
- Manus：处理电子表格、粘贴的表格和结构化业务导出文件（XLSX、CSV、DOC、PDF），生成含图表和结论的网页或报告 — [Manus：数据可视化生成器](https://manus.im/zh-cn/tools/data-visualisation-generator)、[Manus：AI 图表生成器](https://manus.im/zh-tw/tools/ai-chart-generator)
- Kimi：表格产品覆盖 Excel/CSV 数据分析与可视化；深度研究的一个示例用 plotly 画图 — [Kimi Agent 介绍](https://www.kimi.com/zh-cn/help/agent/agent-overview)
- Kimi 全栈网站的数据放在平台分配的云数据库里，导出的代码不含这些数据 — [Kimi：为什么无法正常运行](https://www.kimi.com/zh-sg/help/websites/websites-why-not-working)
- AGenUI：云侧 Agent Skill 生成 A2UI JSON（含数据），端侧支持差分更新与异步渲染 — [量子位 2026-05](https://www.qbitai.com/2026/05/416864.html)
- 豆包电商卡片：商品详情、交易和售后由抖音电商承接，用户需绑定抖音账号（即卡片数据来自业务系统而非模型） — [36氪](https://www.36kr.com/p/3716767452705541)、[界面新闻](https://m.jiemian.com/article/14095631.html)（来源页未能逐一对应）

### Inferences
- 在 A2UI 模式下，数值的可信度取决于 Agent 后端怎么生成数据模型：协议本身不区分「模型写的数字」和「工具返回的数字」；要做到「数字只来自工具结果」需要在 Agent 侧另加约束。
- 生成代码类产品（Manus、Kimi、扣子空间、豆包工作）里，图表数字通常经过「沙箱里跑数据处理脚本 → 写进页面」，可复算但不受平台统一口径约束；检索到的资料没有任何一家说明如何保证页面数字与源数据一致。
- 多维表格/AI 表格的仪表盘是国内产品里最接近「数字由平台从数据源算出」的形态：AI 负责搭表和配图表，聚合由表格引擎完成。但这要求数据先落进表格。
- mcp-server-chart 默认把数据发到蚂蚁托管的渲染服务，企业场景需要自建渲染服务，且自建时没有地图类图表——对含地图的业务视图是实际限制。

### Gaps
- 腾讯 ADP Widget 的数据绑定语法（Widget 模板里变量如何绑定工具/工作流输出）：概述页只说通过 Props 配置，未查到细节页。
- 钉钉 AI 卡片、企业微信模板卡片的变量与数据填充细节：未检索到官方字段说明。
- 各家「问数」类产品（百炼析言 GBI、钉钉 AI 表格问答、飞书多维表格问答）图表数值是 SQL/引擎计算还是模型生成：未检索到明确说明。
- 飞书卡片图表组件的数据是内联在卡片 JSON 中还是可引用数据源：未检索到官方文档（笔者既有印象是内联 VChart 规范，但没有来源可引，勿当事实使用）。

## 三、界面内能做哪些交互，交互如何回到 Agent；写操作如何让用户确认？

### Takeaway
交互回传的机制分三种：协议级动作事件（A2UI 的 action / 腾讯 Widget 的交互回传）、平台卡片回调（飞书卡片回调触发 Aily 技能、钉钉/企微卡片回调）、以及生成的网页自成一体（交互不回到 Agent，改动靠回到对话里再提需求）。写操作确认方面，公开资料里看到的是**分散的、按场景的做法**：消费级交易靠支付环节兜底（千问：声明服务方 + 确认地址 + 支付宝 AI 付），办公 CLI 靠 `--dry-run` 预览与确认提示（钉钉 dws、飞书 CLI），飞书把「高风险操作二次确认」写在中期路线图里。没有检索到哪一家公开描述「预览 → 用户确认 → 提交」并由网关签发一次性确认令牌这种统一的两段式写入协议。

### Cited Findings
- [已核实] A2UI / x-card 的动作回传：组件上定义 `action.event`（`name` + `context`，context 可用 `{ path }` 引用数据模型），用户点击后客户端把 `{ name, surfaceId, context }` 交给 `onAction`，`{ path }` 被解析成实际值；之后 Agent 可发 `updateComponents`/`updateDataModel` 更新界面、`deleteSurface` 关闭界面或新建 Surface — 包内 `ACTIONS.md`、`INTRODUCTION.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] x-card 的输入组件（TextField、CheckBox、ChoicePicker、Slider）与数据模型双向绑定，但「数据同步到服务端只在用户主动触发（点击按钮）时发生，不会在每次按键时触发」 — 包内 `DATA_BINDING.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] x-card 文档的示例流程（餐厅预订）中，「确认」只是一个普通按钮动作（`userAction { name: "confirm" }`），协议层没有区分读写或内建确认/令牌机制 — 包内 `INTRODUCTION.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- 飞书 Aily：卡片里的输入框、下拉框、按钮被操作后触发另一类「响应卡片交互」的技能 — [飞书官网](https://www.feishu.cn/content/zsw2fhky)
- 飞书卡片回调时限：用户交互后可在 3 秒内立即更新卡片，或在 30 分钟内延时更新；已发送卡片只能在 14 天内更新，单条消息更新频控 5 QPS，不支持更新批量发送的消息或仅特定人可见的卡片 — [飞书开放平台：延时更新消息卡片](https://open.larkoffice.com/document/ukTMukTMukTM/uMDO1YjLzgTN24yM4UjN.md)、[飞书开放平台：更新已发送的消息卡片](https://open.larkoffice.com/document/server-docs/im-v1/message-card/patch.md)
- 飞书 CLI 官方安全说明的分阶段路线图：短期让 AI 操作可识别（API 调用带 agent 身份标识，审计日志区分人工与 AI）；中期推出面向 Agent 的精细化权限集合（AI Scope），并「对删除、对外发送、审批提交等高风险操作加入用户二次确认」，管理员可一键开关 AI 操作权限 — [飞书官网：飞书 CLI 能力与安全说明](https://www.feishu.cn/content/article/7641519075810069471)（属于计划，未见已全面上线的证据）
- [已核实] 飞书 CLI（`@larksuite/cli`，首版 2026-03-27，当前 v1.0.100，2026-11-10）README：快捷命令「内置智能默认值、表格输出和 dry-run 预览」；「对可能产生副作用的命令，建议先用 --dry-run 预览请求」；README 明示「AI Agent 将以您的用户身份在授权范围内执行操作，可能导致敏感数据泄露、越权操作等高风险后果」，并建议把对接的机器人只当私人助手用、不要拉进群 — 包内 `README.zh.md`，[npm: @larksuite/cli](https://www.npmjs.com/package/@larksuite/cli)
- [已核实] 飞书 CLI 的 CHANGELOG 出现风险分级相关条目：「base: classify +form-submit as high-risk-write (#1969)」「drive: Strengthen lark-drive high-risk write operations and read-only recognition boundaries (#1801)」「mail: Add data integrity and write-confirmation rules (#749)」「calendar: confirm scope before editing recurring events (#2119)」 — 包内 `CHANGELOG.md`，[npm: @larksuite/cli](https://www.npmjs.com/package/@larksuite/cli)
- 钉钉 dws（DingTalk Workspace CLI，Apache-2.0，面向人和 AI 智能体）：人类用户可用 `--dry-run` 预览请求；文档建议智能体调用时用 `--yes` 跳过确认提示并先用 `--dry-run` 预览；访问企业数据需企业管理员授权；项目处于共创阶段 — [pkg.go.dev: dingtalk-workspace-cli](https://pkg.go.dev/github.com/DingTalk-Real-AI/dingtalk-workspace-cli)
- [已核实] `dingtalk-workspace-cli` npm 包创建于 2026-04-01，当前 1.0.71（2026-12-03），许可证 Apache-2.0，仓库 DingTalk-Real-AI/dingtalk-workspace-cli — [npm: dingtalk-workspace-cli](https://www.npmjs.com/package/dingtalk-workspace-cli)
- 悟空：运行在安全沙箱；其文件系统 RealDoc 通过 CLI 提供上万条命令，宣称支持权限管理和审计管理；每操作一步自动保存快照以便回退 — [腾讯新闻](https://news.qq.com/rain/a/20260317A04DDF00)、[钛媒体](https://www.tmtpost.com/7922228.html)（来源页未能逐一对应）
- 千问 App 交易确认（媒体实测）：先声明使用淘宝闪购服务并二次确认地址；选定商品后出现支付和配送信息页；支付通过支付宝（「支付宝 AI 付」）完成 — [财联社](https://www.cls.cn/detail/2258421)、[界面新闻](https://m.jiemian.com/article/13889938.html)
- 豆包「一句话购物」（2026-03 底放量内测）与「帮你选」（2026-04-24 上线导航栏）：匹配抖音商品卡片，点进详情页后在豆包 App 内完成加购、支付、售后；前提是绑定抖音账号 — [36氪](https://www.36kr.com/p/3716767452705541)、[界面新闻](https://m.jiemian.com/article/15144959.html)、[36氪：豆包杀入 618](https://www.36kr.com/p/3856917116949761)（来源页未能逐一对应）
- 豆包工作：第三方产品分析认为「确认机制、权限边界、操作回放」是其信任设计的核心，飞书权限继承是差异化之一 — [人人都是产品经理：豆包工作产品分析](https://www.woshipm.com/?p=6489815)（第三方分析，非官方说明）
- 腾讯 ADP Widget：用于澄清、收集信息（下拉、单选/多选、文本框）、通过按钮或提交触发动作、以卡片展示结构化结果；媒体称平台把用户交互结果回传给智能体 — [腾讯云文档：Widget 概述](https://www.tencentcloud.com/zh/document/product/1254/77384)、[量子位 2026-01](https://www.qbitai.com/2026/01/370069.html)
- 阿里云面向 OpenClaw 提供 HITL 插件：智能体经 aliyun CLI 发起中高风险云操作时暂停并等待用户确认 — [阿里云文档（日文站页面）](https://www.alibabacloud.com/help/ja/skillsportal/aliyun-hitl-agent-security-guide)
- 元宝 × 京东：回答里的商品卡片点击后**跳转**京东购物小程序完成下单（交易不在对话内完成） — [东方财富 2026-07-15](https://finance.eastmoney.com/a/202607153807340231.html)
- Kimi 网站：修改靠回到原对话提需求，Agent 重新生成并部署，得到新链接 — [Kimi Websites 常见问题](https://www.kimi.com/zh-cn/help/websites/websites-faq)

### Inferences
- 国内办公平台 2026 年的共同趋势是「CLI 化 + 技能（Skill）」而非界面协议：飞书 CLI（2026-03 开源）、钉钉 dws（2026-04 起发布）都让 Agent 通过命令行调业务能力，确认手段是 `--dry-run` 与交互式确认提示——而文档同时教 Agent 用 `--yes` 跳过确认，说明确认并不是不可绕过的硬约束，是否确认取决于调用方（宿主 Agent）的权限策略。
- A2UI 协议不内建写操作确认：确认界面是 Agent 自己编排出来的一个 Surface，按钮动作是否真的经过用户，由宿主应用保证。
- 消费级交易场景把最终确认压在支付环节（支付宝 AI 付、抖音支付），这是业务系统自己的确认界面，不是 Agent 平台的通用机制。
- 对内部平台的含义：把「预览 → 用户确认 → 提交」做成网关层的强制机制（令牌绑定对话、回放预览参数、无确认通道的入口不放开写入）在公开资料里没有见到对等实现；飞书路线图里的「高风险操作二次确认」「AI Scope」是最接近的方向，但截至检索到的资料仍是计划。

### Gaps
- 钉钉悟空执行审批、发消息等写操作时界面上如何让用户确认：未检索到评测或官方说明。
- 千问 App「AI 办事」除外卖外的其他写操作（订票、挂号等）确认界面的设计：未检索到。
- 钉钉 AI 卡片、企业微信模板卡片回调如何回到 Agent 的官方说明：未检索到。
- 飞书「高风险操作二次确认」「AI Scope」是否已正式上线及上线日期：未检索到。
- 扣子卡片按钮点击如何回传给智能体：检索到的教程在这部分被截断。

## 四、生成结果能否保存、固定到工作台/仪表盘、分享、导出、再次编辑、数据刷新？

### Takeaway
生成网页类产品普遍支持**分享链接 + 对话内再编辑**，部分支持定时重跑刷新（Manus）和代码导出（Manus 宣称完整导出、Kimi 只能逐文件下载）；但「修改后链接会变」「数据锁在平台云数据库」是已知限制。能长期留存并自动随数据更新的，是多维表格/AI 表格仪表盘这类「数据在表里」的形态。对话内卡片（飞书、钉钉、企微）受更新时限约束，不是持久的工作台对象。A2UI 类实现的 Surface 生命周期由 Agent 控制，未见「固定到看板」的现成机制。

### Cited Findings
- Manus：可按计划重新运行任务，自动提取新数据并刷新仪表板；仪表板可作为交互式 Web 应用交付、团队共享，也可导出报告；宣称支持完整代码导出以避免平台锁定；仪表板支持按日期、渠道、区域、类别筛选；可在对话中继续修改图表和标签 — [Manus：AI 图表生成器](https://manus.im/zh-cn/tools/ai-chart-generator)、[Manus：Web 应用功能](https://manus.im/zh-cn/features/webapp)、[Manus：账单仪表板生成器](https://www.manus.im/zh-cn/playbook/billing-dashboard-generator)（均为厂商营销页自述）
- Kimi 网站：点分享可得公开链接，也可设为私密；在原对话中修改后 Agent 重新生成并部署一个**新链接**；源码只能在对话中逐个文件下载，暂不支持直接导出到 GitHub；全栈网站数据存放在平台分配的云数据库，自部署需自建数据库并迁移数据；当前仅支持 Kimi 登录 — [Kimi Websites 常见问题](https://www.kimi.com/zh-cn/help/websites/websites-faq)、[Kimi：为什么无法正常运行](https://www.kimi.com/zh-sg/help/websites/websites-why-not-working)
- 扣子空间网页（2025 年体验文章）：生成的网页不是正式网站，可复制链接给别人打开，但不能部署到个人公众号 — [人人都是产品经理 2025](https://www.woshipm.com/ai/6219004.html)
- 扣子编程（2026-01）：网站、移动应用一键部署 — [IT之家](https://www.ithome.com/0/914/507.htm)
- 豆包工作：成果能留在团队中复用；生成的网页带数据库、生成完即可上线使用 — [爱范儿](https://ifanr.com/1676539)
- 灵光闪应用（2025-11）：生成的应用可编辑、可交互、可分享；分析文章认为可与支付宝小程序体系衔接 — [爱范儿](https://www.ifanr.com/1644854)、[36氪](https://www.36kr.com/p/3566906740931716)
- 秒哒（2026）：3.5 版支持 iOS App 一键打包、多应用共享后端、数据库多环境隔离；9 月上线无代码应用商单平台；宣称累计服务超 3500 万用户、生成 350 万个应用 — [同花顺 2026-07-21](https://stock.10jqka.com.cn/20260721/c678318972.shtml)、[同花顺 2026-09-11](https://stock.10jqka.com.cn/20260911/c679839030.shtml)
- 飞书卡片：只能更新 14 天内发送的消息；交互后 3 秒内即时更新或 30 分钟内延时更新 — [飞书开放平台：更新已发送的消息卡片](https://open.larkoffice.com/document/server-docs/im-v1/message-card/patch.md)、[飞书开放平台：延时更新消息卡片](https://open.larkoffice.com/document/ukTMukTMukTM/uMDO1YjLzgTN24yM4UjN.md)
- 飞书 AI 流式卡片的工程做法（第三方实践）：创建卡片实体拿到 card_id，发送关联卡片，再按序号（seq）持续更新，最后做兜底更新；`streaming_mode` 配置优化客户端渲染；消息编辑次数有上限 — [CSDN 文章](https://damodev.csdn.net/697c7eb5a16c6648a98634d5.html)
- 飞书 aily 任务模式：可把数据沉淀到多维表格 — [飞书官网](https://www.feishu.cn/content/article/7585126677299137754)
- 飞书多维表格应用模式：让表格变成交互友好的业务系统 — [飞书官网](https://www.feishu.cn/content/article/7578812241772924111)
- Lark（海外版）有「AI Dashboard」介绍页：可视化、分析和优化多维表格数据 — [Lark 博客](https://www.larksuite.com/zh_cn/blog/ai-dashboard)
- 钉钉 AI 表格助理：自然语言生成表格、自动化和数据仪表盘（仪表盘留在表格内） — [快科技 2025-09](https://news.mydrivers.com/1/1076/1076328.htm)
- [已核实] x-card：Surface 由 Agent 用 `createSurface` 建、`deleteSurface` 删；文档没有提到持久化、固定或分享机制 — 包内 `INTRODUCTION.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] GPT-Vis 的 Agent Skill 示例是让助手把图表、表格、摘要「保存为可以在浏览器中打开的 report.html」，一份 ThemeSpec 可应用于所有图表 — 包内 `README.zh-CN.md`，[npm: @antv/gpt-vis](https://www.npmjs.com/package/@antv/gpt-vis)

### Inferences
- 「生成即托管」的网页是独立产物：再次编辑必须回到原对话，数据刷新要么重跑整个任务（Manus 定时任务），要么依赖页面自己连数据库；没有「视图声明 + 数据源引用」的分离，所以刷新等于重新生成。
- 内部平台如果要做「固定到工作台 + 数据刷新」，可比对象是多维表格仪表盘（数据在平台内，天然可刷新）而不是生成网页；A2UI 的「结构与数据分离」理论上支持只更新数据模型，但需要自己做持久化和刷新调度。
- 飞书卡片 14 天更新窗口意味着 IM 卡片不适合当长期看板。

### Gaps
- 钉钉 AI 卡片的更新时限、历史消息中卡片的可交互期限：未检索到。
- 扣子空间/豆包工作的产物在 2026 年的分享、导出（PDF/图片/代码）、版本管理细节：未检索到官方说明。
- 腾讯 ADP Widget 的结果是否可保存或固定：未检索到。
- 千问 App 生成结果（任务助理产出的网页/应用）的保存与分享机制：未检索到。

## 五、是否采用或对接 MCP、MCP Apps、A2UI、AG-UI 等协议；企业版对接业务系统的方式

### Takeaway
MCP 作为工具接入方式在国内已是标配（百炼 MCP 广场、扣子 MCP、腾讯云、钉钉机器人接 OpenAPI MCP Server）；界面侧协议在 2026 年明显起量：**A2UI** 有蚂蚁 x-card（2026-03 起）、阿里系 AGenUI（2026-05）、字节 Lynx 渲染器（2026-06），Google 在 2026-11-11 发布 A2UI 1.0 时点名字节跳动；**AG-UI** 被阿里云 AgentCore、AgentScope、腾讯 CloudBase 作为 Agent 与前端的通信协议支持；**MCP Apps**（2026-01-26 成为 MCP 首个官方扩展）在腾讯云智能体平台与 CodeBuddy 有接入文档。企业对接业务系统的主流方式是 MCP/OpenAPI + 平台自家 CLI 与技能，而不是界面桥接。

### Cited Findings
- MCP Apps 于 2026-01-26 作为第一个官方 MCP 扩展上线，基于 MCP-UI 与 OpenAI Apps SDK 的成果；ChatGPT、Claude、Goose、VS Code 等客户端已支持 — [MCP 官方博客 2026-01-26](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/)
- 腾讯云智能体开发平台提供 MCP Apps 接入指南（面向 MCP Server 开发者），对话端遵循 `io.modelcontextprotocol/ui`（ext-apps，specification 2026-01-26）渲染交互界面 — [腾讯云文档](https://cloud.tencent.com/document/product/1759/139882)
- 腾讯 CodeBuddy 文档有 MCP Apps 章节 — [CodeBuddy 文档](https://www.codebuddy.cn/docs/cli/mcp-apps)
- 腾讯云 ADP Widget 兼容 OpenAI 生态的 Widget 接入规范（媒体转述） — [量子位 2026-01](https://www.qbitai.com/2026/01/370069.html)
- Google 于 2026-11-11 发布 A2UI 1.0 首个稳定版：提供 Web、Android、iOS 渲染器 SDK 与 Python、TypeScript、Dart 智能体 SDK，新增双向函数调用、无障碍支持、可替换的推理格式；文中称 Atlassian、Alation、Bloomberg、ByteDance 已在基于它开发，ByteDance 于 2026 年 6 月为 Lynx 发布 A2UI 渲染器，当前支持 0.9、正在适配 1.0 — [Google Developers Blog](https://developers.googleblog.com/en/a2ui-1-0-generative-ui)、[凤凰网科技](https://tech.ifeng.com/c/8xzDp4DOjDc)
- Lynx A2UI 渲染器（2026-06-08）：`@lynx-js/genui/a2ui`，从 A2UI 0.9 起支持，将与 Google A2UI 团队适配 v1.0 候选版 — [Lynx 官方博客](https://lynxjs.org/blog/lynx-a2ui)
- [已核实] Ant Design X x-card 支持 A2UI v0.8 与 v0.9（截至 2.10.0，包内文档未提到 1.0）；数据流图中传输层写作「Transport (SSE/WebSocket/A2A)」；Catalog 协商为客户端声明 `supportedCatalogIds`、Agent 从中选择 — 包内 `INTRODUCTION.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] `@ant-design/x-skill` 2.10.0 的包内文件中检索不到「AG-UI / agui」字样 — [npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- AGenUI 基于 Google A2UI 协议，覆盖 iOS、Android、鸿蒙 — [量子位 2026-05](https://www.qbitai.com/2026/05/416864.html)
- 阿里云帮助中心 AgentCore 文档有 AG-UI 协议参考页，列出 `POST {agent_endpoint}/ag-ui/agent` 等接口、SSE 事件流和停止执行接口 — [阿里云帮助中心：AG-UI 协议参考](https://help.aliyun.com/zh/agentcore/ag-ui-protocol-reference)
- AgentScope（Java 版）提供 AG-UI 集成与 Spring Boot starter，示例使用 DashScope 模型 — [AgentScope Java 文档](https://java.agentscope.io/zh/task/agui.html)
- 腾讯 CloudBase 称其 Agents 与 AG-UI 协议完全兼容（基于 SSE），可流式传输到 Web、小程序和业务应用，并提供 `@cloudbase/agent-react-core` 对接符合 AG-UI 的智能体 — [CloudBase 文档：AG-UI Protocol](https://docs.cloudbase.net/en/ai/agent-development/protocol)、[CloudBase 文档：React 集成](https://docs.cloudbase.net/en/ai/agent-ui/react-core)
- 百炼 2026 年 7 月月报：新增 39 个 MCP 生态模板，推出「MCP 广场」；Studio 提供从可视化编排到长程自主规划的创作能力，Store 汇聚技能插件与外部服务、支持一键免密接入；月报未提 MCP Apps 或交互式 UI 渲染 — [阿里云开发者社区：百炼产品月报 2026-07](https://developer.aliyun.com/article/1752713)
- 百炼新版智能体应用（2025-12 功能动态）把知识库、MCP 统一为工具，由智能体自主规划调用 — [阿里云帮助中心](https://help.aliyun.com/zh/model-studio/single-agent-application)（来源页未能逐一对应）
- 百炼可集成 OpenAPI MCP Server；钉钉机器人也可集成 OpenAPI MCP Server — [阿里云帮助中心：在百炼中集成 OpenAPI MCP Server](https://help.aliyun.com/zh/openapi/integrate-openapi-mcp-server-in-alibaba-cloud)、[阿里云帮助中心：钉钉机器人集成 OpenAPI MCP Server](https://help.aliyun.com/zh/openapi/dingtalk-robot-integration-openapi-mcp-server)
- 飞书 CLI（`@larksuite/cli`）2026-03-28 正式开源，Go 开发、npm 分发、MIT 许可；首月更新 100 多项能力，覆盖消息、文档、会议、邮件 — [飞书官网：飞书 CLI 开源一个月](https://www.feishu.cn/content/article/7639216802341375162)
- 飞书 2026 年 3 月发布多款企业级 Agent，覆盖个人智能伙伴与业务系统；2026 年 4 月 aily 自定义智能体升级，可为报销、项目、HR 答疑等场景搭建专属助手 — [量子位 2026-03](https://www.qbitai.com/2026/03/389311.html)、[飞书官网 2026-04](https://feishu.cn/content/article/7631864469689240764)
- 豆包工作通过飞书企业账号登录后，在授权范围内使用企业的文档、群聊、会议、表格、组织关系 — [爱范儿](https://ifanr.com/1676539)
- 扣子空间接入 MCP 广场（2025 年报道）；扣子 2.0（2026-01）推出技能商店，支持安装官方/开发者技能和定制私有技能 — [36氪 2025-09](https://www.36kr.com/p/3457962457470345)、[科技日报 2026-01-19](https://www.stdaily.com/web/gdxw/2026-01/19/content_463739.html)
- 悟空集成能力 1000 余项，原生调用钉钉审批、日程、通讯录（2026-03，邀测） — [人人都是产品经理](https://www.woshipm.com/ai/6359136.html)
- [已核实] `@antv/mcp-server-chart` 支持 stdio、SSE、streamable 传输；GPT-Vis 提供 Agent Skill（`npx skills add …/GPT-Vis/tree/ai --skill chart-visualization`） — 包内 README，[npm: @antv/mcp-server-chart](https://www.npmjs.com/package/@antv/mcp-server-chart)、[npm: @antv/gpt-vis](https://www.npmjs.com/package/@antv/gpt-vis)

### Inferences
- 协议采用格局（推断）：A2UI 在国内的推动者是前端框架/组件库团队（蚂蚁 Ant Design X、阿里高德/千问 C 端、字节 Lynx）；AG-UI 的推动者是云厂商的 Agent 运行时（阿里云 AgentCore、AgentScope、腾讯 CloudBase）；MCP Apps 目前只看到腾讯云有明确接入文档。三者并非互斥——A2UI 管「画什么」，AG-UI 管「Agent 与前端之间的事件流」，MCP Apps 管「工具自带界面」。
- 企业对接业务系统的主路径：MCP/OpenAPI 转工具（百炼、钉钉、腾讯）+ 平台自家 CLI 与技能（飞书 CLI、钉钉 dws、扣子技能商店）。没有检索到哪家提供「把已有业务 Web 页面嵌入并通过桥接 SDK 暴露界面能力」的通用方案；MCP Apps 的 iframe 界面是最接近的形态，但界面由 MCP Server 提供，不是嵌入既有业务系统页面。
- Ant Design X 当前停在 A2UI v0.9，A2UI 1.0 在 2026-11 才发布；采用 x-card 需关注其 1.0 适配进度。

### Gaps
- 扣子、豆包、百炼、钉钉、飞书是否支持 MCP Apps：未检索到任何支持或计划的公开信息。
- A2UI 在国内的生产落地规模（哪些线上产品、多少流量）：未检索到。
- Ant Design X 对 AG-UI 的官方态度/集成方式：官网无法打开，包内文档无相关内容。
- 飞书 2026-03 发布的企业级 Agent 连接业务系统的具体方式（MCP、CLI 还是开放平台 API）：量子位页面无法打开，搜索摘要没有细节。
- 各家企业版的私有化部署、SSO、权限继承细节：未做检索。

## 六、AI 生成内容标识（《人工智能生成合成内容标识办法》、GB 45438-2025，2025-09-01 起施行）在这些产品界面中的落实方式

### Takeaway
能确认的只有制度层面和厂商的原则性表态：办法与强制性国标 GB 45438-2025 自 2025-09-01 施行，要求显式标识（文字/图形等可感知提示，可放在内容起始、末尾、中间或交互场景界面）与隐式标识（文件元数据）；DeepSeek、腾讯元宝发布了公告，豆包、通义、Kimi、智谱清言更新了用户协议。**没有检索到任何一家关于「生成的图表、网页、卡片、应用」如何加标识的具体说明或实测**，这是本次研究最大的空白之一。

### Cited Findings
- 《人工智能生成合成内容标识办法》由四部门发布，2025-09-01 起施行；标识分显式标识和隐式标识；对文本要求「在文本的起始、末尾或者中间适当位置添加文字提示或者通用符号提示等标识，或者在交互场景界面、文字周边添加显著的提示标识」 — [国家网信办通知 2025-03-14](https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm)、[新华网 2025-03-19](https://www.news.cn/tech/20250319/a572ec4366f149c1b0b04a07ebf4931b/c.html)
- GB 45438-2025 为配套强制性国家标准，同日施行；显式标识定义为在生成合成内容或**交互场景界面**中添加、以文字、声音、图形等方式呈现并可被用户明显感知的标识；隐式标识是在文件数据中添加、不易被用户感知的标识；附录含交互场景界面显式标识示例（附录 D）和文件元数据隐式标识格式与示例（附录 E、F） — [GB 45438-2025 英译本（Sidley 存档）](https://www.sidley.com/en/-/media/resource-pages/ai-monitor/20250314-china-standard-gb-454382025-labeling-method-for-content-generated-by-ai.pdf?la=en)、[中伦：标识合规十问十答](https://www.zhonglun.com/research/articles/55215.html)
- 施行前后厂商动作（2025-09 报道）：DeepSeek 在官方公众号发布公告；腾讯元宝 2025-08-31 发布《关于 AI 内容标识的公告》；字节豆包、阿里通义、Kimi、智谱清言更新了用户协议中与 AI 标识相关的内容，表示已履行显式和隐式标识义务；微信、抖音等平台出台管理细则 — [凤凰网科技](https://tech.ifeng.com/c/8mKd2Xmrm3h)、[36氪](https://www.36kr.com/p/3453335004124549)、[新华网 2025-09-09](https://www.xinhuanet.com/tech/20250909/fb164c6d092146aa8e13ddc283fe416a/c.html)
- 平台侧实测（视频/社区平台，非大模型产品，2025-10）：B 站标识相对明显（视频左下角和简介均有提示），小红书较隐蔽（点作者头像才看到「笔记含 AI 生成内容」） — [新华网 2025-10-24](https://www.news.cn/local/20251024/a5089924dcf74af8856b6d408e5e8822/c.html)（转述《IT时报》测试）
- 搜索摘要称：2026 年 2 月中央网信办官员披露，豆包、DeepSeek、千问、文心等主要平台累计为超过 1500 亿个文本、图片、音视频生成合成内容添加了 AI 标识；另有摘要称有通报点名豆包、元宝、千问、文心一言四家平台，要求强化标识要求落地（两条均未能确定出自哪个页面，候选来源如下） — [中国数字时代转载页](https://chinadigitaltimes.net/chinese/?p=731394)、[环球网](https://china.huanqiu.com/article/4ODWmPrVkGp)、[财联社](https://www.cls.cn/detail/2133981)
- 阿里通义万相获得电子标准院的 AIGC 标识测评报告（「首批」） — [阿里云开发者社区](https://developer.aliyun.com/article/1672039)

### Inferences
- 办法列举的对象是文本、图片、音频、视频、虚拟场景；「模型生成的网页/应用/图表/卡片」不在逐项列举里，最可能的落实方式是按「交互场景界面」处理——即在对话界面或回答周边放一条统一提示，而不是给每张图表或每个卡片单独打标。这是根据条文结构的推断，没有产品实测或官方解释支持。
- 对内部平台：如果 Agent 的回答文字与编排出的视图一并展示，按最保守的理解至少需要在对话/视图的交互界面有可感知的 AI 生成提示；视图里由平台从业务数据算出的数字、表格本身是否算「生成合成内容」存在解释空间，需要法务判断，本笔记不下结论。
- 图表若以图片文件导出（如 mcp-server-chart 返回的图片 URL），就落入「图片」类别，按国标应涉及显式标识与元数据隐式标识；检索到的 AntV 文档未提及这方面处理。

### Gaps
- 豆包、千问、元宝、文心、Kimi、智谱清言、扣子空间、Manus 在回答界面中显式标识的具体位置和文案（如「内容由 AI 生成」放在回答末尾还是输入框下方）：未检索到一手说明或逐产品实测。
- 这些产品对**生成的网页、应用、图表、卡片、仪表盘**是否加标识、加在哪里（页面水印、页脚、分享页提示、导出文件元数据）：未检索到任何资料。
- 飞书、钉钉、企业微信的 AI 卡片/AI 助理回复是否带 AI 生成提示：未检索到。
- 分享到平台外的生成网页（Kimi 公开链接、扣子空间链接、Manus 部署站点）是否带 AI 生成声明：未检索到。
- 企业内部自用的 Agent 平台（不向公众提供服务）是否适用该办法：属法律解释问题，未检索，建议单独确认。

## 七、已知的局限或用户反馈

### Takeaway
公开的批评集中在生成网页类产品：耗时长、高峰期排队或失败、产物不是「正式网站」、链接随修改变化、数据锁在平台数据库、导出不便。办公 Agent 方面，厂商自己在文档里承认幻觉、执行不可控、提示词注入和越权风险（飞书 CLI README 写得最直白）。A2UI 类方案的局限主要是成熟度：版本仍在 0.9、国内实现多为 beta 或演示阶段。关于「图表数字不准」这类准确性反馈，没有检索到针对具体产品的系统评测。

### Cited Findings
- Manus（2025 年个人使用体验）：生成耗时过长、信息冗余；PDF 生成质量不稳定、PPT 质量基本不可用；把报告转成网站时约 7–8 小时构建后第二天显示服务器过载、生成失败 — [人人都是产品经理 2025](https://www.woshipm.com/ai/6198369.html)
- 扣子空间（2025 年个人体验）：生成的网页不是正式网站，不能部署到个人公众号；免费版高峰期可能出现服务器繁忙、任务中断 — [人人都是产品经理 2025](https://www.woshipm.com/ai/6219004.html)
- Kimi 网站（官方 FAQ 自述的限制）：修改后生成新链接；源码只能逐文件下载、不能直接导出 GitHub；数据在平台云数据库、导出代码不含数据；仅支持 Kimi 登录；高峰期可能排队，任务卡住超 10 分钟建议刷新；生成属复杂任务，额度消耗取决于页面数量、复杂度、修改次数 — [Kimi Websites 常见问题](https://www.kimi.com/zh-cn/help/websites/websites-faq)、[Kimi：为什么无法正常运行](https://www.kimi.com/zh-sg/help/websites/websites-why-not-working)
- 豆包 AI 编程的可视化编辑（评测说法）：修改实际上仍是在改代码，只是用户体验不同 — [今日头条评测](https://www.toutiao.com/zixun/7536797443816654888)
- 豆包工作：评测认为单看功能与 WorkBuddy、Codex 等 Agent 产品没有本质差异；第三方分析估计多端月活约 9 万、约为 WorkBuddy 的 6%，移动端和留存是短板（分析者推算，可信度待核实） — [爱范儿](https://ifanr.com/1676539)、[人人都是产品经理](https://www.woshipm.com/?p=6489815)
- 智谱 AutoGLM 沉思（2025 年）：生成任务进行时无法多窗口对话；界面新闻的标题评价为「会做深度研究，但还是入门级」 — [界面新闻 2025](https://m.jiemian.com/article/12545477.html)、[人人都是产品经理 2025](https://www.woshipm.com/ai/6200931.html)
- [已核实] 飞书 CLI README 的风险声明：「存在模型幻觉、执行不可控、提示词注入等固有风险」「可能导致敏感数据泄露、越权操作等高风险后果」「一旦放开相关限制，上述风险将显著提高，由此产生的后果需由您自行承担」 — 包内 `README.zh.md`，[npm: @larksuite/cli](https://www.npmjs.com/package/@larksuite/cli)
- 钉钉 dws 处于共创阶段，访问企业数据需企业管理员授权 — [pkg.go.dev](https://pkg.go.dev/github.com/DingTalk-Real-AI/dingtalk-workspace-cli)
- 悟空截至 2026-03 处于邀测阶段 — [人人都是产品经理](https://www.woshipm.com/ai/6359136.html)
- 百炼 Agent 2.0 智能体应用仅支持 API 调用，不支持钉钉、微信、组件等分享渠道 — [阿里云帮助中心](https://help.aliyun.com/zh/model-studio/share-an-application)
- [已核实] x-card 局限（文档自述）：v0.8 已弃用仅作兼容；远程 Catalog 运行时发起网络请求、存在延迟和网络依赖；组件验证「开发环境下提供友好的错误提示，生产环境下优雅降级」 — 包内 `INTRODUCTION.md`、`CATALOG.md`，[npm: @ant-design/x-skill](https://www.npmjs.com/package/@ant-design/x-skill)
- [已核实] AGenUI 的 React 渲染器仍是 beta（0.9.0-beta.40，2026-09-03） — [npm: @agenui/react](https://www.npmjs.com/package/@agenui/react)
- [已核实] mcp-server-chart 私有部署不支持三种地理可视化工具；默认使用蚂蚁托管的免费渲染服务 — 包内 `README.md`，[npm: @antv/mcp-server-chart](https://www.npmjs.com/package/@antv/mcp-server-chart)
- 飞书卡片流式更新存在消息编辑次数上限（第三方工程总结） — [CSDN 文章](https://damodev.csdn.net/697c7eb5a16c6648a98634d5.html)
- 元宝在微信内的分享曾被限制：2026 年 2 月微信对元宝的违规链接进行处置、限制在微信内直接打开，红包分享改为口令红包 — [界面新闻](https://www.jiemian.com/article/14421980.html)（来源页未能逐一对应）
- 一篇掘金文章声称 Ant Design 6.0 有 AIForm、AICard、AILayout 等「自然语言生成 UI」组件，但其他来源没有印证，可能不准确 — [掘金](https://juejin.cn/post/7600073338082230312)（存疑，勿引用为事实）
- 一篇 2026 年的钉钉 AI 表格教程给出「准确率 92%」「比手动快 5 倍」「免费版每天 100 次调用」等数字，没有官方来源佐证 — [第三方教程](https://www.tixiaolu.com/v2/posts/v2-94995013.html)（存疑，勿引用为事实）

### Inferences
- 生成网页路线的共性问题（慢、贵、不稳定、改一次重新生成、数据与页面耦合）正是固定组件目录路线能规避的；反过来，固定目录路线的代价是表达力受限，公开资料里没有看到针对 A2UI 类方案「组件不够用」的用户反馈——很可能是因为落地案例还少，而不是没有这个问题。
- 办公平台厂商把风险写进 README 并建议「私人助手使用、不要拉群」，说明当前 CLI/技能路线的权限模型仍是「Agent 继承用户身份」，细粒度的 AI 权限与写操作确认还在补课。
- 检索到的局限多来自 2025 年的个人体验文章，时效性弱；2026 年下半年的独立评测很少，判断这些产品现状时应保留余地。

### Gaps
- 针对「生成图表/仪表盘中数字错误、与源数据不一致」的评测或用户反馈：未检索到针对任何一家的具体资料。
- 千问 App「AI 办事」、豆包购物在真实使用中的失败案例或投诉：未检索到。
- 钉钉悟空、飞书 aily 在企业落地中的负面反馈（权限事故、误操作）：未检索到。
- 腾讯 ADP Widget、Ant Design X x-card、AGenUI 的开发者使用反馈（issue 区、社区讨论）：GitHub 页面未能打开，未检索。
- 百度秒哒、灵光闪应用在 2026 年的用户评价：未检索到独立评测，现有资料多为厂商发布稿。
