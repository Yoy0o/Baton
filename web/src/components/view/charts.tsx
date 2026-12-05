/**
 * 图表：视图规范（docs/VIEW_SPEC.md V4.3）的 chart 组件。规范只说“比较 / 变化 / 占比 / 分布”，画成什么样在这里定：
 * - bar           比较各类别 → 水平排序条，数值写在条的末端；按时间分桶时（bucket）改画成按先后排列的柱；
 * - line          随有序类别的变化 → 折线，十字准线读数；
 * - share         占比 → 分段条而不是饼图：各部分在同一条基线上，份额相近时也比得出来，每段写上占比，图例写名称和数值；
 * - distribution  一个数值字段的分布 → 按区间从小到大排列的柱（直方图）。
 * 多系列（series_by）：条和柱画成堆叠（段与段之间留 2px 底色），折线画成多条线；系列用数据分类色板区分，并且总有图例。
 * 颜色只表示类别，不重复表示大小；文字一律用文字色，不用系列色。每张图都能切到表格看全部数值。
 */
import { Tooltip } from 'antd';
import { useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';
import type { ChartBlock, ChartPoint } from '../../api';
import { formatCompact, formatNumber } from '../../format';
import { useElementWidth } from '../../hooks';
import { DATA_OTHER } from '../../theme';
import { colorMap } from '../PointMap';
import { truncate, truncateMiddle, visualLength } from './data';

const OTHER = '其他'; // 平台把超出上限的类别 / 系列合并成的一类（results.py 的 OTHER_LABEL）：始终用中性灰

function withUnit(value: number | null, unit?: string): string {
  return value === null ? '—' : `${formatNumber(value)}${unit ? ` ${unit}` : ''}`;
}

/** 类别 → 颜色：与点位图同一个取色规则（类别名排序后依次取色板），同一份视图里同一个类别在各处是同一种颜色。 */
function useColors(names: string[] | undefined): (name: string) => string {
  const map = useMemo(() => colorMap((names || []).filter((n) => n !== OTHER)), [names]);
  return (name: string) => (name === OTHER ? DATA_OTHER : map.get(name) || DATA_OTHER);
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

interface MultiReadoutProps {
  point: ChartPoint;
  names: string[];
  colorOf: (name: string) => string;
  unit?: string;
  /** 堆叠的条 / 柱只列出画出来的段（数值大于 0 的系列）；折线上 0 也是一个点，照列 */
  stacked?: boolean;
}

/** 多系列的读数：类别和它的数值在第一行，下面每个系列一行（色块 + 名称 + 数值）。 */
function MultiReadout({ point, names, colorOf, unit, stacked }: MultiReadoutProps) {
  return (
    <span className="bt-chart-tip is-multi">
      <span className="bt-chart-tip-head">
        <b>{withUnit(point.value, unit)}</b>
        <span>{point.label}</span>
      </span>
      {names.map((name, i) => {
        const v = point.parts?.[i] ?? null;
        return v === null || (stacked && v <= 0) ? null : (
          <span className="bt-chart-tip-row" key={name}>
            <i aria-hidden style={{ background: colorOf(name) }} />
            <span>{name}</span>
            <b>{formatNumber(v)}</b>
          </span>
        );
      })}
    </span>
  );
}

/** 系列图例：两个以上系列时总是有，类别不只靠颜色区分。 */
function Legend({ names, colorOf, label }: { names: string[]; colorOf: (name: string) => string; label?: string }) {
  return (
    <ul className="bt-share-legend" aria-label={label ? `按${label}分系列` : '系列'}>
      {names.map((name) => (
        <li key={name} style={{ '--c': colorOf(name) } as CSSProperties}>
          <i aria-hidden />
          <span>{name}</span>
        </li>
      ))}
    </ul>
  );
}

const stackTotal = (s: ChartPoint): number => (s.parts || []).reduce<number>((sum, v) => sum + Math.max(0, v ?? 0), 0);

// ------------------------------------------------------------------ 比较：水平排序条（多系列时堆叠）

function BarChart({ series, unit, names, colorOf }: { series: ChartPoint[]; unit?: string; names?: string[]; colorOf: (name: string) => string }) {
  const max = Math.max(0, ...series.map((s) => (names ? stackTotal(s) : (s.value ?? 0))));
  // 类别名这一列的宽度按最长的名字留，最多 12 个汉字宽；再长的截断，完整名字在悬停读数和表格里
  const labelWidth = Math.min(12, Math.max(2, ...series.map((s) => visualLength(s.label))));
  return (
    <ol className="bt-bars" style={{ '--label-w': `${labelWidth + 0.5}em` } as CSSProperties}>
      {series.map((s) => {
        const length = names ? stackTotal(s) : (s.value ?? 0);
        const ratio = max > 0 && length > 0 ? length / max : 0;
        const tip = names ? <MultiReadout point={s} names={names} colorOf={colorOf} unit={unit} stacked /> : <Readout point={s} unit={unit} />;
        return (
          <Tooltip key={s.label} title={tip} mouseEnterDelay={0.05} placement="top">
            <li className="bt-bar-row" tabIndex={0}>
              <span className="bt-bar-label">{truncateMiddle(s.label, 12)}</span>
              <span className="bt-bar-track">
                {names ? (
                  <span className="bt-bar-stack" style={{ '--r': ratio } as CSSProperties}>
                    {names.map((name, i) =>
                      (s.parts?.[i] ?? 0) > 0 ? <i key={name} style={{ flexGrow: s.parts?.[i] ?? 0, background: colorOf(name) }} /> : null,
                    )}
                  </span>
                ) : (
                  <i className={`bt-bar ${s.label === OTHER ? 'is-other' : ''} ${ratio > 0 ? 'is-pos' : ''}`} style={{ '--r': ratio } as CSSProperties} />
                )}
                <b className="bt-bar-value">{formatNumber(s.value)}</b>
              </span>
            </li>
          </Tooltip>
        );
      })}
    </ol>
  );
}

// ------------------------------------------------------------------ 有先后的横轴：折线（变化）和柱（时间分桶、分布）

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
const COLUMN_MAX = 24; // 柱最宽 24px：槽再宽也不撑满，留白比粗柱好读
const GAP = 2; // 相邻的柱、堆叠的段之间留 2px 底色

/** 柱的一段：只有最上面一段的顶端是圆角，靠基线的一端是直角。 */
function columnPath(x: number, top: number, w: number, bottom: number, round: boolean): string {
  const r = round ? Math.min(4, w / 2, Math.max(0, bottom - top)) : 0;
  return `M${x},${bottom} V${top + r} Q${x},${top} ${x + r},${top} H${x + w - r} Q${x + w},${top} ${x + w},${top + r} V${bottom} Z`;
}

interface XYProps {
  series: ChartPoint[];
  unit?: string;
  valueLabel: string;
  mode: 'line' | 'column';
  names?: string[];
  colorOf: (name: string) => string;
}

function XYChart({ series, unit, valueLabel, mode, names, colorOf }: XYProps) {
  const ref = useRef<HTMLDivElement>(null);
  const width = useElementWidth(ref);
  const [active, setActive] = useState<number | null>(null);
  const n = series.length;

  const geo = useMemo(() => {
    // 纵轴范围：柱从 0 起（堆叠时看总高）；折线看所有画出来的点
    const drawn =
      mode === 'column'
        ? series.map((s) => (names ? stackTotal(s) : (s.value ?? 0)))
        : series.flatMap((s) => (names ? s.parts || [] : [s.value])).filter((v): v is number => v !== null);
    if (!drawn.length || width < 120) return null;
    const lo = Math.min(...drawn);
    const hi = Math.max(...drawn);
    // 折线：都是正数、而且最小值离 0 不远时从 0 起，避免把小波动画成大起大落；否则按数据范围取整
    const ticks = niceTicks(mode === 'column' || (lo >= 0 && lo <= hi * 0.6) ? 0 : lo, hi);
    const [y0, y1] = [ticks[0], ticks[ticks.length - 1]];
    const plotW = width - PAD.left - PAD.right;
    const band = plotW / n;
    const x = mode === 'column' ? (i: number) => PAD.left + band * (i + 0.5) : (i: number) => PAD.left + (n === 1 ? plotW / 2 : (i * plotW) / (n - 1));
    const y = (v: number) => PAD.top + PLOT_HEIGHT * (1 - (v - y0) / (y1 - y0 || 1));
    // 折线在空值处断开，不连过去
    const pathOf = (values: (number | null)[]) => {
      const segments: string[] = [];
      let open = false;
      values.forEach((v, i) => {
        if (v === null) {
          open = false;
          return;
        }
        segments.push(`${open ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`);
        open = true;
      });
      return segments.join(' ');
    };
    const lines =
      mode === 'line'
        ? names
          ? names.map((name, k) => ({ name, d: pathOf(series.map((s) => s.parts?.[k] ?? null)) }))
          : [{ name: '', d: pathOf(series.map((s) => s.value)) }]
        : [];
    // 横轴标签：放得下几个就标几个，等间隔取，第一个总是标。每个标签按最长的那个留位置（11px 字号）；
    // 折线的第一个标签从起点往右写，比居中的多占半个身位
    const labelPx = Math.max(...series.map((s) => visualLength(truncate(s.label, 7)))) * 11;
    const room = Math.max(2, Math.floor(plotW / (labelPx * (mode === 'line' ? 1.5 : 1) + 14)));
    const every = Math.max(1, Math.ceil(n / room));
    const barW = Math.max(1, Math.min(COLUMN_MAX, band - GAP));
    return { ticks, x, y, plotW, band, barW, lines, every, base: y(y0) };
  }, [series, names, mode, width, n]);

  const last = n - 1;
  const pick = (e: PointerEvent<SVGSVGElement>) => {
    if (!geo) return;
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left - PAD.left;
    const i = mode === 'column' ? Math.floor(px / geo.band) : n === 1 ? 0 : Math.round((px / geo.plotW) * last);
    setActive(Math.max(0, Math.min(last, i)));
  };
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault();
    setActive((cur) => Math.max(0, Math.min(last, (cur ?? last) + (e.key === 'ArrowLeft' ? -1 : 1))));
  };

  const point = active !== null ? series[active] : null;
  const dense = n > 16 || !!names; // 点多、线多时不逐点画标记，只画读数处和末端
  // 读数框贴着读数处的最高点
  const peak = point ? (mode === 'column' ? (names ? stackTotal(point) : (point.value ?? 0)) : Math.max(...(names ? point.parts || [] : [point.value]).map((v) => v ?? -Infinity))) : 0;
  return (
    <div
      ref={ref}
      className="bt-line"
      tabIndex={0}
      role="img"
      aria-label={`${valueLabel}，${n} 个${mode === 'column' ? '柱' : '点'}${names ? `，${names.length} 个系列` : ''}；用左右方向键逐个读数`}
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
              <text key={i} className="bt-tick" x={geo.x(i)} y={PAD.top + PLOT_HEIGHT + 17} textAnchor={mode === 'line' && i === 0 ? 'start' : 'middle'}>
                {truncate(s.label, 7)}
              </text>
            ) : null,
          )}
          {mode === 'column' && active !== null && (
            <rect className="bt-col-band" x={PAD.left + geo.band * active} y={PAD.top} width={geo.band} height={PLOT_HEIGHT} />
          )}
          {mode === 'line' && active !== null && <line className="bt-crosshair" x1={geo.x(active)} x2={geo.x(active)} y1={PAD.top} y2={PAD.top + PLOT_HEIGHT} />}

          {mode === 'column' &&
            series.map((s, i) => {
              const left = geo.x(i) - geo.barW / 2;
              if (!names) {
                const v = s.value ?? 0;
                return v > 0 ? <path key={i} className="bt-col" d={columnPath(left, Math.min(geo.y(v), geo.base - 1), geo.barW, geo.base, true)} /> : null;
              }
              // 堆叠：从基线往上一段一段叠，段与段之间留 2px 底色
              let acc = 0;
              const shown = names.map((name, k) => ({ name, v: Math.max(0, s.parts?.[k] ?? 0) })).filter((part) => part.v > 0);
              return shown.map((part, k) => {
                const bottom = geo.y(acc) - (k > 0 ? GAP : 0);
                acc += part.v;
                const top = Math.min(geo.y(acc), bottom - 1);
                return <path key={`${i}:${part.name}`} d={columnPath(left, top, geo.barW, bottom, k === shown.length - 1)} style={{ fill: colorOf(part.name) }} />;
              });
            })}

          {geo.lines.map((l) => (
            <path key={l.name} className="bt-line-path" d={l.d} style={l.name ? { stroke: colorOf(l.name) } : undefined} />
          ))}
          {mode === 'line' &&
            (names ? names.map((_, k) => series.map((s) => s.parts?.[k] ?? null)) : [series.map((s) => s.value)]).map((values, k) =>
              values.map((v, i) => {
                if (v === null) return null;
                // 前后都没有值的点连不成线，不画标记就看不见了
                const alone = (values[i - 1] ?? null) === null && (values[i + 1] ?? null) === null;
                const marked = i === active || alone || (!dense && !names) || (!names && i === last);
                return marked ? (
                  <circle
                    key={`${k}:${i}`}
                    className={`bt-line-dot ${i === active ? 'is-active' : ''}`}
                    cx={geo.x(i)}
                    cy={geo.y(v)}
                    r={i === active ? 5 : 4}
                    style={names ? { fill: colorOf(names[k]) } : undefined}
                  />
                ) : null;
              }),
            )}
        </svg>
      )}
      {geo && point && active !== null && (
        <div
          className={`bt-line-readout ${geo.x(active) > width * 0.6 ? 'is-left' : ''} ${names ? 'is-multi' : ''}`}
          style={{ left: geo.x(active), top: names || !Number.isFinite(peak) ? PAD.top : Math.max(PAD.top, geo.y(peak) - 12) }}
        >
          {names ? (
            <MultiReadout point={point} names={names} colorOf={colorOf} unit={unit} stacked={mode === 'column'} />
          ) : (
            <Readout point={point} unit={unit} />
          )}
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
  const { series, group_label, value_label, unit, series_names } = block.data;
  const total = block.kind === 'share' ? series.reduce((sum, s) => sum + Math.max(0, s.value ?? 0), 0) : 0;
  return (
    <div className="bt-series-scroll">
      <table className="bt-series-table">
        <thead>
          <tr>
            <th>{group_label}</th>
            {series_names?.map((name) => <th key={name}>{name}</th>)}
            <th>{series_names ? '合计' : unit ? `${value_label}（${unit}）` : value_label}</th>
            {total > 0 && <th>占比</th>}
          </tr>
        </thead>
        <tbody>
          {series.map((s) => (
            <tr key={s.label}>
              <td>{s.label}</td>
              {series_names?.map((name, i) => <td key={name}>{formatNumber(s.parts?.[i] ?? null)}</td>)}
              <td>{formatNumber(s.value)}</td>
              {total > 0 && <td>{percent(Math.max(0, s.value ?? 0) / total)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 图表主体。asTable 为真时显示等价的表格；数据不适合画成图时（没有数据、条 / 柱 / 占比里有负数）也退回表格。 */
export function ChartBody({ block, asTable }: { block: ChartBlock; asTable: boolean }) {
  const { series, unit, value_label, group_label, omitted, series_names, series_label, series_omitted, skipped } = block.data;
  const colorOf = useColors(series_names);
  if (!series.length) return <p className="bt-vblock-empty">没有符合条件的数据</p>;
  const negative = series.some((s) => (s.value ?? 0) < 0 || (s.parts || []).some((v) => (v ?? 0) < 0));
  const fallback = negative && block.kind !== 'line';
  const names = series_names?.length ? series_names : undefined;
  // 有先后的横轴（时间分桶、分布的区间）画成从左到右的柱；没有先后的类别画成从大到小的水平条
  const ordered = block.kind === 'distribution' || !!block.bucket;
  return (
    <>
      {asTable || fallback ? (
        <SeriesTable block={block} />
      ) : block.kind === 'share' ? (
        <ShareBar series={series} unit={unit} />
      ) : block.kind === 'line' || ordered ? (
        <XYChart series={series} unit={unit} valueLabel={value_label} mode={block.kind === 'line' ? 'line' : 'column'} names={names} colorOf={colorOf} />
      ) : (
        <BarChart series={series} unit={unit} names={names} colorOf={colorOf} />
      )}
      {names && !asTable && !fallback && <Legend names={names} colorOf={colorOf} label={series_label} />}
      <p className="bt-vblock-note">
        {block.kind === 'distribution' ? `按${group_label}分段统计${value_label}` : `按${group_label}统计${value_label}`}
        {unit ? `（${unit}）` : ''}
        {series_label ? `，再按${series_label}分系列` : ''}
        {omitted ? `，另有 ${omitted} 类没有显示` : ''}
        {series_omitted ? `，另有 ${series_omitted} 个系列没有显示` : ''}
        {skipped ? `；${skipped} 行没有${block.kind === 'distribution' ? '数值' : '时间'}，未计入` : ''}
        {fallback ? '；数值有负数，以表格显示' : ''}
      </p>
    </>
  );
}
