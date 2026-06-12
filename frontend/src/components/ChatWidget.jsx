import { useState } from 'react';
import { api } from '../api.js';

const WELCOME = "👋 Hi! I'm **TaskPilot AI**. Ask me anything about your tasks!\n\nTry: *\"Show all pending tasks\"* or *\"What should I focus on today?\"*";

export default function ChatWidget() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: 'ai', content: WELCOME }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || loading) return;

    setMessages(prev => [...prev, { role: 'user', content: text }]);
    setInput('');
    setLoading(true);

    try {
      const result = await api.chat(text);
      setMessages(prev => [...prev, { role: 'ai', content: result.response }]);
    } catch (e) {
      setMessages(prev => [...prev, {
        role: 'ai',
        content: `❌ Error: ${e.message}. Please make sure the backend is running.`
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // Format message with basic markdown-like rendering
  const formatMessage = (text) => {
    return text
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/#{1,6} (.*)/g, '<strong>$1</strong>')
      .replace(/\n/g, '<br/>');
  };

  return (
    <div className="chat-widget">
      {open && (
        <div className="chat-panel" id="chat-panel">
          {/* Header */}
          <div className="chat-panel-header">
            <div className="chat-bot-avatar">🤖</div>
            <div>
              <div style={{ fontWeight: 700, fontSize: '0.875rem' }}>TaskPilot AI</div>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
                {loading ? '● Thinking...' : '● Online'}
              </div>
            </div>
            <button
              id="chat-close-btn"
              className="modal-close"
              style={{ marginLeft: 'auto' }}
              onClick={() => setOpen(false)}
              aria-label="Close chat"
            >✕</button>
          </div>

          {/* Messages */}
          <div className="chat-messages" id="chat-messages">
            {messages.map((msg, i) => (
              <div key={i} className={`chat-message ${msg.role}`}>
                <div
                  className="chat-bubble"
                  dangerouslySetInnerHTML={{ __html: formatMessage(msg.content) }}
                />
              </div>
            ))}
            {loading && (
              <div className="chat-message ai">
                <div className="chat-bubble">
                  <div className="loading-dots"><span/><span/><span/></div>
                </div>
              </div>
            )}
          </div>

          {/* Input */}
          <div className="chat-input-row">
            <textarea
              id="chat-input"
              className="chat-input"
              placeholder="Ask about your tasks..."
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              style={{ height: 36, resize: 'none' }}
              aria-label="Chat message input"
            />
            <button
              id="chat-send-btn"
              className="chat-send-btn"
              onClick={sendMessage}
              disabled={loading || !input.trim()}
              aria-label="Send message"
            >
              {loading ? <span className="spin">↻</span> : '➤'}
            </button>
          </div>
        </div>
      )}

      <button
        id="chat-toggle-btn"
        className="chat-toggle-btn"
        onClick={() => setOpen(!open)}
        aria-label="Toggle AI chat"
        title="Chat with TaskPilot AI"
      >
        {open ? '✕' : '🤖'}
      </button>
    </div>
  );
}
