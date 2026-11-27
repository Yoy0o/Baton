import { createContext, useCallback, useContext } from 'react';
import type { AppConfig, Bridges, FeedbackValue, FieldMeta, SystemMeta } from './api';

export interface OpenResultArgs {
  resultId: string;
  colorBy?: string | null;
  title?: string;
}

export interface WorkbenchContextValue {
  config: AppConfig | null;
  clientId: string;
  conversationId: string | null;
  systemsMeta: Record<string, SystemMeta>;
  bridges: Bridges;
  running: boolean;
  feedback: Record<string, FeedbackValue>;
  openResult: (args: OpenResultArgs) => void;
  /** 在工作区“视图”页签打开某个视图 */
  openView: (viewId: string) => void;
  send: (text: string) => void;
  regenerate: () => void;
  decide: (confirmId: string, approved: boolean) => void;
  setFeedback: (runId: string, value: FeedbackValue | null) => void;
}

export const WorkbenchContext = createContext<WorkbenchContextValue | null>(null);

export function useWorkbench(): WorkbenchContextValue {
  const ctx = useContext(WorkbenchContext);
  if (!ctx) throw new Error('WorkbenchContext 未提供');
  return ctx;
}

/** 某个系统当前是否有已接入的页面，以及页面注册了哪些界面工具。 */
export function bridgeTools(bridges: Bridges, system: string): string[] {
  return [...new Set((bridges[system] || []).flatMap((c) => c.tools))];
}

/** 工具全名（fleet__search_stops）所属的系统。 */
export function systemOf(tool?: string | null): string | undefined {
  return tool ? tool.split('__')[0] : undefined;
}

export type FieldLabeler = (field: string, system?: string) => string;

/**
 * 字段显示名（接入规则 R6.3）：知道数据来自哪个系统时先查该系统清单的 fields，
 * 否则查合并后的总表；都没有就显示字段名本身。带单位的写成“停留时长（分钟）”。
 */
export function useFieldLabel(): FieldLabeler {
  const { config } = useWorkbench();
  return useCallback(
    (field: string, system?: string) => {
      const own = system ? config?.systems.find((s) => s.system === system)?.fields?.[field] : undefined;
      const meta: FieldMeta | undefined = own ?? config?.field_labels?.[field];
      if (!meta) return field;
      return meta.unit ? `${meta.label}（${meta.unit}）` : meta.label;
    },
    [config],
  );
}
