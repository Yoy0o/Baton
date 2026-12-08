import { EyeOutlined } from '@ant-design/icons';
import { Button, Popover } from 'antd';
import { useEffect, useState, type CSSProperties } from 'react';
import { api, type UiContext } from '../api';
import { useWorkbench } from '../context';
import { formatCell } from '../format';

const REFRESH_MS = 2000;

function ago(ts: number): string {
  const s = Math.max(0, Math.round(Date.now() / 1000 - ts));
  if (s < 5) return '刚刚';
  if (s < 60) return `${s} 秒前`;
  if (s < 3600) return `${Math.round(s / 60)} 分钟前`;
  return `${Math.round(s / 3600)} 小时前`;
}

/**
 * “Agent 看到的界面”（ADR-0015）：模型每一步拿到的界面上下文——你在看哪个页签、各系统页面上报的状态。
 * 内容直接来自 GET /api/ui-context，与写进系统提示词的是同一份；打开时定时刷新。
 */
export function AgentSight() {
  const { clientId, conversationId, systemsMeta } = useWorkbench();
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<UiContext | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    const load = () =>
      api
        .uiContext(clientId, conversationId)
        .then((d) => {
          if (!alive) return;
          setData(d);
          setError(null);
        })
        .catch((e: Error) => alive && setError(e.message));
    void load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [open, clientId, conversationId]);

  const pages = Object.entries(data?.pages ?? {});
  const content = (
    <div className="bt-sight">
      {error && <p className="bt-sight-error">读取失败：{error}</p>}
      {data && (
        <>
          <section>
            <h4>你现在看到的</h4>
            <p>{data.prompt.focus}</p>
          </section>
          {pages.map(([system, p]) => {
            const state = Object.entries(p.state);
            return (
              <section key={system} style={{ '--c': systemsMeta[system]?.color } as CSSProperties}>
                <h4>
                  <i aria-hidden />
                  {p.title}
                  <span className="bt-tool-tag">{p.visible === false ? '你现在看不到它' : p.visible ? '你正看着它' : '可见性未知'}</span>
                </h4>
                {(p.page.title || p.page.path) && (
                  <p className="bt-sight-page">
                    {p.page.title}
                    {p.page.path ? <code>{p.page.path}</code> : null}
                  </p>
                )}
                {state.length ? (
                  <dl>
                    {state.map(([k, v]) => (
                      <div key={k}>
                        <dt>{k}</dt>
                        <dd>{formatCell(v) || '—'}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="bt-panel-note">这个页面没有声明界面状态</p>
                )}
                {p.page.controls?.length && p.tools.includes('operate_page') ? (
                  <p className="bt-sight-controls">
                    <span>Agent 可以操作的控件</span>
                    {p.page.controls.map((c) => (
                      <span key={c.name} className="bt-tool-tag" title={c.kind}>
                        {c.name}
                      </span>
                    ))}
                  </p>
                ) : null}
                <p className="bt-panel-note">
                  {p.rev ? `已更新 ${p.rev} 次，最近一次在${ago(p.updated_at)}` : '页面还没有上报状态'}
                  {p.in_window ? '' : ' · 这个页面不在本窗口里'}
                </p>
              </section>
            );
          })}
          {pages.length === 0 && <p className="bt-panel-note">没有已接入的系统页面。</p>}
          <p className="bt-panel-note bt-sight-foot">
            以上内容每一步都会交给模型。页面上的其他内容，只有 Agent 调用该系统的“读取页面内容”时才会被读取；Agent 只能操作上面列出的控件，页面上别的按钮和输入框它动不了。
          </p>
        </>
      )}
      {!data && !error && <p className="bt-panel-note">读取中…</p>}
    </div>
  );

  return (
    <Popover trigger="click" placement="bottomRight" open={open} onOpenChange={setOpen} title="Agent 看到的界面" content={content}>
      <Button type="text" size="small" icon={<EyeOutlined />} title="Agent 看到的界面" aria-label="Agent 看到的界面" />
    </Popover>
  );
}
