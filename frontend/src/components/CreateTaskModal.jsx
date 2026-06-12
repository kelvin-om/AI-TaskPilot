import { useState } from 'react';
import { api } from '../api.js';

export default function CreateTaskModal({ onClose, onCreated, addToast }) {
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    title: '',
    description: '',
    assigned_to: '',
    priority: 'medium',
    due_date: '',
    tags: '',
    created_by: 'Dashboard',
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.title.trim()) {
      addToast('Please enter a task title', 'error');
      return;
    }
    setSaving(true);
    try {
      const task = await api.createTask(form);
      addToast(`Task #${task.id} created! ✅`, 'success');
      onCreated();
      onClose();
    } catch (err) {
      addToast(`Error: ${err.message}`, 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="create-modal-title">
        <div className="modal-header">
          <h2 id="create-modal-title" className="modal-title">✨ Create New Task</h2>
          <button className="modal-close" onClick={onClose} aria-label="Close">✕</button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="new-title">Title *</label>
            <input
              id="new-title"
              className="form-input"
              placeholder="e.g. Deploy frontend to production"
              value={form.title}
              onChange={e => setForm({ ...form, title: e.target.value })}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="new-desc">Description</label>
            <textarea
              id="new-desc"
              className="form-textarea"
              placeholder="Optional details..."
              value={form.description}
              onChange={e => setForm({ ...form, description: e.target.value })}
            />
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="form-label" htmlFor="new-assignee">Assigned To</label>
              <input
                id="new-assignee"
                className="form-input"
                placeholder="e.g. John"
                value={form.assigned_to}
                onChange={e => setForm({ ...form, assigned_to: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="new-due">Due Date</label>
              <input
                id="new-due"
                type="date"
                className="form-input"
                value={form.due_date}
                onChange={e => setForm({ ...form, due_date: e.target.value })}
              />
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label className="form-label" htmlFor="new-priority">Priority</label>
              <select
                id="new-priority"
                className="form-select"
                value={form.priority}
                onChange={e => setForm({ ...form, priority: e.target.value })}
              >
                <option value="low">🟢 Low</option>
                <option value="medium">🟡 Medium</option>
                <option value="high">🟠 High</option>
                <option value="urgent">🔴 Urgent</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="new-tags">Tags</label>
              <input
                id="new-tags"
                className="form-input"
                placeholder="e.g. backend, deploy"
                value={form.tags}
                onChange={e => setForm({ ...form, tags: e.target.value })}
              />
            </div>
          </div>

          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 8 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
            <button type="submit" id="submit-create-task-btn" className="btn btn-primary" disabled={saving}>
              {saving ? '⋯ Creating...' : '✨ Create Task'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
