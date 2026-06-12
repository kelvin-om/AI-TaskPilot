import { PRIORITY_CONFIG, STATUS_CONFIG } from '../utils.js';

export default function StatsPanel({ stats, loading }) {
  if (loading) {
    return (
      <div className="stats-grid">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="stat-card" style={{ opacity: 0.4 }}>
            <div className="stat-icon">⋯</div>
            <div className="stat-value">—</div>
            <div className="stat-label">Loading</div>
          </div>
        ))}
      </div>
    );
  }

  const cards = [
    { icon: '📌', value: stats?.total ?? 0, label: 'Total Tasks', color: '#818cf8' },
    { icon: '🔵', value: stats?.todo ?? 0, label: 'To Do', color: '#6366f1' },
    { icon: '🟡', value: stats?.in_progress ?? 0, label: 'In Progress', color: '#fbbf24' },
    { icon: '✅', value: stats?.done ?? 0, label: 'Completed', color: '#34d399' },
    { icon: '⚠️', value: stats?.overdue ?? 0, label: 'Overdue', color: '#fb7185' },
    { icon: '🔴', value: stats?.high_priority ?? 0, label: 'High Priority', color: '#fb923c' },
  ];

  return (
    <div className="stats-grid">
      {cards.map((card) => (
        <div className="stat-card" key={card.label}>
          <div className="stat-icon">{card.icon}</div>
          <div className="stat-value" style={{ color: card.color }}>
            {card.value}
          </div>
          <div className="stat-label">{card.label}</div>
        </div>
      ))}
    </div>
  );
}
