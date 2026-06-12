import { useState, useCallback } from 'react';

// ─── Toast Hook ────────────────────────────────
export function useToast() {
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((message, type = 'info') => {
    const id = Date.now();
    setToasts(prev => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 3500);
  }, []);

  return { toasts, addToast };
}

// ─── Date Helpers ──────────────────────────────
export function isOverdue(dueDate, status) {
  if (!dueDate || status === 'done' || status === 'cancelled') return false;
  return dueDate < new Date().toISOString().split('T')[0];
}

export function formatDate(dateStr) {
  if (!dateStr) return '—';
  try {
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return dateStr;
  }
}

export function relativeDateLabel(dateStr) {
  if (!dateStr) return null;
  const today = new Date().toISOString().split('T')[0];
  const tomorrow = new Date(Date.now() + 86400000).toISOString().split('T')[0];
  if (dateStr === today) return 'Today';
  if (dateStr === tomorrow) return 'Tomorrow';
  if (dateStr < today) return 'Overdue';
  return formatDate(dateStr);
}

// ─── Priority Config ───────────────────────────
export const PRIORITY_CONFIG = {
  urgent: { label: 'Urgent', color: '#fb7185', emoji: '🔴' },
  high: { label: 'High', color: '#fb923c', emoji: '🟠' },
  medium: { label: 'Medium', color: '#fbbf24', emoji: '🟡' },
  low: { label: 'Low', color: '#34d399', emoji: '🟢' },
};

export const STATUS_CONFIG = {
  todo: { label: 'To Do', emoji: '🔵', color: '#818cf8' },
  in_progress: { label: 'In Progress', emoji: '🟡', color: '#fbbf24' },
  done: { label: 'Done', emoji: '✅', color: '#34d399' },
  cancelled: { label: 'Cancelled', emoji: '❌', color: '#64748b' },
};
