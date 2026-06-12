import { isOverdue, relativeDateLabel, PRIORITY_CONFIG, STATUS_CONFIG } from '../utils.js';

export default function TaskCard({ task, onClick }) {
  const overdue = isOverdue(task.due_date, task.status);
  const priority = PRIORITY_CONFIG[task.priority] || PRIORITY_CONFIG.medium;
  const status = STATUS_CONFIG[task.status] || STATUS_CONFIG.todo;
  const dateLabel = relativeDateLabel(task.due_date);

  return (
    <div
      className={`task-card${overdue ? ' overdue' : ''}`}
      onClick={() => onClick(task)}
      role="button"
      tabIndex={0}
      id={`task-card-${task.id}`}
      onKeyDown={(e) => e.key === 'Enter' && onClick(task)}
      aria-label={`Task: ${task.title}`}
    >
      {/* ID + Priority */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
        <span className="task-card-id">#{task.id}</span>
        <span className={`badge badge-${task.priority}`}>
          {priority.emoji} {priority.label}
        </span>
      </div>

      {/* Title */}
      <div className="task-card-title">{task.title}</div>

      {/* Meta row */}
      <div className="task-card-meta">
        {task.assigned_to && (
          <span className="assignee-chip">
            👤 {task.assigned_to}
          </span>
        )}
        {dateLabel && (
          <span
            className="assignee-chip"
            style={overdue ? { color: '#fb7185', borderColor: 'rgba(244,63,94,0.4)' } : {}}
          >
            📅 {dateLabel}
          </span>
        )}
      </div>
    </div>
  );
}
