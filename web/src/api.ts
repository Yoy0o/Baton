/** 与 Agent 服务交互的类型与 REST 接口。事件协议见 docs/ARCHITECTURE.md 第 3.5 节。 */

export type Risk = 'read' | 'view' | 'write' | 'critical';
export type ToolKind = 'api' | 'ui' | 'builtin';
export type Row = Record<string, unknown>;

/** 字段显示名（接入规则 R6.3）：清单 fields 声明，工作台的表头、图例用它代替字段名。 */
export interface FieldMeta {
  label: string;
  unit?: string;
}

export interface SystemInfo {
  system: string;
  title: string;
  description: string;
  color: string;
  ui_title: string;
  embed_url: string | null;
  api_tools: number;
  ui_tools: { tool: string; title: string }[];
  fields?: Record<string, FieldMeta>;
}

export interface SystemMeta {
  title: string;
  ui_title: string;
  color: string;
  builtin: boolean;
}

export interface BridgeConn {
  client_id: string;
  page: string;
  tools: string[];
  titles: Record<string, string>;
  connected_at: number;
}

export type Bridges = Record<string, BridgeConn[]>;

/** 工作台视线（ADR-0015）：工作台经 workbench_state 消息上报的“用户在看什么”。 */
export interface WorkbenchSight {
  workspace_open: boolean;
  /** sys:<系统> | views | results | tools | audit */
  tab: string;
  conversation_id: string | null;
  result_id: string | null;
  view_id: string | null;
}

/** 界面上下文（GET /api/ui-context）：模型每一步看到的界面——工作台视线 + 各系统页面的概况与状态。 */
export interface UiContext {
  focus: (Omit<WorkbenchSight, 'conversation_id'> & { tab_title: string; system: string | null; view_title: string | null; updated_at: number }) | null;
  pages: Record<
    string,
    {
      title: string;
      /** 页面是否内嵌在本窗口；否则是同一用户在别处打开的页面 */
      in_window: boolean;
      visible: boolean | null;
      /** controls：接入方允许 Agent 操作的控件（接入规则 R5.12），Agent 只能按名字操作它们 */
      page: { title?: string; path?: string; visible?: boolean; controls?: { name: string; kind: string }[] };
      state: Row;
      rev: number;
      updated_at: number;
      tools: string[];
    }
  >;
  /** 写进系统提示词的原文 */
  prompt: { focus: string; pages: string };
}

/** 常用任务：来自各系统场景剧本中可单独发起的意图（GET /api/config 的 presets）。 */
export interface TaskPresetInfo {
  id: string;
  title: string;
  description: string;
  prompt: string;
  icon: string | null;
  systems: string[];
}

export interface AppConfig {
  app: { name: string; tagline: string; version: string };
  version: string;
  mode: 'rule' | 'llm';
  planner: string;
  agent_url: string;
  systems: SystemInfo[];
  systems_meta: Record<string, SystemMeta>;
  /** 合并后的字段显示名：平台自己产出的字段 + 各系统清单声明的（同名以先加载的系统为准） */
  field_labels?: Record<string, FieldMeta>;
  presets?: TaskPresetInfo[];
  load_errors: Record<string, string[]>;
  bridges: Bridges;
}

export interface ConversationMeta {
  id: string;
  title: string;
  created_at: number;
  updated_at: number;
  running: boolean;
  pending_confirm: boolean;
}

export type FeedbackValue = 'like' | 'dislike';

export interface ConversationDetail extends ConversationMeta {
  events: AgentEvent[];
  feedback: Record<string, FeedbackValue>;
}

/** 服务端推送的事件；字段随 type 变化。 */
export interface AgentEvent {
  type: string;
  conversation_id?: string | null;
  run_id?: string;
  /** 需要重放的事件才有序号（逐字输出等实时事件没有） */
  seq?: number;
  [key: string]: any;
}

export interface ToolInfo {
  name: string;
  system: string;
  system_title: string;
  color: string;
  kind: ToolKind;
  risk: Risk;
  risk_label: string;
  title: string;
  description: string;
  input_schema: { properties?: Record<string, { type?: string; description?: string; default?: unknown; enum?: unknown[] }>; required?: string[] };
  pairs_with: string | null;
}

export interface AuditEntry {
  ts: number;
  user: string;
  conversation_id: string;
  client_id: string;
  run_id: string;
  request_id: string;
  initiator: 'agent' | 'user' | 'mcp';
  tool: string;
  title: string | null;
  system: string;
  kind: ToolKind | null;
  risk: Risk | null;
  args: string;
  ok: boolean;
  error_code: string | null;
  summary: string;
  result_id: string | null;
  confirmed: boolean | null;
  duration_ms: number;
}

export type ResultType = 'table' | 'feature_collection' | 'group_plan' | 'object';

export interface GroupStat {
  group_no: number;
  size: number;
  member_ids: string[];
  centroid: [number, number];
  avg_dist_km: number;
  max_dist_km: number;
}

export interface Feature {
  type: 'Feature';
  geometry: { type: string; coordinates: number[] } | null;
  properties: Row | null;
}

