/**
 * 视图规范（docs/VIEW_SPEC.md）的固定渲染器：Agent 只给出“放什么、绑哪份数据、怎么排”，长什么样都在这里和 styles.css。
 * 一种组件一个函数；不认识的类型显示占位说明（旧版工作台打开新版规范的事件时），单个组件出错不影响其他组件。
 */
import { BarChartOutlined, CheckCircleFilled, ExclamationCircleFilled, InfoCircleFilled, ReloadOutlined, TableOutlined } from '@ant-design/icons';
import { Button, Skeleton, Table, Tooltip } from 'antd';
import { Component, useMemo, useState, type CSSProperties, type ReactNode } from 'react';
import type {
  CalloutBlock,
  ChartBlock,
  DetailBlock,
  MapBlock,
  StatBlock,
  TableBlock,
  TextBlock,
  TimelineBlock,
  UnknownBlock,
  ViewBlock,
} from '../../api';
import { formatCell, formatCompact, formatNumber } from '../../format';
import { Markdown } from '../Markdown';
import { PointMap, pointsOf } from '../PointMap';
import { ResultChip } from '../ResultChip';
import { ChartBody } from './charts';
import { useRows, type RowsState } from './data';

const TYPE_LABEL: Record<string, string> = {
  text: '说明',
  stat: '指标',
  chart: '图表',
  table: '数据',
  map: '点位',
  callout: '提示',
  detail: '明细',
  timeline: '时间线',
};
const PICK_LABEL: Record<string, string> = { max: '最大的一组', min: '最小的一组' };
const COORD_FIELDS = ['lng', 'lat', 'lon', 'longitude', 'latitude'];
const PAGE_SIZE = 10;

/** 组件外框：标题 + 数据来源（可点开原始结果）+ 组件自己的工具。 */
function Frame({ block, results, tools, children }: { block: ViewBlock | UnknownBlock; results?: string[]; tools?: ReactNode; children: ReactNode }) {
  const title = block.title || (block.type === 'text' || block.type === 'callout' ? '' : TYPE_LABEL[block.type] || '');
  return (
    <section className={`bt-vblock is-${block.width || 'full'} is-${block.type}`} aria-label={block.title || TYPE_LABEL[block.type] || block.type}>
      {(title || tools || results?.length) && (
        <header className="bt-vblock-head">
          <h3>{title}</h3>
          {results?.map((id) => <ResultChip key={id} id={id} />)}
          {tools}
        </header>
      )}
      <div className="bt-vblock-body">{children}</div>
    </section>
  );
}

/** 按引用读数据时的两种非正常状态：还在读、读不到（多半是结果过期了）。 */
function Pending({ state }: { state: RowsState }) {
  if (state.error) {
    return (
      <div className="bt-vblock-missing" role="status">
        <p>
          数据读不到了：{state.error}。结果默认保存 24 小时，过期后让 Agent 重新查询、再编排一次即可；指标和图表是编排时算好的，不受影响。
        </p>
        <Button size="small" icon={<ReloadOutlined />} onClick={state.retry}>
          重试
        </Button>
      </div>
    );
  }
  return <Skeleton active paragraph={{ rows: 4 }} title={false} />;
}

function Text({ block }: { block: TextBlock }) {
  return (
    <Frame block={block}>
      <Markdown content={String(block.content || '')} />
    </Frame>
  );
}

/** 占比的写法：不到 1% 写“<1%”，其余保留一位小数。 */
function formatRatio(ratio: number): string {
  if (ratio > 0 && ratio < 0.01) return '<1%';
  return `${Math.round(ratio * 1000) / 10}%`;
}

function Stat({ block }: { block: StatBlock }) {
  const results = [...new Set(block.items.map((it) => it.result_id))].slice(0, 3);
  return (
    <Frame block={block} results={results}>
      <dl className="bt-stats">
        {block.items.map((it, i) => {
          const computed = block.data?.items?.[i];
          const value = computed?.value ?? null;
          const hasTotal = computed !== undefined && 'total' in computed;
          const ratio = computed?.ratio ?? null;
          return (
            <div className="bt-stat" key={i}>
              <dt>{it.label}</dt>
              <dd title={value === null ? '没有可计算的数据' : formatNumber(value)}>
                <b>{formatCompact(value)}</b>
                {hasTotal && <span>/ {formatCompact(computed?.total ?? null)}</span>}
                {computed?.unit && value !== null && <span>{computed.unit}</span>}
              </dd>
              {/* 占比型指标：细条表示占了多少，百分比写在旁边（数值都由平台算出） */}
              {hasTotal && (
                <dd className="bt-stat-meter" aria-label={ratio === null ? '占比算不出来' : `占 ${formatRatio(ratio)}`}>
                  <i style={{ '--r': Math.max(0, Math.min(1, ratio ?? 0)) } as CSSProperties} />
                  <span>{ratio === null ? '—' : formatRatio(ratio)}</span>
                </dd>
              )}
              {/* 分组后取最大 / 最小：注明取到的是哪一组 */}
              {computed?.group && (
                <dd className="bt-stat-sub" title={computed.group}>
                  {PICK_LABEL[it.pick || ''] || '所在组'}：{computed.group}
                </dd>
              )}
            </div>
          );
        })}
      </dl>
    </Frame>
  );
}

