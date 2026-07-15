import { useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { api, ApiError } from '../api/client.js';
import QueryBox from '../components/QueryBox.jsx';
import AnswerCard from '../components/AnswerCard.jsx';

export default function Chat() {
  const { user, logout } = useAuth();
  const [history, setHistory] = useState([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);

  async function handleAsk(question) {
    setError(null);
    setPending(true);
    setHistory((h) => [...h, { question, result: null }]);

    try {
      const result = await api.ask(question);
      setHistory((h) => h.map((item, i) => (i === h.length - 1 ? { question, result } : item)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong');
      setHistory((h) => h.slice(0, -1));
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="chat-page">
      <header>
        <h1>NyayaBot</h1>
        <div>
          {user?.email && <span className="user-email">{user.email}</span>}
          <button className="link-button" onClick={logout}>
            Log out
          </button>
        </div>
      </header>

      <div className="history">
        {history.length === 0 && <p className="empty-state">Ask a question to get started.</p>}
        {history.map((item, i) => (
          <div key={i} className="exchange">
            <p className="question">{item.question}</p>
            {item.result ? <AnswerCard result={item.result} /> : <p className="pending">Thinking…</p>}
          </div>
        ))}
      </div>

      {error && <p className="error">{error}</p>}
      <QueryBox onAsk={handleAsk} disabled={pending} />
    </div>
  );
}
