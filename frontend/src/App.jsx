import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from './api.js';
import { useToast } from './utils.js';

import StatsPanel from './components/StatsPanel.jsx';
import TaskBoard from './components/TaskBoard.jsx';
import FilterBar from './components/FilterBar.jsx';
import TaskModal from './components/TaskModal.jsx';
import CreateTaskModal from './components/CreateTaskModal.jsx';
import ChatWidget from './components/ChatWidget.jsx';
import './index.css';

// ─── Toast Container ───────────────────────────
function ToastContainer({ toasts }) {
  return (
    <div className="toast-container">
      {toasts.map(t => (
        <div key={t.id} className={`toast toast-${t.type}`}>{t.message}</div>
      ))}
    </div>
  );
}

// ─── Sidebar Nav ───────────────────────────────
const NAV_ITEMS = [
  { id: 'board', icon: '📋', label: 'Task Board' },
  { id: 'focus', icon: '🎯', label: 'Focus Today' },
  { id: 'overdue', icon: '⚠️', label: 'Overdue' },
];

function Sidebar({ activeView, onViewChange }) {
  return (
    <aside className="app-sidebar">
      <div style={{ padding: '0 16px 20px' }}>
        <div className="sidebar-label">Navigation</div>
        {NAV_ITEMS.map(item => (
          <button
            key={item.id}
            id={`nav-${item.id}-btn`}
            className={`sidebar-nav-item${activeView === item.id ? ' active' : ''}`}
            onClick={() => onViewChange(item.id)}
          >
            <span className="nav-icon">{item.icon}</span>
            {item.label}
          </button>
        ))}
      </div>

      <div style={{ padding: '0 16px', borderTop: '1px solid var(--border)', paddingTop: 20 }}>
        <div className="sidebar-label">Quick Tips</div>
        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', lineHeight: 1.7, padding: '0 12px' }}>
          💬 Use the AI chat to manage tasks naturally<br/>
          📱 Connect via Telegram for on-the-go access<br/>
          🤖 Daily briefings sent automatically at 9 AM
        </div>
      </div>
    </aside>
  );
}