function Chart({ block }: { block: ChartBlock }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <Frame
      block={block}
      results={[block.result_id]}
      tools={
        <Tooltip title={asTable ? '看图' : '看表格'}>
          <Button
            type="text"
            size="small"
            icon={asTable ? <BarChartOutlined /> : <TableOutlined />}
            aria-label={asTable ? '切换到图表' : '切换到表格'}
            aria-pressed={asTable}
            onClick={() => setAsTable(!asTable)}
          />
        </Tooltip>
      }
    >
      <ChartBody block={block} asTable={asTable} />
    </Frame>
  );
}

function DataTable({ block }: { block: TableBlock }) {
  const state = useRows(block.result_id, { where: block.where, sort_by: block.sort_by, descending: block.descending, limit: block.limit ?? 500 });
  const rows = state.page?.rows;
  const columns = useMemo(
    () =>
      (block.data?.columns || []).map((c) => {
        const numeric = typeof rows?.find((r) => r[c.field] !== null && r[c.field] !== undefined)?.[c.field] === 'number';
        return {
          key: c.field,
          dataIndex: c.field,
          title: c.unit ? `${c.label}（${c.unit}）` : c.label,
          ellipsis: true,
          align: numeric ? ('right' as const) : undefined,
          render: (v: unknown) => formatCell(v),
        };
      }),
    [block.data?.columns, rows],
  );
  return (
    <Frame block={block} results={[block.result_id]}>
      {!rows ? (
        <Pending state={state} />
      ) : (
        <>
          <Table
            size="small"
            className="bt-data-table"
            rowKey={(_, i) => String(i)}
            dataSource={rows}
            columns={columns}
            scroll={{ x: 'max-content' }}
            pagination={rows.length > PAGE_SIZE ? { pageSize: PAGE_SIZE, size: 'small', showSizeChanger: false } : false}
            locale={{ emptyText: '没有符合条件的数据' }}
          />
          <p className="bt-vblock-note">
            {rows.length < (state.page?.matched ?? 0) ? `显示前 ${rows.length} 行，符合条件的共 ${state.page?.matched} 行` : `${rows.length} 行`}
            {block.where?.length ? '（已筛选）' : ''}
          </p>
        </>
      )}
    </Frame>
  );
}

function PointsMap({ block }: { block: MapBlock }) {
  const state = useRows(block.result_id, { where: block.where });
  const rows = state.page?.rows;
  const points = useMemo(() => pointsOf(rows || []), [rows]);
  // 悬停点位时显示的标识：第一个不是坐标的字段（资产号、司机号……），平台不假设具体叫什么
  const idField = useMemo(() => Object.keys(rows?.[0] || {}).find((k) => !COORD_FIELDS.includes(k)), [rows]);
  return (
    <Frame block={block} results={[block.result_id]}>
      {!rows ? (
        <Pending state={state} />
      ) : points.length === 0 ? (
        <p className="bt-vblock-empty">没有符合条件的点位</p>
      ) : (
        <>
          <PointMap points={points} colorBy={block.color_by || null} idField={idField} label={block.title} />
          <p className="bt-vblock-note">
            {points.length} 个点位{block.data?.color_label ? `，按${block.data.color_label}着色` : ''}
            {block.where?.length ? '（已筛选）' : ''}；示意图不含底图
          </p>
        </>
      )}
    </Frame>
  );
}

const TONE = {
  info: { icon: <InfoCircleFilled />, label: '说明' },
  success: { icon: <CheckCircleFilled />, label: '正常' },
  alert: { icon: <ExclamationCircleFilled />, label: '需要处理' },
};

/** 提示条：一句要先看到的结论或提醒。语气靠图标和文字一起表达，不只靠颜色；没有黄色（琥珀色只表示写操作）。 */
function Callout({ block }: { block: CalloutBlock }) {
  const tone = TONE[block.tone || 'info'] || TONE.info;
  return (
    <section className={`bt-vblock bt-callout is-${block.width || 'full'} is-${block.tone || 'info'}`} role="note" aria-label={`${tone.label}：${block.title || ''}`}>
      <span className="bt-callout-icon" aria-hidden>
        {tone.icon}
      </span>
      <div className="bt-callout-body">
        {block.title && <h3>{block.title}</h3>}
        <p>{String(block.content || '')}</p>
      </div>
    </section>
  );
}