export interface ResultFull {
  result_id: string;
  result_type: ResultType;
  summary: string;
  total: number | null;
  fields: string[];
  source: { tool?: string; args?: Row };
  created_at: number;
  data: { features?: Feature[]; groups?: GroupStat[]; rows?: Row[] } & Row;
  rows: Row[];
}

// ------------------------------------------------------------------ Agent 编排的视图（docs/VIEW_SPEC.md）
// view 事件里的组件 = 规范字段（Agent 给的）+ data（平台算的）。渲染器只读这些类型，不认识的组件类型显示占位说明。

export interface ViewCondition {
  field: string;
  op: string;
  value: unknown;
}

interface BlockBase {
  title?: string;
  width?: 'full' | 'half' | 'third';
}

export interface TextBlock extends BlockBase {
  type: 'text';
  content: string;
}

export interface StatBlock extends BlockBase {
  type: 'stat';
  items: { label: string; result_id: string; op: string; field?: string }[];
  data: { items: { value: number | null; unit?: string }[] };
}

export interface ChartPoint {
  label: string;
  value: number | null;
}

export interface ChartBlock extends BlockBase {
  type: 'chart';
  kind: 'bar' | 'line' | 'share';
  result_id: string;
  group_by: string;
  data: { series: ChartPoint[]; group_label: string; value_label: string; unit?: string; omitted?: number; rows: number };
}

export interface TableBlock extends BlockBase {
  type: 'table';
  result_id: string;
  where?: ViewCondition[];
  sort_by?: string;
  descending?: boolean;
  limit?: number;
  data: { columns: { field: string; label: string; unit?: string }[]; rows: number; matched: number };
}

export interface MapBlock extends BlockBase {
  type: 'map';
  result_id: string;
  color_by?: string;
  where?: ViewCondition[];
  data: { points: number; color_label?: string };
}

/** 目录之外的类型：旧版工作台打开新版规范的事件时会遇到。 */
export interface UnknownBlock extends BlockBase {
  type: string;
  [key: string]: unknown;
}

export type ViewBlock = TextBlock | StatBlock | ChartBlock | TableBlock | MapBlock;

export interface ViewAction {
  label: string;
  prompt: string;
}

export interface RowsQuery {
  where?: ViewCondition[];
  sort_by?: string;
  descending?: boolean;
  limit?: number;
}

export interface RowsPage {
  rows: Row[];
  total: number;
  matched: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  });
  if (!resp.ok) {
    let detail = `${resp.status}`;
    try {
      const body = await resp.json();
      detail = body.detail || body.message || detail;
    } catch {
      /* 非 JSON 响应 */
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  config: () => request<AppConfig>('/api/config'),
  conversations: () => request<{ items: ConversationMeta[] }>('/api/conversations').then((r) => r.items),
  conversation: (id: string) => request<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}`),
  rename: (id: string, title: string) =>
    request<ConversationMeta>(`/api/conversations/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ title }) }),
  remove: (id: string) => request<{ ok: boolean }>(`/api/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  feedback: (conversationId: string, runId: string, value: FeedbackValue | 'default') =>
    request<{ ok: boolean }>('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({ conversation_id: conversationId, run_id: runId, value }),
    }),
  tools: (clientId: string) => request<{ tools: ToolInfo[]; load_errors: Record<string, string[]> }>(`/api/tools?client=${encodeURIComponent(clientId)}`),
  audit: (conversationId?: string) =>
    request<{ entries: AuditEntry[] }>(
      `/api/audit?limit=200${conversationId ? `&conversation_id=${encodeURIComponent(conversationId)}` : ''}`,
    ).then((r) => r.entries),
  result: (id: string) => request<ResultFull>(`/api/results/${encodeURIComponent(id)}`),
  /** 按筛选、排序、行数上限读一个结果的行：视图里的表格和点位图用（筛选在服务端做，与平台算指标时同一套语义）。 */
  resultRows: (id: string, q: RowsQuery = {}) => {
    const params = new URLSearchParams({ format: 'rows' });
    if (q.where?.length) params.set('where', JSON.stringify(q.where));
    if (q.sort_by) params.set('sort_by', q.sort_by);
    if (q.descending) params.set('descending', 'true');
    if (q.limit) params.set('limit', String(q.limit));
    return request<RowsPage>(`/api/results/${encodeURIComponent(id)}?${params}`);
  },
  uiContext: (clientId: string, conversationId: string | null) =>
    request<UiContext>(
      `/api/ui-context?client=${encodeURIComponent(clientId)}${conversationId ? `&conversation_id=${encodeURIComponent(conversationId)}` : ''}`,
    ),
  uiAction: (clientId: string, conversationId: string | null, tool: string, args: Row) =>
    request<{ ok: boolean; summary?: string; message?: string; fix_hint?: string }>('/api/ui-actions', {
      method: 'POST',
      body: JSON.stringify({ client_id: clientId, conversation_id: conversationId, tool, args }),
    }),
};

export function resultGeoJsonUrl(id: string): string {
  return `/api/results/${encodeURIComponent(id)}?format=geojson`;
}
