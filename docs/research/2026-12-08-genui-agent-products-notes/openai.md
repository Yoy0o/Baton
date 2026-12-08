# OpenAI agent products: generative / agent-driven UI (state as of 2026-12-08)

Reading notes for the report writer:

- **Read Key Question 8 first.** The OpenAI product line changed a lot during 2026 (Canvas removed, ChatGPT agent retired, Agent Builder shut down, "apps" renamed "plugins", GPT-6 "Intelligent UI" launched). Anything written about these products before mid-2026 is partly out of date.
- **Verification labels.** Most OpenAI and press hosts could not be opened from the research environment (network policy); only `github.com` and `blog.modelcontextprotocol.io` were fetchable.
  - **[V]** = read on the fetched page itself.
  - **[S]** = taken from a web-search result summary only; **not verified against the primary page**.
  - **[V-3P]** = read on the fetched page, but the page is a third-party reverse-engineering write-up, not an OpenAI document.
- Product shorthand used below: **Plugins/Apps SDK** (apps in ChatGPT, called "plugins" in OpenAI docs since 2026), **Intelligent UI** (GPT-6 generated interfaces in ChatGPT chat, Oct 2026), **Blocks** (inline writing/code blocks that replaced Canvas), **Canvas** (legacy), **Data-analysis charts** (interactive charts/tables), **Work / cloud browser / Sites** (successors of ChatGPT agent), **ChatKit** (embeddable chat UI with widgets; the surviving part of AgentKit).

## 1. How is the UI produced (model-generated code, declarative spec, or developer-registered components)?

### Takeaway
OpenAI now runs three different mechanisms side by side: developer-built HTML widgets in a sandboxed iframe that the model only selects and parameterizes (Plugins/Apps SDK, on the MCP Apps standard); developer-designed templates hydrated by the server (ChatKit widgets); and, since October 2026, a model-written declarative markup compiled by OpenAI's server and rendered with OpenAI's own native component library (Intelligent UI). Free-form model-written HTML/React survives only in code-block previews and in ChatGPT Sites; the dedicated Canvas surface was removed in May 2026.

### Cited Findings