/** 明细卡：一个对象的字段名和值。值在编排时由平台从结果里取好，随事件保存。 */
function Detail({ block }: { block: DetailBlock }) {
  const items = block.data?.items || [];
  const matched = block.data?.matched ?? 0;
  return (
    <Frame block={block} results={[block.result_id]}>
      {items.length === 0 ? (
        <p className="bt-vblock-empty">没有符合条件的数据</p>
      ) : (
        <>
          <dl className="bt-detail">
            {items.map((it) => (
              <div key={it.field}>
                <dt>{it.label}</dt>
                <dd>
                  {it.value === null || it.value === undefined || it.value === '' ? '—' : typeof it.value === 'number' ? formatNumber(it.value) : formatCell(it.value)}
                  {it.unit && typeof it.value === 'number' && <span>{it.unit}</span>}
                </dd>
              </div>
            ))}
          </dl>
          {matched > 1 && <p className="bt-vblock-note">符合条件的共 {matched} 行，这里是第一行</p>}
        </>
      )}
    </Frame>
  );
}

/** 时间的写法：照结果里的写法取“月-日 时:分”（不换算时区，和表格里看到的一致）；不是 ISO 时间的原样显示。 */
function formatMoment(v: unknown): { day: string; clock: string } {
  const m = /^\d{4}-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(String(v ?? ''));
  if (!m) return { day: formatCell(v), clock: '' };
  return { day: `${m[1]}-${m[2]}`, clock: m[3] ? `${m[3]}:${m[4]}` : '' };
}

/** 时间线：按时间字段排好的事件。和表格一样只保存引用，打开时读结果。 */
function Timeline({ block }: { block: TimelineBlock }) {
  const state = useRows(block.result_id, { where: block.where, sort_by: block.time_field, descending: block.descending, limit: block.limit ?? 20 });
  const rows = state.page?.rows;
  return (
    <Frame block={block} results={[block.result_id]}>
      {!rows ? (
        <Pending state={state} />
      ) : rows.length === 0 ? (
        <p className="bt-vblock-empty">没有符合条件的数据</p>
      ) : (
        <>
          <ol className="bt-timeline">
            {rows.flatMap((r, i) => {
              const { day, clock } = formatMoment(r[block.time_field]);
              const note = block.note_field ? formatCell(r[block.note_field]) : '';
              const item = (
                <li key={i}>
                  <time>{clock}</time>
                  <i aria-hidden />
                  <div>
                    <strong>{formatCell(r[block.label_field]) || '—'}</strong>
                    {note && <span>{note}</span>}
                  </div>
                </li>
              );
              // 日期只在换天时写一次，单独占一行
              const newDay = i === 0 || day !== formatMoment(rows[i - 1][block.time_field]).day;
              return newDay
                ? [
                    <li key={`day-${i}`} className="is-day">
                      <time>{day}</time>
                      <i aria-hidden />
                    </li>,
                    item,
                  ]
                : [item];
            })}
          </ol>
          <p className="bt-vblock-note">
            按{block.data?.time_label || block.time_field}
            {block.descending ? '从晚到早' : '从早到晚'}
            {rows.length < (state.page?.matched ?? 0) ? `，显示前 ${rows.length} 条，符合条件的共 ${state.page?.matched} 条` : `，${rows.length} 条`}
            {block.where?.length ? '（已筛选）' : ''}
          </p>
        </>
      )}
    </Frame>
  );
}

function Unknown({ block }: { block: UnknownBlock }) {
  return (
    <Frame block={block}>
      <p className="bt-vblock-empty">当前版本的工作台不认识“{String(block.type)}”这种组件，刷新页面或升级后再看。</p>
    </Frame>
  );
}

/** 单个组件渲染出错时只影响它自己。 */
class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return <section className="bt-vblock is-full bt-vblock-empty">这个组件显示不了，其余内容不受影响。</section>;
    return this.props.children;
  }
}

export function Block({ block }: { block: ViewBlock | UnknownBlock }) {
  let body: ReactNode;
  switch (block.type) {
    case 'text':
      body = <Text block={block as TextBlock} />;
      break;
    case 'stat':
      body = <Stat block={block as StatBlock} />;
      break;
    case 'chart':
      body = <Chart block={block as ChartBlock} />;
      break;
    case 'table':
      body = <DataTable block={block as TableBlock} />;
      break;
    case 'map':
      body = <PointsMap block={block as MapBlock} />;
      break;
    case 'callout':
      body = <Callout block={block as CalloutBlock} />;
      break;
    case 'detail':
      body = <Detail block={block as DetailBlock} />;
      break;
    case 'timeline':
      body = <Timeline block={block as TimelineBlock} />;
      break;
    default:
      body = <Unknown block={block as UnknownBlock} />;
  }
  return <Boundary>{body}</Boundary>;
}
