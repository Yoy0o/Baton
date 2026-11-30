/**
 * 图表：视图规范（docs/VIEW_SPEC.md V4.3）的 chart 组件。规范只说“比较 / 变化 / 占比”，画成什么样在这里定：
 * - bar    比较各类别 → 水平排序条：一个系列一种颜色，数值写在条的末端；
 * - line   随有序类别的变化 → 折线，十字准线读数；
 * - share  占比 → 分段条而不是饼图：各部分在同一条基线上，份额相近时也比得出来，每段写上占比，图例写名称和数值。
 * 颜色只表示类别（share），不重复表示大小；文字一律用文字色，不用系列色。每张图都能切到表格看全部数值。
 */
import { Tooltip } from 'antd';
import { useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';
import type { ChartBlock, ChartPoint } from '../../api';
import { formatCompact, formatNumber } from '../../format';
import { useElementWidth } from '../../hooks';
import { DATA_OTHER } from '../../theme';
import { colorMap } from '../PointMap';
import { truncate, truncateMiddle, visualLength } from './data';

const OTHER = '其他'; // 平台把超出上限的类别合并成的一类（results.py 的 OTHER_LABEL）：始终用中性灰

function withUnit(value: number | null, unit?: string): string {
  return value === null ? '—' : `${formatNumber(value)}${unit ? ` ${unit}` : ''}`;
}

/** 悬停 / 聚焦时的读数：数值在前、加粗，类别在后。 */
function Readout({ point, unit, extra }: { point: ChartPoint; unit?: string; extra?: string }) {
  return (
    <span className="bt-chart-tip">
      <b>{withUnit(point.value, unit)}</b>
      {extra && <em>{extra}</em>}
      <span>{point.label}</span>
    </span>
  );
}

// ------------------------------------------------------------------ 比较：水平排序条

function BarChart({ series, unit }: { series: ChartPoint[]; unit?: string }) {
  const max = Math.max(0, ...series.map((s) => s.value ?? 0));
  // 类别名这一列的宽度按最长的名字留，最多 12 个汉字宽；再长的截断，完整名字在悬停读数和表格里
  const labelWidth = Math.min(12, Math.max(2, ...series.map((s) => visualLength(s.label))));
  return (
    <ol className="bt-bars" style={{ '--label-w': `${labelWidth + 0.5}em` } as CSSProperties}>
      {series.map((s) => {
        const ratio = max > 0 && s.value ? s.value / max : 0;
        return (
          <Tooltip key={s.label} title={<Readout point={s} unit={unit} />} mouseEnterDelay={0.05} placement="top">
            <li className="bt-bar-row" tabIndex={0}>
              <span className="bt-bar-label">{truncateMiddle(s.label, 12)}</span>
              <span className="bt-bar-track">
                <i className={`bt-bar ${s.label === OTHER ? 'is-other' : ''} ${ratio > 0 ? 'is-pos' : ''}`} style={{ '--r': ratio } as CSSProperties} />
                <b className="bt-bar-value">{formatNumber(s.value)}</b>
              </span>
            </li>
          </Tooltip>
        );
      })}
    </ol>
  );
}

// ------------------------------------------------------------------ 变化：折线

/** 取整的刻度：步长是 1、2、5 乘以 10 的幂，3–5 条线。 */
function niceTicks(min: number, max: number, target = 4): number[] {
  if (max <= min) return [min, min + 1];
  const raw = (max - min) / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const start = Math.floor(min / step) * step;
  const ticks: number[] = [];
  for (let v = start; v < max + step * 0.999; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  return ticks;
}

const PLOT_HEIGHT = 168;
const PAD = { top: 14, right: 18, bottom: 26, left: 46 }; // 高度包含横轴标签这一条，卡片里不会出现嵌套滚动

function LineChart({ series, unit, valueLabel }: { series: ChartPoint[]; unit?: string; valueLabel: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const width = useElementWidth(ref);
  const [active, setActive] = useState<number | null>(null);

  const geo = useMemo(() => {
    const values = series.map((s) => s.value).filter((v): v is number => v !== null);
    if (!values.length || width < 120) return null;
    const lo = Math.min(...values);
    const hi = Math.max(...values);
    // 都是正数、而且最小值离 0 不远时从 0 起，避免把小波动画成大起大落；否则按数据范围取整
    const ticks = niceTicks(lo >= 0 && lo <= hi * 0.6 ? 0 : lo, hi);
    const [y0, y1] = [ticks[0], ticks[ticks.length - 1]];
    const plotW = width - PAD.left - PAD.right;
    const x = (i: number) => PAD.left + (series.length === 1 ? plotW / 2 : (i * plotW) / (series.length - 1));
    const y = (v: number) => PAD.top + PLOT_HEIGHT * (1 - (v - y0) / (y1 - y0 || 1));
    // 空值处断开，不连过去
    const segments: string[] = [];
    let open = false;
    series.forEach((s, i) => {
      if (s.value === null) {
        open = false;
        return;
      }
      segments.push(`${open ? 'L' : 'M'}${x(i).toFixed(1)},${y(s.value).toFixed(1)}`);
      open = true;
    });
    // 横轴标签：放得下几个就标几个，等间隔取，第一个总是标
    const room = Math.max(2, Math.floor(plotW / 72));
    const every = Math.max(1, Math.ceil(series.length / room));
    return { ticks, x, y, plotW, path: segments.join(' '), every, base: y(y0) };
  }, [series, width]);

  const last = series.length - 1;
  const pick = (e: PointerEvent<SVGSVGElement>) => {
    if (!geo) return;
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    const i = series.length === 1 ? 0 : Math.round(((px - PAD.left) / geo.plotW) * last);
    setActive(Math.max(0, Math.min(last, i)));
  };
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault();
    setActive((cur) => Math.max(0, Math.min(last, (cur ?? last) + (e.key === 'ArrowLeft' ? -1 : 1))));
  };

  const point = active !== null ? series[active] : null;
  const dense = series.length > 16; // 点多时不逐点画标记，只画读数处和末端
  return (
    <div
      ref={ref}
      className="bt-line"
      tabIndex={0}
      role="img"
      aria-label={`${valueLabel}，${series.length} 个点；用左右方向键逐点读数`}
      onKeyDown={onKey}
      onFocus={() => setActive((cur) => cur ?? last)}
      onBlur={() => setActive(null)}
    >
      {geo && (
        <svg width={width} height={PAD.top + PLOT_HEIGHT + PAD.bottom} onPointerMove={pick} onPointerLeave={() => setActive(null)}>
          {geo.ticks.map((t) => (
            <g key={t}>
              <line className={t === geo.ticks[0] ? 'bt-axis' : 'bt-grid'} x1={PAD.left} x2={width - PAD.right} y1={geo.y(t)} y2={geo.y(t)} />
              <text className="bt-tick" x={PAD.left - 8} y={geo.y(t)} dy="0.32em" textAnchor="end">
                {formatCompact(t)}
              </text>
            </g>
          ))}
          {series.map((s, i) =>
            i % geo.every === 0 ? (
              <text key={i} className="bt-tick" x={geo.x(i)} y={PAD.top + PLOT_HEIGHT + 17} textAnchor={i === 0 ? 'start' : 'middle'}>
                {truncate(s.label, 7)}
              </text>
            ) : null,
          )}
          {active !== null && <line className="bt-crosshair" x1={geo.x(active)} x2={geo.x(active)} y1={PAD.top} y2={PAD.top + PLOT_HEIGHT} />}
          <path className="bt-line-path" d={geo.path} />
          {series.map((s, i) =>
            s.value !== null && (!dense || i === active || i === last) ? (
              <circle key={i} className={`bt-line-dot ${i === active ? 'is-active' : ''}`} cx={geo.x(i)} cy={geo.y(s.value)} r={i === active ? 5 : 4} />
            ) : null,
          )}
        </svg>
      )}
      {geo && point && active !== null && (
        <div
          className={`bt-line-readout ${geo.x(active) > width * 0.6 ? 'is-left' : ''}`}
          style={{ left: geo.x(active), top: point.value === null ? PAD.top : Math.max(PAD.top, geo.y(point.value) - 12) }}
        >
          <Readout point={point} unit={unit} />
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ 占比：分段条

function percent(share: number): string {
  if (share > 0 && share < 0.01) return '<1%';
  return `${share < 0.1 ? Math.round(share * 1000) / 10 : Math.round(share * 100)}%`;
}

function ShareBar({ series, unit }: { series: ChartPoint[]; unit?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const width = useElementWidth(ref);
  const parts = series.filter((s) => (s.value ?? 0) > 0) as { label: string; value: number }[];
  const total = parts.reduce((sum, s) => sum + s.value, 0);
  // 与点位图同一个取色规则：同一份视图里，同一个类别在图例和这里是同一种颜色
  const colors = useMemo(() => colorMap(parts.filter((s) => s.label !== OTHER).map((s) => s.label)), [parts]);
  const colorOf = (label: string) => (label === OTHER ? DATA_OTHER : colors.get(label) || DATA_OTHER);
  const usable = width - (parts.length - 1) * 2;
  return (
    <div className="bt-share">
      <div ref={ref} className="bt-share-bar" role="list">
        {parts.map((s) => {
          const share = s.value / total;
          const text = percent(share);
          const fits = usable * share >= visualLength(text) * 13 + 14; // 放得下才写，放不下的份额在图例旁的读数和表格里
          return (
            <Tooltip key={s.label} title={<Readout point={s} unit={unit} extra={text} />} mouseEnterDelay={0.05}>
              <span
                className={`bt-share-part ${fits ? 'has-label' : ''}`}
                role="listitem"
                tabIndex={0}
                aria-label={`${s.label}：${withUnit(s.value, unit)}，占 ${text}`}
                style={{ flexGrow: s.value, '--c': colorOf(s.label) } as CSSProperties}
              >
                {fits ? text : null}
              </span>
            </Tooltip>
          );
        })}
      </div>
      <ul className="bt-share-legend">
        {parts.map((s) => (
          <li key={s.label} style={{ '--c': colorOf(s.label) } as CSSProperties}>
            <i aria-hidden />
            <span>{s.label}</span>
            <b>{withUnit(s.value, unit)}</b>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------ 表格视图（每张图的等价物）

function SeriesTable({ block }: { block: ChartBlock }) {
  const { series, group_label, value_label, unit } = block.data;
  const total = block.kind === 'share' ? series.reduce((sum, s) => sum + Math.max(0, s.value ?? 0), 0) : 0;
  return (
    <table className="bt-series-table">
      <thead>
        <tr>
          <th>{group_label}</th>
          <th>{unit ? `${value_label}（${unit}）` : value_label}</th>
          {total > 0 && <th>占比</th>}
        </tr>
      </thead>
      <tbody>
        {series.map((s) => (
          <tr key={s.label}>
            <td>{s.label}</td>
            <td>{formatNumber(s.value)}</td>
            {total > 0 && <td>{percent(Math.max(0, s.value ?? 0) / total)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** 图表主体。asTable 为真时显示等价的表格；数据不适合画成图时（没有数据、条形 / 占比里有负数）也退回表格。 */
export function ChartBody({ block, asTable }: { block: ChartBlock; asTable: boolean }) {
  const { series, unit, value_label, group_label, omitted } = block.data;
  if (!series.length) return <p className="bt-vblock-empty">没有符合条件的数据</p>;
  const negative = series.some((s) => (s.value ?? 0) < 0);
  const fallback = negative && block.kind !== 'line';
  return (
    <>
      {asTable || fallback ? (
        <SeriesTable block={block} />
      ) : block.kind === 'line' ? (
        <LineChart series={series} unit={unit} valueLabel={value_label} />
      ) : block.kind === 'share' ? (
        <ShareBar series={series} unit={unit} />
      ) : (
        <BarChart series={series} unit={unit} />
      )}
      <p className="bt-vblock-note">
        按{group_label}统计{value_label}
        {unit ? `（${unit}）` : ''}
        {omitted ? `，另有 ${omitted} 类没有显示` : ''}
        {fallback ? '；数值有负数，以表格显示' : ''}
      </p>
    </>
  );
}