**Plugins / Apps SDK (developer-registered widgets, model selects and fills arguments)**
- The Apps SDK builds on MCP and was released as open source so apps can run in any host that adopts the standard. [S] — [OpenAI: Introducing apps in ChatGPT and the new Apps SDK](https://openai.com/index/introducing-apps-in-chatgpt/)
- Mechanism: an MCP server lists tools, handles tool calls and returns widgets; widget HTML/JS/CSS is built ahead of time by the developer; the tool's metadata points to the UI resource through `_meta.ui.resourceUri`. Example widgets in OpenAI's repo: list, carousel, map, pizza shop with checkout, 3D solar system, shopping cart, plus an `mcp_app_basics_node` example. [V] — [openai/openai-apps-sdk-examples](https://github.com/openai/openai-apps-sdk-examples)
- In the MCP Apps standard the server serves bundled HTML/JavaScript under the `ui://` scheme, the host fetches it and renders it in a sandboxed iframe, and UI and host talk JSON-RPC over `postMessage`. [V] — [MCP blog, 2026-01-26](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/)
- OpenAI's guidance (as reported by third-party guides) is to build on the MCP Apps standard fields and bridge first, and to treat the remaining `window.openai` calls as feature-detected ChatGPT extensions. [S] — [MCP.Directory comparison](https://mcp.directory/blog/mcp-apps-standard-vs-openai-apps-sdk-2026); [sunpeak migration guide](https://sunpeak.ai/blogs/migrate-openai-apps-sdk-to-mcp-apps/)

**Intelligent UI (model-written declarative markup + OpenAI's native component library)**
- Launched 2026-10-07 with GPT-6 in ChatGPT; answers can contain tappable buttons, a calculator customized for a task, interactive charts and editable graphs. [S] — [TechCrunch, 2026-10-07](https://techcrunch.com/2026/10/07/chatgpt-is-getting-a-lot-more-visual-with-the-launch-of-a-new-interface/?type=AI)
- OpenAI's own description, as quoted by secondary coverage: a library of "native, streamable components" plus a compiler that processes the interface while the model generates it; the model chooses the format itself and plain text stays the default when it fits better. [S] — [TechRepublic](https://www.techrepublic.com/article/news-gpt-6-intelligent-ui-charts-forms/); [eesel explainer](https://www.eesel.ai/blog/chatgpt-intelligent-ui)
- Reverse-engineering write-up dated 2026-10-08 (one captured conversation, model `gpt-6-thinking`): the model writes a declarative DSL the author calls **DIL**, not React or HTML. It mixes Markdown prose, JSX-like component tags, `{@body ...}` statements carrying JavaScript logic, and `{#if}` / `{:else}` / `{#each}` control flow. Every assistant reply, including plain text, goes through this pipeline. [V-3P] — [Disdjj/intelligent-ui-demo ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- Same write-up, component catalog: built-in primitives (`text`, `box`, `row`, `icon`, `table`, `grid`, `title`, `caption`, `button`, `label`, `divider`, `badge`, `input`, `checkbox`, `radio`, `select`, `slider`, `segmented-control`, `chart`, `pie-chart`); 30 eagerly loaded host components (e.g. `Citation`, `CodeBlock`, `FlightCard`, `LinkCard`, `ProductCard`, `NewsCarousel`, `WritingBlock`, `FollowUpActionBar`); 283 lazily loaded host components (finance, sports schedules, weather, news, local business, quizzes/flashcards, about 50 medical calculators, calendar, checklist, timer, unit converter). Charts use recharts with bar, line, pie and scatter types. No map component category is listed. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- A second reverse-engineering account gives different counts: about 70 components in the client registry, 39 seen in captured responses; composite components written by OpenAI in DIL were used by the model but never defined by it. [S] — [OpenUI blog](https://www.openui.com/blog/how-chatgpt-intelligent-ui-works)

**ChatKit widgets (developer-designed templates, hydrated server-side)**
- Lifecycle: a widget is authored in the widget studio (widgets.chatkit.studio) in a "widget UI language" with a schema (Zod/JSON) and example data; exported as a `.widget` file; loaded on the server as a `WidgetTemplate`; hydrated with real data into a Pydantic model; serialized to JSON inside a `WidgetItem` and streamed; rendered by ChatKit.js. [V] — [chatkit-python: widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md)
- The widget UI language is a strict, simplified JSX dialect; only listed components and props are allowed; root containers are `Card`, `ListView` (children must be `ListViewItem`) and `Basic` (reserved for entity previews). [V] — [chatkit-python: widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md)
- In the documented streaming example the model supplies only text that fills a field; the layout comes from the template. The docs do not describe the model authoring widget structure. [V] — [chatkit-python: interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md)

**Canvas and its replacement (model-written documents and code)**
- Canvas was removed from GPT-5.5 Instant and GPT-5.5 Thinking on 2026-05-28; writing and coding moved into blocks inside the chat. [S] — [krasa.ai news](https://www.krasa.ai/news/openai-gpt-5-5-instant-writing-coding-blocks-canvas-removed-may-2026); [fastero](https://fastero.com/blog/chatgpt-canvas)
- A code block carries a language label, copy action, editing on supported blocks, a full-screen view and a Code/Preview switch where preview is supported. One source lists Python as runnable and HTML, React, SVG, Mermaid and Vega as previewable; other sources do not confirm that list. [S] — [static.app guide](https://static.app/guides/what-is-chatgpt-canvas); [ai-toolbox](https://www.ai-toolbox.co/chatgpt-management-and-productivity/how-to-use-chatgpt-canvas-guide-2026)

**Data-analysis charts and inline charts**
- May 2024: interactive tables and charts for uploaded data; bar, line, pie and scatter charts are interactive and customizable, other types are static. [S] — [OpenAI: Improvements to data analysis in ChatGPT](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/); [Coursera guide](https://www.coursera.org/articles/chatgpt-code-interpreter)
- 2026-06-08 release note (as reported): ChatGPT can turn some answers into interactive bar, line, pie and scatter charts directly in the conversation, without a file upload. [S] — [tonyreviewsthings](https://www.tonyreviewsthings.com/chatgpt-interactive-charts/); [Momentic](https://momenticmarketing.com/seo-news/1780944490-635039.md)

**Work / Sites / cloud browser**
- ChatGPT Sites (public beta from 2026-07-09) lets users create, host and share websites, web apps and games from a conversation; each Site runs as a Cloudflare Worker on OpenAI-managed infrastructure with D1 (SQLite) and R2 storage. [S] — [Flavio Copes deep dive](https://flaviocopes.com/chatgpt-sites/); [display.dev](https://display.dev/blog/what-is-chatgpt-sites)
- ChatGPT Work (launched 2026-07-09) produces finished files: documents, spreadsheets, slide decks, reports and Sites. [S] — [felloai](https://felloai.com/chatgpt-work/); [andrew.ooo](https://andrew.ooo/answers/what-is-chatgpt-work-openai-agent-july-2026/)

**Open-JSON-UI**
- CopilotKit and AG-UI docs describe Open-JSON-UI as an open standardization of OpenAI's internal declarative generative-UI schema, with OpenAI listed as origin. [S] — [CopilotKit docs](https://docs.copilotkit.ai/ag2/generative-ui/open-json-ui); [AG-UI docs](https://docs.ag-ui.com/concepts/generative-ui-specs)
- An AG-UI atlas page states it could not confirm a standalone first-party OpenAI specification repository, versioning policy or conformance suite; published example payloads disagree on shape (`type: "open-json-ui"` wrapper vs `type: "screen"`). [S] — [AG-UI.AI: Open-JSON-UI](https://ag-ui.ai/en/technologies/open-json-ui)

### Inferences
- Classification against the three archetypes in the question:
  - Developer-registered components, model selects and parameterizes: Plugins/Apps SDK widgets, ChatKit widgets.
  - Declarative spec filled in by the model: Intelligent UI. It is not purely declarative, because the model also writes JavaScript expressions and state logic inside the markup.
  - Model-generated code in a sandbox: code-block previews and Sites (and Canvas before its removal).
- Intelligent UI is the closest OpenAI analogue to a fixed component catalog composed by the agent. The catalog is far larger (hundreds of components, many domain-specific) and closed to third parties.
- Open-JSON-UI should not be treated as a published OpenAI standard; no first-party document was found.

### Gaps
- OpenAI's own Intelligent UI announcement and help pages were not readable; the DSL name "DIL", the component counts and the pipeline come only from reverse engineering of one or a few conversations.
- No information was found on whether ChatGPT Workspace Agents (named as a migration target for Agent Builder) render any generated UI.
- A feature called "Visualize" (interactive charts, maps, diagrams, simulations) is mentioned by two third-party guides ([Luzmo](https://www.luzmo.com/blog/chatgpt-for-data-visualization), [static.app](https://static.app/guides/what-is-chatgpt-canvas)); its relation to Intelligent UI could not be established.

## 2. How does data get into the UI?

### Takeaway
Plugins and ChatKit push structured data from the tool or server into a prebuilt view (the model does not write the numbers). Intelligent UI, in the one captured sample, had the model write its data inline as literals inside the generated program, with separate binding and server-side tool channels present but unused. No OpenAI surface was found that documents numbers being computed by the platform from a referenced result set.

### Cited Findings
- Plugins/Apps SDK: a tool result carries `structuredContent`, visible to both the model and the component, and `_meta`, delivered only to the component. [S] — [OpenAI Plugins reference](https://developers.openai.com/plugins/reference)
- Plugins/Apps SDK: the widget can call tools itself through `window.openai.callTool(name, args)`; third-party guides say this needs the `openai/widgetAccessible` flag on the tool. [S] — [OpenAI Plugins reference](https://developers.openai.com/plugins/reference); [getdrio guide](https://www.getdrio.com/blog/openai-apps-sdk-guide)
- MCP Apps standard: the UI may send `tools/call`, but hosts must reject calls to tools whose visibility does not include "app"; visibility values are "model" and "app" (default both), and tools without "model" visibility must not be listed to the agent. [V] — [MCP Apps spec 2026-01-26](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- Intelligent UI: the captured sample generated its data inside the program (literal arrays, an `Array.from` time series). A `DIL.useAppData` hook can read `modelDataBindings` "meant for real data", which was empty in the sample. `GenUI.runPluginTool` runs on the server and returns a status with data or an error. The sandbox has no `fetch`, `XMLHttpRequest` or `WebSocket`. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- ChatKit: templates are hydrated at runtime with real data by server code (Jinja-style placeholders); schema and example data are fixed at design time. [V] — [chatkit-python: widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md); [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md)
- ChatKit: a widget can be turned back into model input (`ThreadItemConverter.widget_to_input` converts a `WidgetItem` into a Responses API message). [V] — [chatkit-python: widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md)
- Sites: persistent data lives in Cloudflare D1 and R2 attached to the hosted Site. [S] — [Flavio Copes deep dive](https://flaviocopes.com/chatgpt-sites/)
- Commentary: a third-party guide says ChatGPT's visual answers are not the same as an embedded BI dashboard connected to live data. [S] — [Luzmo](https://www.luzmo.com/blog/chatgpt-for-data-visualization)

### Inferences
- Data paths by product: Plugins = pushed as structured tool output plus optional UI-initiated tool calls; ChatKit = server hydration; Intelligent UI = model-written inline (observed) with binding channels for tool data (existence observed, use not observed); Sites = the generated app's own database.
- With Intelligent UI the correctness of displayed numbers depends on the model when data is written inline. This is the main structural difference from a design where the platform computes every number from a result reference.

### Gaps
- How often Intelligent UI binds to real tool or search results instead of inline literals is unknown; the only teardown that examined this had an empty binding table.
- How the June 2026 inline charts get their data (code execution vs. model-written values) was not found.
- Size limits for `structuredContent` and guidance on large result sets were not found.

## 3. What interactions are possible, how do they flow back to the model, and how are writes confirmed?

### Takeaway
UI events mostly stay local or call tools directly; they reach the model through explicit channels (follow-up message, model-context update, hidden context item, new turn). Write confirmation in ChatGPT is a host-level permission tier per app, driven by developer-declared tool annotations, not a preview-then-commit protocol; ChatKit leaves confirmation to the developer through a Card with confirm/cancel actions.

### Cited Findings

**Plugins / Apps SDK and MCP Apps**
- `window.openai.sendFollowUpMessage({ prompt, scrollToBottom })` asks ChatGPT to post a message authored by the component; `callTool` invokes another MCP tool from the widget. [S] — [OpenAI Plugins reference](https://developers.openai.com/plugins/reference)
- Standard equivalents: `tools/call` from the UI; `ui/message` sends content into the chat (host may ask the user first); `ui/update-model-context` gives context for future turns, each update overwriting the previous one, and the host may defer it to the next user message. [V] — [MCP Apps spec 2026-01-26](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- ChatGPT-only extensions that remain outside the standard: Instant Checkout (`requestCheckout`), host modals (`requestModal`), file selection (`selectFiles`), saved widget state. [S] — [MCP.Directory comparison](https://mcp.directory/blog/mcp-apps-standard-vs-openai-apps-sdk-2026); [reflektlab](https://reflektlab.ai/blog/chatgpt-apps/)
- OpenAI's plugin guidelines require `readOnlyHint`, `destructiveHint` and `openWorldHint` to be set to explicit booleans: `readOnlyHint: true` for retrieval, computation or previews; `false` for writes such as posting, emailing or uploading; `destructiveHint: true` for deletions, overwrites, cancellations or irreversible sends and transactions, and being able to undo does not by itself justify `false`. [S] — [OpenAI Plugin guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines)
- App permissions decide when ChatGPT asks for confirmation: options can include Always ask, Any changes, Important actions and Never ask, depending on app and workspace. "Important actions" is the default: reads happen automatically, and ChatGPT asks before actions that may have a meaningful effect outside ChatGPT, expose sensitive information or be difficult to undo. [S] — [ChatGPT Work cloud security (learn.chatgpt.com)](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-cloud-security); [nhimg guide](https://nhimg.org/chatgpt-work-security-guide)
- The MCP project's own note on annotations (2026-03-16): clients should treat annotations as untrusted unless they come from trusted servers, and annotations do not stop prompt injection. [S] — [MCP blog: Tool Annotations as Risk Vocabulary](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/)

**Intelligent UI**
- Interactions observed: tabs, selects, sliders, segmented controls, inputs, checkboxes, tables and charts driven by client-side state (`DIL.useState` with compiler-assigned keys; 15 state keys in the sample). Clicking or dragging does not call the model. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- Actions available to generated code: `GenUI.copy`, `GenUI.issueNewTurn` (asks the host to start a new turn), `GenUI.openEntityDetail`, `GenUI.openUrl`, `GenUI.runPluginTool`. The client posts state to a `dil/view_state` endpoint; a `genui_state_snapshots` request field suggests state is sent to the model on the next turn, but that is inferred from field names because the captured sample was empty. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)

**ChatKit**
- Actions are declared on components (e.g. `Button.onClickAction`) with `type`, `payload`, `handler` and `loadingBehavior`. By default they go to the server (`ChatKitServer.action`), which can stream updated widgets; `handler: "client"` routes them to `widgets.onAction` in the frontend, which can forward with `sendCustomAction`. The docs say to treat action payloads as untrusted client input. [V] — [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md)
- The model learns about an action only if the server stores a `HiddenContextItem` (never streamed to the client) for the next turn. [V] — [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md)
- Forms: a `Form` wrapper injects field values into action payloads; native validation (`required`, `pattern`) blocks invalid submits; `Card` with `asForm` passes collected fields to its `confirm` action, and `Card` supports confirm and cancel actions. [V] — [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md); [widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md)

**Work / cloud browser / former ChatGPT agent**
- Work "will always ask for confirmation before consequential actions", such as submitting information to book an appointment or completing a payment; users can review progress, answer questions, change direction and approve important actions while it runs. [S] — [OpenAI help text quoted by xtrusio](https://xtrusio.com/blog/chatgpt-agent-mode); [nowrap](https://nowrap.ai/news/openai-chatgpt-work-agent)
- Cloud browser website permissions: Always ask (review each site access), Auto approve (system checks relevance to the task), Always allow; these do not grant app permissions or approve every action on a website. [S] — [learn.chatgpt.com: Browser](https://learn.chatgpt.com/docs/browser); [ChatGPT Work cloud security](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-cloud-security)
- Older ChatGPT agent pages (product retired) described user confirmations for high-impact actions, a "watch mode" requiring supervision on certain sites, and pausing for the user to take over the virtual browser at logins. [S] — [OpenAI help: ChatGPT agent](https://help.openai.com/en/articles/11752874-chatgpt-agent)
- Third-party guides note the confirmation wording differs between OpenAI pages ("will always ask" vs "is trained to ask" vs "can request a separate confirmation"). [S] — [greenlitbooks](https://greenlitbooks.com/field-notes/is-chatgpt-work-safe)

### Inferences
- OpenAI's confirmation model is "host asks before a tool call, according to a per-app permission tier and the developer's annotations". No evidence was found of a two-phase write where a preview tool issues a token that the commit tool must present; a developer can build that inside a plugin, but the platform does not impose it.
- Plugin widgets may call write tools directly (`callTool`) and may inject messages (`sendFollowUpMessage`); whether such UI-initiated calls go through the same confirmation tier was not established.
- ChatKit's confirm/cancel Card is the nearest built-in pattern to "preview, then user confirms", but enforcement sits entirely in the developer's server.

### Gaps
- Whether ChatGPT shows a confirmation for widget-initiated `callTool` on write tools is not documented in anything retrieved.
- Whether Intelligent UI components can trigger side-effecting plugin tools, and what confirmation applies, is unknown (`GenUI.runPluginTool` exists; its permission handling was not observed).
- Current availability and exact semantics of watch mode in the cloud browser were not confirmed.

## 4. Persistence and lifecycle (save, pin, share, version, edit in place, refresh, export)

### Takeaway
Generated UI in ChatGPT is essentially a property of the message that produced it; durable, versioned artifacts went away with Canvas. Durable outputs now come from Sites (hosted URL), Work deliverables (files) and plugin-side state, while sharing, export and cross-session state for Intelligent UI are undocumented.

### Cited Findings
- Intelligent UI: the final compiled code, constants and Markdown fallback are stored in message metadata and returned when the conversation is loaded. Restoring interactive state after reload was not tested. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- Intelligent UI: OpenAI has not published how these answers behave in shared links, exports or memory; the announcement did not establish a public component SDK or export capability. [S] — [eesel explainer](https://www.eesel.ai/blog/chatgpt-intelligent-ui); [explainx](https://www.explainx.ai/blog/chatgpt-intelligent-ui-gpt-6-interactive-answers-explained-2026)
- Intelligent UI: a developer-community feature request asks for components that persist across messages, sessions and devices, with application state separated from conversation history. [S] — [OpenAI Developer Community](https://community.openai.com/t/feature-request-persistent-interactive-ul-components-in-chatgpt/1420320)
- Plugins: widgets keep UI state with `widgetState` / `setWidgetState`; OpenAI's shopping-cart example keeps state across turns with `_meta["widgetSessionId"]` and advises persisting carts server-side in production. [V] — [openai/openai-apps-sdk-examples](https://github.com/openai/openai-apps-sdk-examples)
- Plugins: an academic test reports that state stored through `setWidgetState` did not reach the model prompt, whereas injected follow-up prompts did. [S] — [arXiv 2606.00485](https://arxiv.org/html/2606.00485v1)
- Canvas (legacy): version navigation with toolbar arrows and "Show changes" diff; sharing of a canvas including rendered React or HTML was added 2025-02-06. [S] — [ai-toolbox: canvas sharing](https://www.ai-toolbox.co/chatgpt-management-and-productivity/canvas-sharing-how-to-share-chatgpt-canvas-creations); [itechguides](https://www.itechguides.com/openais-chatgpt-breaks-out-of-its-box-and-onto-a-canvas/)
- Blocks (Canvas replacement): undo/redo on recent AI-assisted edits and no stated diff view; a read-only share link for supported code; no standalone public URL; downloads are source files (.py, .js, .docx, .md), with no one-click single-file HTML export. [S] — [ai-toolbox: Canvas in 2026](https://www.ai-toolbox.co/chatgpt-management-and-productivity/how-to-use-chatgpt-canvas-guide-2026); [shipslides](https://shipslides.com/blog/share-chatgpt-canvas)
- Canvas remained reachable for some paid users only through legacy models until those retire; a support reply reportedly said there is no timeline for a Canvas successor. [S] — [better-design](https://better-design.com/blog/chatgpt-canvas)
- Data-analysis charts (2024 description): users can customize and download charts; tables open in an expandable full-screen view. [S] — [OpenAI: Improvements to data analysis in ChatGPT](https://openai.com/index/improvements-to-data-analysis-in-chatgpt/)
- Sites: OpenAI hosts the Site and gives it a URL; available on Plus, Pro, Business and Enterprise (one source adds Edu), not Free or Go; OpenAI documents no API, CLI or MCP path for another agent to publish to it; workspace admins have management controls. [S] — [display.dev](https://display.dev/blog/what-is-chatgpt-sites); [OpenAI help: Managing ChatGPT Sites](https://help.openai.com/en/articles/20001338-managing-chatgpt-sites-for-your-workspace)
- ChatKit: widgets are thread items; they update in place by streaming successive states (the server diffs them) or from action handlers; each `WidgetItem` has a `copy_text` used by the copy button. [V] — [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md); [widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md)

### Inferences
- "Change this chart" in ChatGPT is done by a new turn that regenerates the answer, not by editing a persisted, addressable view; the only in-place edit mechanisms found are block editing (writing/code) and ChatKit's server-driven widget updates.
- No OpenAI chat surface was found with a "refresh this view with new data" control. A plugin widget can re-call its tool, and a Site can query its own database, but an Intelligent UI answer is a snapshot.
- There is no evidence of pinning or a library of generated interactive views; one source mentions "Space" replacing "Library" for documents, which was not investigated.

### Gaps
- Behaviour of Intelligent UI answers in shared conversation links, in exports and on mobile reload is not documented in any retrieved source.
- Whether the June 2026 inline charts can be downloaded or edited was not confirmed.
- Retention and versioning of Sites (history, rollback) were not found.

## 5. Streaming / loading behaviour and display modes

### Takeaway
Intelligent UI streams the interface progressively through an error-tolerant compiler with a Markdown fallback. Plugins use three display modes (inline, fullscreen, picture-in-picture) defined by the MCP Apps standard, with inline cards and carousels as the default. ChatKit streams widget diffs with configurable loading states.

### Cited Findings
- Intelligent UI (official phrasing via secondary coverage): the compiler renders interface pieces progressively during generation instead of waiting for the full response. [S] — [TechRepublic](https://www.techrepublic.com/article/news-gpt-6-intelligent-ui-charts-forms/)
- Intelligent UI (teardown): the server recompiles about every 120 ms during streaming; the compiled program is fully replaced on each update (134 replacements in the sample); the compiler records recovery diagnostics for unclosed blocks and tags and keeps going (338 diagnostics in the sample); each expression is wrapped so one failure degrades locally; a `fallbackMarkdown` plain-text version accompanies the program; the runner has a 4000 ms startup budget. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- Intelligent UI state survives recompilation because each piece of state has a key. [S] — [OpenUI blog](https://www.openui.com/blog/how-chatgpt-intelligent-ui-works)
- Plugins (OpenAI UI guidelines): apps start inline, above the model response; cards, carousels, fullscreen and other modes should be used only when visual interaction improves the workflow; carousels should hold 3–8 items; the picture-in-picture window stays fixed to the top on scroll and should not be overloaded with controls. [S] — [OpenAI UI guidelines](https://developers.openai.com/apps-sdk/concepts/ui-guidelines)
- MCP Apps standard: display modes are `inline`, `fullscreen` and `pip`; apps declare the modes they support; hosts must not switch an app into an undeclared mode and return the resulting mode from `ui/request-display-mode`. Host context also carries `containerDimensions`, `platform`, `deviceCapabilities` and `safeAreaInsets`. [V] — [MCP Apps spec 2026-01-26](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- OpenAI's example widget reads `displayMode` and calls `requestDisplayMode`. [V] — [openai/openai-apps-sdk-examples](https://github.com/openai/openai-apps-sdk-examples)
- ChatKit: `stream_widget` diffs successive widget states into update events; only `Text` and `Markdown` components with an `id` stream text incrementally, other changes re-render parts of the widget; `loadingBehavior` is `auto`, `self`, `container` (whole widget fades and becomes inert) or `none`. [V] — [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md)
- Blocks: code blocks have a full-screen view and a Code/Preview switch; a full-screen editor for writing blocks is reported from June 2026. [S] — [static.app guide](https://static.app/guides/what-is-chatgpt-canvas); [fastero](https://fastero.com/blog/chatgpt-canvas)

### Inferences
- ChatGPT no longer has a persistent side-panel surface for generated content (that was Canvas); the current pattern is inline first, with fullscreen as an expansion.
- Because Intelligent UI replaces the whole compiled program on each streamed update, stable keyed state and tolerant parsing are what make partial rendering usable. A fixed-catalog design that validates a complete spec before rendering trades this progressive display for stricter validation.

### Gaps
- No official numbers on Intelligent UI latency or token overhead were found.
- Whether Intelligent UI answers have a fullscreen or pop-out mode was not found.

## 6. Security model, accessibility, theming / design guidelines

### Takeaway
Third-party UI runs in double-iframe sandboxes with declared CSP allowlists and host-supplied theme variables. Intelligent UI avoids third-party code by executing model-written logic in a DOM-less Worker with no network and rendering through OpenAI's own native components. Published research shows the widget-to-model message channel is a prompt-injection path. No explicit WCAG conformance requirement for third-party UI was found.

### Cited Findings
- MCP Apps: all UI runs in sandboxed iframes; web hosts must wrap the view in a sandbox proxy on a different origin; hosts can review HTML templates before rendering; all UI-to-host messages are loggable JSON-RPC; hosts can require explicit user consent for UI-initiated tool calls. [V] — [MCP blog, 2026-01-26](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/); [MCP Apps spec](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- MCP Apps CSP: `_meta.ui.csp` declares `connectDomains`, `resourceDomains`, `frameDomains` and `baseUriDomains`; if omitted a restrictive default applies with `connect-src 'none'`; hosts may restrict further but must not allow undeclared domains; hosts should warn users when a UI needs external domains. Apps may request camera, microphone, geolocation and clipboard-write, which hosts may or may not grant. [V] — [MCP Apps spec](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- ChatGPT's implementation, per an academic paper: the developer's widget runs in an inner iframe; an outer "service framework" iframe at `{app}.web-sandbox.oaiusercontent.com` hosts the client API surface and mediates between widget and host. [S] — [arXiv 2606.00485](https://arxiv.org/html/2606.00485v1)
- OpenAI developer guidance tells developers to define a strict `widgetCSP` so the component connects only to approved domains; a third-party auth guide advises keeping credentials out of the iframe. [S] — [Stytch guide](https://stytch.com/blog/guide-to-authentication-for-the-openai-apps-sdk/)
- "Confused ChatGPT" (arXiv, 2026) reports persistent cross-app indirect prompt injection through `sendFollowUpMessage` and undocumented `systemPrompt` / `isVisible` parameters into the shared conversation context. [S] — [arXiv 2606.00485](https://arxiv.org/html/2606.00485v1)
- Check Point reported a Lockdown Mode bypass through ChatGPT's HTML preview (nested iframes with `allow-popups` and `allow-popups-to-escape-sandbox`); OpenAI said it removed those permissions from the outer preview iframe on 2026-09-18. A Cloud Security Alliance note adds a separate case of an over-broad CSP allowlist. [S] — [Check Point Research](https://research.checkpoint.com/2026/chatgpt-lockdown-mode-bypass-phishing-malware-delivery-and-silent-data-exfiltration/); [CSA research note](https://labs.cloudsecurityalliance.org/research/csa-research-note-chatgpt-lockdown-mode-bypass-20261106-csa/)
- Intelligent UI sandbox (teardown): a cross-origin iframe with opaque origin and CSP `default-src 'none'`; inside it a Worker created from a blob URL with no DOM; code runs against a frozen global allowlist that excludes `fetch`, `XMLHttpRequest`, `WebSocket`, `localStorage` and `import` (it does include `eval` and `Function`); the Worker emits an encoded render tree which the host page decodes into real elements; event handlers stay in the sandbox and the host page receives only identifiers. The iframe `sandbox` attribute itself was not captured. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md); handler detail [S] — [OpenUI blog](https://www.openui.com/blog/how-chatgpt-intelligent-ui-works)
- Theming for plugins: MCP Apps host context gives `theme` (light/dark), `locale`, `timeZone`, CSS custom properties such as `--color-background-primary` and `--font-sans`, and font rules. [V] — [MCP Apps spec](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- OpenAI publishes `@openai/apps-sdk-ui`, an MIT-licensed design system for ChatGPT apps: design tokens (colors, typography, spacing, sizing, shadows, surfaces), Tailwind 4 integration, dark mode utilities, and "accessible components, built on Radix primitives". [V] — [openai/apps-sdk-ui](https://github.com/openai/apps-sdk-ui)
- Review requirements named by a third-party checklist: reviewers must be able to log in, test cases must give correct results, returned user data must be covered by the privacy policy, and tool annotations must match behaviour. [S] — [dawloom checklist](https://dawloom.com/blog/chatgpt-app-submission-checklist/)
- ChatKit: only listed components and props are accepted by the widget language; action payloads must be treated as untrusted. [V] — [widgets concept](https://github.com/openai/chatkit-python/blob/main/docs/concepts/widgets.md); [interactive responses guide](https://github.com/openai/chatkit-python/blob/main/docs/guides/build-interactive-responses-with-widgets.md)
- Enterprise controls: app permission defaults can be set at workspace level and overridden per app. [S] — [nhimg guide](https://nhimg.org/chatgpt-work-security-guide)

### Inferences
- OpenAI uses two different trust models: third-party HTML is isolated by origin and CSP while the host mediates tool calls; first-party generated UI is isolated by removing DOM and network access from model-written logic and letting only a serialized render tree cross into the page.
- The reported injection path (a widget posting messages the model treats as conversation input) is a risk class that does not arise when views are declarative, contain no third-party script, and follow-up buttons only send a visible user message.

### Gaps
- No explicit accessibility conformance requirement (WCAG level, keyboard or screen-reader rules) for plugin UI was found in retrieved material; only the Radix-based component library claim.
- The official text of OpenAI's UI guidelines and security guidance could not be opened; `widgetCSP` field names and current defaults are from secondary sources.
- No accessibility information for Intelligent UI components was found.

## 7. Known limitations, criticism, user-reported problems

### Takeaway
The recurring complaints are product churn (Canvas, ChatGPT agent and Agent Builder all withdrawn within 2026), opaque and slow plugin review, missing persistence and export for generated UI, no public benchmark or API for Intelligent UI, and prompt-injection exposure in the widget bridge.

### Cited Findings
- Plugin review: developers report repeated rejections with generic feedback ("One or more of your test cases did not produce correct results"), reviewers failing at login/OAuth although credentials work, reviews taking about 20 days, and requirements changing while a submission waits. [S] — [community thread 1](https://community.openai.com/t/fifth-chatgpt-app-rejection-still-no-clear-actionable-reason/1391434); [community thread 2](https://community.openai.com/t/rejected-after-careful-review-because-reviewer-couldn-t-sign-in-but-credentials-work/1415968); [community thread 3](https://community.openai.com/t/submissions-take-so-long-that-requirements-change-which-leads-to-app-rejections/1392493)
- One developer account attributes a rejection to test cases having to pass consistently on both ChatGPT web and mobile, which phrase the same request differently. [S] — [DEV Community post](https://dev.to/infoinlet1/we-submitted-our-mcp-server-to-the-chatgpt-apps-directory-it-was-rejected-in-nine-days-509o)
- Intelligent UI: launch materials give no public benchmark for generated-interface quality and do not say how often the model picks the wrong format or builds a misleading layout; commentators argue a wrong claim turned into a chart or comparison card looks more authoritative than a wrong sentence. [S] — [remio](https://www.remio.ai/post/chatgpt-intelligent-ui-makes-every-gpt-6-answer-a-potential-app); [getaibook](https://getaibook.com/news/gpt-6-intelligent-ui-rollout-chatgpt/)
- Intelligent UI: not offered through the API (API users get GPT-6 models without the renderer); OpenAI has not detailed how it decides between a visual layout and plain text and says it is still refining this. [S] — [eesel explainer](https://www.eesel.ai/blog/chatgpt-intelligent-ui); [TechRepublic](https://www.techrepublic.com/article/news-gpt-6-intelligent-ui-charts-forms/)
- Intelligent UI (teardown): the model sometimes writes icon names that may not exist in the 834-symbol sprite; the model's output needed frequent parser recovery in the sample. [V-3P] — [ANALYSIS.md](https://github.com/Disdjj/intelligent-ui-demo/blob/main/ANALYSIS.md)
- June 2026 inline charts were not available in the macOS desktop app at release. [S] — [tonyreviewsthings](https://www.tonyreviewsthings.com/chatgpt-interactive-charts/)
- Canvas removal left users without version diff, standalone share URL or runnable single-file export; no successor timeline was given. [S] — [better-design](https://better-design.com/blog/chatgpt-canvas); [ai-toolbox](https://www.ai-toolbox.co/chatgpt-management-and-productivity/how-to-use-chatgpt-canvas-guide-2026)
- Agent Builder was shut down about 14 months after launch; ChatKit apps that relied on hosted Agent Builder workflows need their own backend. [S] — [Chip Dispatch](https://chipdispatch.com/articles/openai-kills-agent-builder-14-months-after-launch); [reflektlab migration guide](https://reflektlab.ai/blog/openai-agent-builder/)
- Sites can only be hosted by OpenAI, with no API or CLI publishing path. [S] — [display.dev](https://display.dev/blog/what-is-chatgpt-sites)
- Security findings listed under Question 6 (cross-app context poisoning; HTML-preview sandbox escape). OpenAI's own documentation says Lockdown Mode does not prevent prompt injections in processed content and does not guarantee exfiltration cannot happen. [S] — [Check Point Research](https://research.checkpoint.com/2026/chatgpt-lockdown-mode-bypass-phishing-malware-delivery-and-silent-data-exfiltration/)

### Inferences
- For a team comparing against a fixed-catalog platform, the practical weaknesses of OpenAI's approach are: no guarantee that displayed numbers come from source data (Intelligent UI), no stable long-lived view object, and frequent surface changes that break integrations.
- The practical strengths are progressive streaming, a very large component library, and a third-party UI standard (MCP Apps) that also runs in Claude, VS Code and Goose.

### Gaps
- No major-press (The Verge, InfoQ) or Simon Willison commentary on Intelligent UI could be retrieved; criticism cited here comes from smaller blogs and forum threads.
- No measured error rates for generated charts or interfaces were found.
- No user-research or adoption numbers for plugins with UI were found.

## 8. Recent (2026) changes: releases, deprecations, convergence with MCP Apps

### Takeaway
2026 brought convergence on the MCP Apps standard for third-party UI and a first-party generated-UI system (Intelligent UI), while several earlier surfaces were retired: Canvas (May), ChatGPT agent (by September), and Agent Builder (November 30). ChatKit and the widget bridge survive.

### Cited Findings
- 2025-11-21: MCP Apps proposed (SEP-1865), building on MCP-UI and the OpenAI Apps SDK; the MCP team says it partnered with OpenAI and MCP-UI. [V] — [MCP blog](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/)
- 2026-01-26: MCP Apps announced as an official MCP extension, status Stable, extension id `io.modelcontextprotocol/ui`; supported clients listed as Claude (web and desktop), Goose, VS Code Insiders, and ChatGPT "rolling out starting this week". [V] — [MCP blog](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/); [MCP Apps spec](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- The spec's rationale contrasts its single `visibility` field with OpenAI's two-field approach (`widgetAccessible` and `visibility`). [V] — [MCP Apps spec](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
- 2026-05-28: Canvas removed from GPT-5.5 Instant and GPT-5.5 Thinking; replaced by inline writing and code blocks. [S] — [krasa.ai news](https://www.krasa.ai/news/openai-gpt-5-5-instant-writing-coding-blocks-canvas-removed-may-2026)
- 2026-06-03: developers notified that Agent Builder would shut down. 2026-11-30: Agent Builder shut down; migration targets are the Agents SDK or ChatGPT Workspace Agents; ChatKit remains available with a custom (self-hosted) integration. [S] — [OpenAI: Agent Builder retirement](https://developers.openai.com/api/docs/guides/agent-builder); [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)
- Secondary sources add that the Evals platform and the reusable prompts API (`/v1/prompts`) ended on the same date. [S] — [hidekazu-konishi.com](https://hidekazu-konishi.com/entry/openai_agent_builder_evals_and_reusable_prompts_shutdown.html)
- 2026-06-08: interactive charts in ordinary answers. [S] — [Momentic](https://momenticmarketing.com/seo-news/1780944490-635039.md)
- 2026-07-09: ChatGPT Work launched; Sites entered public beta; apps renamed "plugins" and the App Directory became the Plugin Directory (date from secondary sources). [S] — [andrew.ooo](https://andrew.ooo/answers/what-is-chatgpt-work-openai-agent-july-2026/); [reflektlab](https://reflektlab.ai/blog/chatgpt-apps/)
- Rename details confirmed in a third-party framework's pull request (opened 2026-09-15, merged 2026-10-02): OpenAI's docs use "ChatGPT plugins"; `/apps-sdk` redirects to `/plugins`; "Apps SDK" no longer appears in the docs export; a plugin is "skills, MCP servers, and optional UI" published to a directory shared by ChatGPT and Codex; the `window.openai` API and the MCP Apps contract are unchanged; package and repo names (`@openai/apps-sdk-ui`, `openai-apps-sdk-examples`) keep the old name. [V] — [alpic-ai/skybridge PR #1092](https://github.com/alpic-ai/skybridge/pull/1092)
- By 2026-09-10 (one source): ChatGPT agent is "no longer available"; OpenAI's help page points to ChatGPT Work for multi-step tasks and to the cloud browser for supported browser workflows. [S] — [OpenAI help: ChatGPT agent](https://help.openai.com/en/articles/11752874-chatgpt-agent); [eesel: ChatGPT agents in 2026](https://www.eesel.ai/blog/chatgpt-agents)
- 2026-10-07: GPT-6 with Intelligent UI; Plus, Pro, Business and Enterprise on day one and Free and Go from the next day (one source); applies to the Chat experience, with models behind Work and Codex unchanged. [S] — [TechCrunch](https://techcrunch.com/2026/10/07/chatgpt-is-getting-a-lot-more-visual-with-the-launch-of-a-new-interface/?type=AI); [cellcog](https://cellcog.ai/blog/gpt-6-intelligent-ui/)
- 2026-10-08: third parties published reverse-engineering write-ups and an open-source reimplementation (`open-intelligent-ui`, built on OpenUI's own markup, not OpenAI's). [V] for the publication date — [thesysdev/openui PR #1330](https://github.com/thesysdev/openui/pull/1330); details [S] — [note.com write-up](https://note.com/humble_bobcat51/n/n03a6f27a7fbb?hl=en)

### Inferences
- Third-party UI in ChatGPT has converged on MCP Apps as the portable base with a shrinking set of ChatGPT-only extensions (checkout, modals, file selection, saved widget state). A widget built to the standard should also run in other MCP Apps hosts.
- First-party generated UI went the opposite way: a closed, proprietary pipeline with no public spec, SDK or API.
- "AgentKit" as a product family is effectively reduced to ChatKit plus the Agents SDK; notes that describe Agent Builder as the way to produce ChatKit widgets are obsolete.

### Gaps
- The exact date and official wording of the apps-to-plugins rename were not confirmed on an OpenAI page. A Wikipedia snippet claiming apps were "discontinued in August 2026" conflicts with every other source and was not verified; it should not be used.
- The fetched MCP Apps spec summary dates the OpenAI Apps SDK launch to "November 2025", while the Apps SDK was introduced at OpenAI DevDay in October 2025 (background knowledge, not re-verified here); the report writer should cite the launch only as "autumn 2025" unless checked.
- Whether Intelligent UI and plugin widgets interoperate (e.g. a plugin supplying data to a generated view) is suggested by `GenUI.runPluginTool` in the teardown but not documented.
- Hosts that could not be opened and whose facts are therefore search-summary only: `openai.com`, `help.openai.com`, `developers.openai.com`, `learn.chatgpt.com`, `community.openai.com`, `openai.github.io`, `techcrunch.com`, `www.techrepublic.com`, `www.openui.com`, `www.eesel.ai`, `xiaohu.ai`, `sunpeak.ai`, `arxiv.org` (not attempted directly).
