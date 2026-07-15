import { useState } from 'react';

export default function QueryBox({ onAsk, disabled }) {
  const [value, setValue] = useState('');

  function handleSubmit(e) {
    e.preventDefault();
    const trimmed = value.trim();
    if (trimmed.length < 3) return;
    onAsk(trimmed);
    setValue('');
  }

  return (
    <form className="query-box" onSubmit={handleSubmit}>
      <textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Ask a question about Indian law…"
        rows={3}
        maxLength={1000}
        disabled={disabled}
      />
      <button type="submit" disabled={disabled || value.trim().length < 3}>
        {disabled ? 'Thinking…' : 'Ask'}
      </button>
    </form>
  );
}
