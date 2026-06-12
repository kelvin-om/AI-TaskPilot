import { useState } from 'react';
import { formatDate, isOverdue, PRIORITY_CONFIG, STATUS_CONFIG } from '../utils.js';
import { api } from '../api.js';

export default function TaskModal({ task, onClose, onUpdated, addToast }) {
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    title: task.title,
    description: task.description || '',
    assigned_to: task.assigned_to || '',
    priority: task.priority,
    status: task.status,
    due_date: task.due_date || '',
  });

  const overdue = isOverdue(task.due_date, task.status);
  const priority = PRIORITY_CONFIG[task.priority] || PRIORITY_CONFIG.medium;
  const status = STATUS_CONFIG[task.status] || STATUS_CONFIG.todo;

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.updateTask(task.id, form);
      addToast(`Task #${task.id} updated!`, 'success');
      onUpdated();
      setEditing(false);
    } catch (e) {
      addToast(`Error: ${e.message}`, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleComplete = async () => {
    setSaving(true);
    try {
      await api.completeTask(task.id);
      addToast(`Task #${task.id} marked as Done! 🎉`, 'success');
      onUpdated();
      onClose();
    } catch (e) {
      addToast(`Error: ${e.message}`, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!confirm(`Delete task #${task.id}? This cannot be undone.`)) return;
    setSaving(true);
    try {
      await api.deleteTask(task.id);
      addToast(`Task #${task.id} deleted`, 'info');
      onUpdated();
      onClose();
    } catch (e) {
      addToast(`Error: ${e.message}`, 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        {/* Header */}
        <div className="modal-header">
          <div>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8 }}>
              <span className="task-card-id">#{task.id}</span>
              <span className={`badge badge-${task.priority}`}>{priority.emoji} {priority.label}</span>
              <span className={`badge badge-${task.status}`}>{status.emoji} {status.label}</span>
              {overdue && <span className="badge badge-urgent">⏰ Overdue</span>}
            </div>
            <h2 id="modal-title" className="modal-title">{task.title}</h2>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close modal">✕</button>
        </div>

        {editing ? (
          /* Edit Form */
          <div>
            <div className="form-group">
              <label className="form-label" htmlFor="edit-title">Title</label>
              <input id="edit-title" className="form-input" value={form.title}
                onChange={e => setForm({ ...form, title: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="edit-desc">Description</label>
              <textarea id="edit-desc" className="form-textarea" value={form.description}
                onChange={e => setForm({ ...form, description: e.target.value })} />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label" htmlFor="edit-assignee">Assigned To</label>
                <input id="edit-assignee" className="form-input" value={form.assigned_to}
                  onChange={e => setForm({ ...form, assigned_to: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="edit-due">Due Date</label>
                <input id="edit-due" type="date" className="form-input" value={form.due_date}
                  onChange={e => setForm({ ...form, due_date: e.target.value })} />
              </div>
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label" htmlFor="edit-priority">Priority</label>
                <select id="edit-priority" className="form-select" value={form.priority}
                  onChange={e => setForm({ ...form, priority: e.target.value })}>
                  <option value="low">🟢 Low</option>
                  <option value="medium">🟡 Medium</option>
                  <option value="high">🟠 High</option>
                  <option value="urgent">🔴 Urgent</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="edit-status">Status</label>
                <select id="edit-status" className="form-select" value={form.status}
                  onChange={e => setForm({ ...form, status: e.target.value })}>
                  <option value="todo">🔵 To Do</option>
                  <option value="in_progress">🟡 In Progress</option>
                  <option value="done">✅ Done</option>
                  <option value="cancelled">❌ Cancelled</option>
                </select>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
              <button className="btn btn-secondary" onClick={() => setEditing(false)}>Cancel</button>
              <button className="btn btn-primary" onClick={handleSave} disabled={saving}>
                {saving ? '⋯ Saving' : '💾 Save Changes'}
              </button>
            </div>
          </div>
        ) : (
          /* View Mode */
          <div>
            <div className="task-detail-row">
              <div className="task-detail-label">Description</div>
              <div className="task-detail-value">{task.description || <span style={{ color: 'var(--text-muted)' }}>No description</span>}</div>
            </div>
            <div className="task-detail-row">
              <div className="task-detail-label">Assigned To</div>
              <div className="task-detail-value">{task.assigned_to || '—'}</div>
            </div>
            <div className="task-detail-row">
              <div className="task-detail-label">Created By</div>
              <div className="task-detail-value">{task.created_by || '—'}</div>
            </div>
            <div className="task-detail-row">
              <div className="task-detail-label">Due Date</div>
              <div className="task-detail-value" style={overdue ? { color: '#fb7185' } : {}}>
                {formatDate(task.due_date)} {overdue && '⚠️'}
              </div>
            </div>
            <div className="task-detail-row">
              <div className="task-detail-label">Created</div>
              <div className="task-detail-value">{new Date(task.created_at).toLocaleString()}</div>
            </div>
            <div className="task-detail-row">
              <div className="task-detail-label">Last Updated</div>
              <div className="task-detail-value">{new Date(task.updated_at).toLocaleString()}</div>
            </div>
            {task.tags && (
              <div className="task-detail-row">
                <div className="task-detail-label">Tags</div>
                <div className="task-detail-value">
                  {task.tags.split(',').map(tag => (
                    <span key={tag} className="badge badge-todo" style={{ marginRight: 4 }}>{tag.trim()}</span>
                  ))}
                </div>
              </div>
            )}

            {/* History */}
            {task.history?.length > 0 && (
              <div style={{ marginTop: 20 }}>
                <h3 style={{ fontSize: '0.875rem', marginBottom: 10, color: 'var(--text-secondary)' }}>
                  📝 Change History
                </h3>
                <div className="history-list">
                  {task.history.slice(-5).reverse().map(h => (
                    <div key={h.id} className="history-item">
                      <strong>{h.field_changed}</strong>: {h.old_value || '—'} → {h.new_value}
                      <span style={{ float: 'right', color: 'var(--text-muted)', fontSize: '0.7rem' }}>
                        {new Date(h.changed_at).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Actions */}
            <div style={{ display: 'flex', gap: 10, marginTop: 24, flexWrap: 'wrap' }}>
              <button id={`edit-task-${task.id}-btn`} className="btn btn-secondary" onClick={() => setEditing(true)}>
                ✏️ Edit
              </button>
              {task.status !== 'done' && (
                <button id={`complete-task-${task.id}-btn`} className="btn btn-success" onClick={handleComplete} disabled={saving}>
                  ✅ Mark Done
                </button>
              )}
              <button id={`delete-task-${task.id}-btn`} className="btn btn-danger" onClick={handleDelete} disabled={saving}>
                🗑️ Delete
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
