import TaskCard from './TaskCard.jsx';
import { STATUS_CONFIG } from '../utils.js';

const COLUMNS = [
  { key: 'todo', ...STATUS_CONFIG.todo },
  { key: 'in_progress', ...STATUS_CONFIG.in_progress },
  { key: 'done', ...STATUS_CONFIG.done },
  { key: 'cancelled', ...STATUS_CONFIG.cancelled },
];

export default function TaskBoard({ tasks, onTaskClick, loading }) {
  const grouped = COLUMNS.reduce((acc, col) => {
    acc[col.key] = tasks.filter(t => t.status === col.key);
    return acc;
  }, {});

  if (loading) {
    return (
      <div className="board-columns">
        {COLUMNS.slice(0, 3).map(col => (
          <div key={col.key} className="board-column">
            <div className="column-header">
              <div className="column-title">
                <span>{col.emoji}</span>
                <span>{col.label}</span>
              </div>
            </div>
            <div className="empty-state">
              <div className="loading-dots">
                <span/><span/><span/>
              </div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="board-columns">
      {COLUMNS.map(col => {
        const colTasks = grouped[col.key] || [];
        return (
          <div key={col.key} className="board-column" id={`column-${col.key}`}>
            <div className="column-header">
              <div className="column-title">
                <span>{col.emoji}</span>
                <span style={{ color: col.color }}>{col.label}</span>
              </div>
              <span className="column-count">{colTasks.length}</span>
            </div>

            {colTasks.length === 0 ? (
              <div className="empty-state">
                <div className="empty-state-icon">📭</div>
                <div className="empty-state-text">No tasks here</div>
              </div>
            ) : (
              colTasks.map(task => (
                <TaskCard key={task.id} task={task} onClick={onTaskClick} />
              ))
            )}
          </div>
        );
      })}
    </div>
  );
}