// ─── Main App ──────────────────────────────────
export default function App() {
  const [tasks, setTasks] = useState([]);
  const [stats, setStats] = useState(null);
  const [loadingTasks, setLoadingTasks] = useState(true);
  const [loadingStats, setLoadingStats] = useState(true);
  const [selectedTask, setSelectedTask] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [activeView, setActiveView] = useState('board');
  const [searchQuery, setSearchQuery] = useState('');
  const [filters, setFilters] = useState({ status: '', priority: '', assigned_to: '' });
  const [searching, setSearching] = useState(false);
  const { toasts, addToast } = useToast();
  const searchTimeout = useRef(null);
  const refreshInterval = useRef(null);

  // ─── Data fetching ───────────────────────────
  const fetchStats = useCallback(async () => {
    try {
      const data = await api.getStats();
      setStats(data);
      setLoadingStats(false);
    } catch (e) {
      console.error('Stats error:', e);
      setLoadingStats(false);
    }
  }, []);

  const fetchTasks = useCallback(async (view = activeView, query = searchQuery, f = filters) => {
    setLoadingTasks(true);
    try {
      let data;
      if (query.trim()) {
        data = await api.searchTasks(query);
        setSearching(false);
      } else if (view === 'overdue') {
        data = await api.getOverdueTasks();
      } else if (view === 'focus') {
        data = await api.getFocusTasks();
      } else {
        data = await api.getTasks({
          status: f.status || undefined,
          priority: f.priority || undefined,
          assigned_to: f.assigned_to || undefined,
        });
      }
      setTasks(data);
    } catch (e) {
      console.error('Tasks fetch error:', e);
      addToast('Failed to load tasks. Is the backend running?', 'error');
    } finally {
      setLoadingTasks(false);
    }
  }, [activeView, searchQuery, filters, addToast]);

  const refresh = useCallback(() => {
    fetchTasks(activeView, searchQuery, filters);
    fetchStats();
  }, [fetchTasks, fetchStats, activeView, searchQuery, filters]);

  // Initial load + polling every 30s
  useEffect(() => {
    refresh();
    refreshInterval.current = setInterval(refresh, 30000);
    return () => clearInterval(refreshInterval.current);
  }, []);

  // Re-fetch when view, filters change
  useEffect(() => {
    fetchTasks(activeView, searchQuery, filters);
  }, [activeView, filters]);

  // Debounced search
  useEffect(() => {
    if (searchTimeout.current) clearTimeout(searchTimeout.current);
    if (searchQuery.trim()) {
      setSearching(true);
      searchTimeout.current = setTimeout(() => {
        fetchTasks(activeView, searchQuery, filters);
      }, 500);
    } else {
      fetchTasks(activeView, '', filters);
    }
    return () => clearTimeout(searchTimeout.current);
  }, [searchQuery]);

  const handleTaskClick = useCallback(async (task) => {
    try {
      // Fetch full task with history
      const full = await api.getTask(task.id);
      setSelectedTask(full);
    } catch {
      setSelectedTask(task);
    }
  }, []);

  const getViewTitle = () => {
    if (searchQuery) return `Search: "${searchQuery}"`;
    if (activeView === 'focus') return '🎯 Focus Today';
    if (activeView === 'overdue') return '⚠️ Overdue Tasks';
    return '📋 Task Board';
  };

  return (
    <div className="app-layout">
      {/* Header */}
      <header className="app-header">
        <div className="logo">
          <div className="logo-icon">🚀</div>
          <span className="logo-text">AI-TaskPilot</span>
        </div>

        {/* Search */}
        <div className="search-input-wrapper" style={{ marginLeft: 24 }}>
          <span className="search-icon">🔍</span>
          <input
            id="global-search-input"
            className="search-input"
            placeholder="Search tasks..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            aria-label="Search tasks"
          />
        </div>

        {/* Header Actions */}
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 10, alignItems: 'center' }}>
          <button
            id="refresh-btn"
            className="btn btn-secondary btn-sm"
            onClick={refresh}
            aria-label="Refresh tasks"
            title="Refresh"
          >
            ↻ Refresh
          </button>
          <button
            id="create-task-btn"
            className="btn btn-primary"
            onClick={() => setShowCreate(true)}
            aria-label="Create new task"
          >
            + New Task
          </button>
        </div>
      </header>

      {/* Sidebar */}
      <Sidebar activeView={activeView} onViewChange={(v) => {
        setActiveView(v);
        setSearchQuery('');
      }} />

      {/* Main Content */}
      <main className="app-main">
        {/* Stats */}
        <StatsPanel stats={stats} loading={loadingStats} />

        {/* View Header + Filters */}
        <div className="section-header">
          <h1 className="section-title">{getViewTitle()}</h1>
          {activeView === 'board' && !searchQuery && (
            <FilterBar filters={filters} onChange={setFilters} />
          )}
        </div>

        {/* Task Board */}
        {activeView === 'board' && !searchQuery ? (
          <TaskBoard
            tasks={tasks}
            onTaskClick={handleTaskClick}
            loading={loadingTasks}
          />
        ) : (
          /* List view for search/focus/overdue */
          <div>
            {loadingTasks ? (
              <div className="empty-state">
                <div className="loading-dots"><span/><span/><span/></div>
              </div>
            ) : tasks.length === 0 ? (
              <div className="empty-state">
                <div className="empty-state-icon">
                  {activeView === 'overdue' ? '🎉' : '📭'}
                </div>
                <div className="empty-state-text">
                  {activeView === 'overdue' ? 'No overdue tasks! Great job! 🎉' :
                   activeView === 'focus' ? 'No urgent tasks right now' :
                   'No tasks found'}
                </div>
              </div>
            ) : (
              <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))' }}>
                {tasks.map(task => (
                  <div
                    key={task.id}
                    id={`list-task-${task.id}`}
                    style={{
                      background: 'var(--bg-card)',
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-md)',
                      padding: 16,
                      cursor: 'pointer',
                      transition: 'var(--transition)',
                    }}
                    onClick={() => handleTaskClick(task)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={e => e.key === 'Enter' && handleTaskClick(task)}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                      <span className="task-card-id">#{task.id}</span>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <span className={`badge badge-${task.priority}`}>{task.priority}</span>
                        <span className={`badge badge-${task.status}`}>{task.status}</span>
                      </div>
                    </div>
                    <div className="task-card-title">{task.title}</div>
                    <div className="task-card-meta" style={{ marginTop: 8 }}>
                      {task.assigned_to && <span className="assignee-chip">👤 {task.assigned_to}</span>}
                      {task.due_date && <span className="assignee-chip">📅 {task.due_date}</span>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>

      {/* Modals */}
      {selectedTask && (
        <TaskModal
          task={selectedTask}
          onClose={() => setSelectedTask(null)}
          onUpdated={() => { refresh(); setSelectedTask(null); }}
          addToast={addToast}
        />
      )}

      {showCreate && (
        <CreateTaskModal
          onClose={() => setShowCreate(false)}
          onCreated={() => { refresh(); }}
          addToast={addToast}
        />
      )}

      {/* AI Chat Widget */}
      <ChatWidget />

      {/* Toasts */}
      <ToastContainer toasts={toasts} />
    </div>
  );
}
