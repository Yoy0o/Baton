import { useEffect, useState } from 'react';
import { api, type RowsPage, type RowsQuery } from '../../api';

/** 结果不可变：同一个结果、同样的筛选条件，取过一次就缓存。 */
const cache = new Map<string, RowsPage>();

export interface RowsState {
  page: RowsPage | null;
  error: string | null;
  retry: () => void;
}

/**
 * 视图里的表格和点位图按引用读数据（视图规范 V3.5）：筛选、排序在服务端做，与平台算指标时是同一套语义。
 * 结果过期（默认保存 24 小时）后这里会失败，由组件显示“数据读不到了”，指标和图表不受影响。
 */
export function useRows(resultId: string, query: RowsQuery): RowsState {
  const key = `${resultId}|${JSON.stringify(query)}`;
  const [page, setPage] = useState<RowsPage | null>(() => cache.get(key) ?? null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const hit = cache.get(key);
    setError(null);
    setPage(hit ?? null);
    if (hit) return;
    let alive = true;
    api
      .resultRows(resultId, query)
      .then((p) => {
        cache.set(key, p);
        if (alive) setPage(p);
      })
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
    };
    // query 已经体现在 key 里
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, attempt]);

  return { page, error, retry: () => setAttempt((n) => n + 1) };
}

/** 文字的大致宽度（以汉字为 1）：用来给类别名留位置、判断标签放不放得下。 */
export function visualLength(text: string): number {
  let n = 0;
  for (const ch of text) n += ch.charCodeAt(0) > 0x2e7f ? 1 : 0.56;
  return n;
}

export function truncate(text: string, max: number): string {
  if (visualLength(text) <= max) return text;
  let out = '';
  let n = 0;
  for (const ch of text) {
    n += ch.charCodeAt(0) > 0x2e7f ? 1 : 0.56;
    if (n > max - 1) break;
    out += ch;
  }
  return `${out}…`;
}

/** 中间省略：保留开头和结尾。地址、编号这类名字往往靠结尾区分（“…物流园 53 号”），从尾部截断会变得一模一样。 */
export function truncateMiddle(text: string, max: number): string {
  if (visualLength(text) <= max) return text;
  const chars = [...text];
  const tailBudget = Math.floor((max - 1) * 0.45);
  let tail = '';
  let n = 0;
  for (let i = chars.length - 1; i >= 0; i--) {
    n += chars[i].charCodeAt(0) > 0x2e7f ? 1 : 0.56;
    if (n > tailBudget) break;
    tail = chars[i] + tail;
  }
  let head = '';
  n = 0;
  for (const ch of chars) {
    n += ch.charCodeAt(0) > 0x2e7f ? 1 : 0.56;
    if (n > max - 1 - tailBudget) break;
    head += ch;
  }
  return `${head.trimEnd()}…${tail.trimStart()}`;
}
