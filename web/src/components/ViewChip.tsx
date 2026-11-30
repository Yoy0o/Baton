import { AppstoreOutlined, RightOutlined } from '@ant-design/icons';
import { Tooltip } from 'antd';
import { useWorkbench } from '../context';

/** 对话里的视图卡片：Agent 这次编排（或更新）了哪个视图，点击在工作区“视图”页签打开。 */
export function ViewCard({ viewId, title, blocks }: { viewId: string; title: string; blocks: number }) {
  const { openView } = useWorkbench();
  return (
    <button type="button" className="bt-view-card" onClick={() => openView(viewId)}>
      <AppstoreOutlined className="bt-view-card-icon" />
      <span className="bt-view-card-text">
        <b>{title}</b>
        <em>视图 · {blocks} 个组件</em>
      </span>
      <span className="bt-view-card-go">
        查看
        <RightOutlined />
      </span>
    </button>
  );
}

/** 执行过程里编排步骤后面的小入口。 */
export function ViewLink({ viewId }: { viewId: string }) {
  const { openView } = useWorkbench();
  return (
    <Tooltip title="在工作区查看这个视图">
      <button
        type="button"
        className="bt-result-chip"
        onClick={(e) => {
          e.stopPropagation(); // 在可折叠的步骤标题里时，不要顺带折叠/展开
          openView(viewId);
        }}
      >
        <AppstoreOutlined />
        <span>视图</span>
      </button>
    </Tooltip>
  );
}
