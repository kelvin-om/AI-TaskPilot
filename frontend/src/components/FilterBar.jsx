export default function FilterBar({ filters, onChange }) {
  return (
    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
      <select
        id="filter-status"
        className="filter-select"
        value={filters.status}
        onChange={e => onChange({ ...filters, status: e.target.value })}
        aria-label="Filter by status"
      >
        <option value="">All Statuses</option>
        <option value="todo">🔵 To Do</option>
        <option value="in_progress">🟡 In Progress</option>
        <option value="done">✅ Done</option>
        <option value="cancelled">❌ Cancelled</option>
      </select>

      <select
        id="filter-priority"
        className="filter-select"
        value={filters.priority}
        onChange={e => onChange({ ...filters, priority: e.target.value })}
        aria-label="Filter by priority"
      >
        <option value="">All Priorities</option>
        <option value="urgent">🔴 Urgent</option>
        <option value="high">🟠 High</option>
        <option value="medium">🟡 Medium</option>
        <option value="low">🟢 Low</option>
      </select>

      <input
        id="filter-assignee"
        className="filter-select"
        placeholder="🔍 Assignee..."
        value={filters.assigned_to}
        onChange={e => onChange({ ...filters, assigned_to: e.target.value })}
        style={{ minWidth: 130 }}
        aria-label="Filter by assignee"
      />

      {(filters.status || filters.priority || filters.assigned_to) && (
        <button
          id="clear-filters-btn"
          className="btn btn-secondary btn-sm"
          onClick={() => onChange({ status: '', priority: '', assigned_to: '' })}
          aria-label="Clear all filters"
        >
          ✕ Clear
        </button>
      )}
    </div>
  );
}
