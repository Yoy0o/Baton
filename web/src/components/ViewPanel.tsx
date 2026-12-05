import { AppstoreOutlined } from '@ant-design/icons';
import { Button, Empty, Select, Tooltip } from 'antd';
import { useWorkbench } from '../context';
import { formatClock } from '../format';
import type { ViewInfo } from '../store';
import { Block } from './view/blocks';

interface ViewPanelProps {
  views: ViewInfo[];
  selected: string | null;
  onSelect: (viewId: string) => void;
}

/**
 * 工作区“视图”页签：Agent 按视图规范编排的展示（docs/VIEW_SPEC.md）。
 * 这里只负责选哪一个视图、排版和追问按钮；每个组件怎么画在 view/blocks.tsx。
 */
export function ViewPanel({ views, selected, onSelect }: ViewPanelProps) {
  const { send, running } = useWorkbench();
  if (!views.length) {
    return (
      <div className="bt-panel-empty">
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={
            <>
              <div className="bt-empty-title">这次对话还没有视图</div>
              <div className="bt-empty-text">
                让 Agent “做个看板”“按小时画个图”“把这几项放在一起看”，它会用指标卡、图表、表格、点位图、明细卡、时间线把结果编排在这里。
              </div>
            </>
          }
        />
      </div>
    );
  }
  const current = views.find((v) => v.viewId === selected) ?? views[views.length - 1];
  return (
    <div className="bt-view">
      {views.length > 1 && (
        <Select
          className="bt-results-select"
          value={current.viewId}
          onChange={onSelect}
          popupMatchSelectWidth={false}
          aria-label="选择视图"
          options={views
            .slice()
            .reverse()
            .map((v) => ({
              value: v.viewId,
              label: (
                <span className="bt-result-opt">
                  <AppstoreOutlined />
                  <span className="bt-result-opt-text">{v.title}</span>
                </span>
              ),
            }))}
        />
      )}
      <header className="bt-view-head">
        <h2 className="bt-result-summary">{current.title}</h2>
        <div className="bt-result-meta">
          <span>{current.blocks.length} 个组件</span>
          <span>{formatClock(current.createdAt)} 编排</span>
          <span>数值由平台按结果计算</span>
        </div>
      </header>

      {/* key 带上编排时间：视图被更新后整份重画，组件内部的状态（翻页、切到表格）不串到新内容上 */}
      <div className="bt-view-grid" key={`${current.viewId}:${current.createdAt}`}>
        {current.blocks.map((b, i) => (
          <Block key={i} block={b} />
        ))}
      </div>

      {current.actions.length > 0 && (
        <footer className="bt-view-actions" aria-label="接下来可以">
          <span>接下来</span>
          {current.actions.map((a, i) => (
            <Tooltip key={i} title={running ? '任务执行中，稍后再试' : `发送：${a.prompt}`}>
              <Button size="small" disabled={running} onClick={() => send(a.prompt)}>
                {a.label}
              </Button>
            </Tooltip>
          ))}
        </footer>
      )}
    </div>
  );
}
