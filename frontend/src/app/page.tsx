'use client';

import React, { useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useLegalChat } from '../hooks/useLegalChat';
import { Persona } from '../types/legal';

export default function Home() {
  const {
    messages,
    persona,
    setPersona,
    incidentDate,
    setIncidentDate,
    isLoading,
    sendMessage,
  } = useLegalChat();

  const inputRef = useRef<HTMLTextAreaElement>(null);
  const threadRef = useRef<HTMLElement>(null);

  // Auto-scroll
  useEffect(() => {
    if (threadRef.current) {
      threadRef.current.scrollTop = threadRef.current.scrollHeight;
    }
    window.scrollTo({ top: document.body.scrollHeight });
  }, [messages]);

  // Handle composer input resizing
  const handleInput = () => {
    const input = inputRef.current;
    if (!input) return;
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 140) + 'px';
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as any);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputRef.current) return;
    const text = inputRef.current.value.trim();
    if (!text || isLoading) return;
    
    sendMessage(text);
    inputRef.current.value = '';
    inputRef.current.style.height = 'auto';
  };

  const copyToClipboard = (text: string, e: React.MouseEvent<HTMLButtonElement>) => {
    navigator.clipboard.writeText(text);
    const btn = e.currentTarget;
    const originalText = btn.textContent;
    btn.textContent = 'Copied';
    setTimeout(() => {
      btn.textContent = originalText;
    }, 1500);
  };

  return (
    <div className="app">
      {/* ===================== HEADER ===================== */}
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 2.5V21.5" stroke="currentColor" strokeWidth="1.3"/>
              <path d="M4 21.5H20" stroke="currentColor" strokeWidth="1.3"/>
              <path d="M12 5.5L5 8.5L12 5.5L19 8.5" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round"/>
              <path d="M5 8.5C5 8.5 3.2 11.7 3.2 13.2C3.2 14.7 4.5 15.6 5 15.6C5.5 15.6 6.8 14.7 6.8 13.2C6.8 11.7 5 8.5 5 8.5Z" stroke="currentColor" strokeWidth="1.1" strokeLinejoin="round"/>
              <path d="M19 8.5C19 8.5 17.2 11.7 17.2 13.2C17.2 14.7 18.5 15.6 19 15.6C19.5 15.6 20.8 14.7 20.8 13.2C20.8 11.7 19 8.5 19 8.5Z" stroke="currentColor" strokeWidth="1.1" strokeLinejoin="round"/>
            </svg>
          </span>
          <div className="brand-text">
            <span className="brand-name">NyayaBot</span>
            <span className="brand-sub">Legal Research Engine · Bharat</span>
          </div>
        </div>

        <div className="header-right">
          <div className="codes-pill" title="Active statutory codes">
            <span className="codes-dot"></span>
            <span>BNS 2023</span><span className="codes-sep">·</span><span>BNSS 2023</span><span className="codes-sep">·</span><span>BSA 2023</span>
          </div>
          <button className="bridge-btn" id="bridgeBtn" type="button" onClick={() => {
            const select = document.getElementById('timelineSelect') as HTMLSelectElement;
            if(select) {
                select.value = select.value === 'post' ? 'pre' : 'post';
                setIncidentDate(select.value === 'pre' ? '2023-01-01' : ''); // simple mock logic for toggling
            }
          }}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none"><path d="M4 8H20M20 8L16 4M20 8L16 12" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/><path d="M20 16H4M4 16L8 12M4 16L8 20" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/></svg>
            <span>Statute Bridge</span>
          </button>
        </div>
      </header>

      {/* ===================== CONTROL ROW ===================== */}
      <div className="control-row">
        <div className="segmented" role="tablist" aria-label="Research mode">
          <button 
            className={`seg-btn ${persona === 'citizen' ? 'is-active' : ''}`} 
            role="tab" aria-selected={persona === 'citizen'} 
            onClick={() => setPersona('citizen')}
          >
            Citizen Awareness
          </button>
          <button 
            className={`seg-btn ${persona === 'advocate' ? 'is-active' : ''}`} 
            role="tab" aria-selected={persona === 'advocate'} 
            onClick={() => setPersona('advocate')}
          >
            Advocate Research
          </button>
        </div>

        <label className="timeline-select">
          <span className="timeline-label">Timeline</span>
          <select 
            id="timelineSelect" 
            className="timelineSelect"
            onChange={(e) => setIncidentDate(e.target.value === 'pre' ? '2023-01-01' : '')}
          >
            <option value="post">Active Codes — Post-2024 (BNS · BNSS · BSA)</option>
            <option value="pre">Repealed Codes — Pre-2024 (IPC · CrPC · IEA)</option>
          </select>
          <svg className="select-caret" width="10" height="6" viewBox="0 0 10 6" fill="none"><path d="M1 1L5 5L9 1" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round"/></svg>
        </label>
      </div>

      {/* ===================== THREAD ===================== */}
      <main className="thread" id="thread" ref={threadRef}>
        {messages.map((msg, idx) => {
          if (msg.role === 'user') {
            return (
              <div key={msg.id} className="msg msg-user">
                <div className="msg-user-bubble">
                  <p>{msg.content}</p>
                </div>
              </div>
            );
          } else {
            const isPending = msg.isStreaming && !msg.content;
            return (
              <article key={msg.id} className="msg msg-ai">
                <div className={`docket ${isPending ? 'is-pending' : ''}`}>
                  <div className="docket-head">
                    <div className="docket-ref">
                      <span className="docket-label">Ref.</span>
                      <span className="docket-number">NB / 2026 / {String(842 + idx).padStart(4, '0')}</span>
                    </div>
                    <div className="docket-meta">
                      {msg.latencyMs ? `Generated in ${(msg.latencyMs / 1000).toFixed(1)}s` : 'Generating...'} · {incidentDate ? 'Pre-2024 codes' : 'Post-2024 codes'}
                    </div>
                  </div>

                  {!isPending && (
                    <div className="scope-box">
                      <span className="scope-label">Scope</span>
                      <span className="scope-text">
                        {msg.intent?.incident_timeline?.reason || 'Analysis is prepared under the applicable framework based on user context.'}
                      </span>
                    </div>
                  )}

                  <div className="docket-body">
                    {isPending ? (
                      <>
                        <span className="pending-dot"></span>
                        <span>Reviewing applicable statutes…</span>
                      </>
                    ) : (
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {msg.content}
                      </ReactMarkdown>
                    )}
                  </div>

                  {!isPending && (
                    <div className="docket-foot">
                      <span className="verify-ok">
                        {msg.sources && msg.sources.length > 0
                          ? `Sources verified against active statute text (${msg.sources.length})`
                          : 'Standalone pipeline mode · LLM + guardrails (no DB)'}
                      </span>
                      <button className="copy-btn" type="button" onClick={(e) => copyToClipboard(msg.content, e)}>
                        Copy analysis
                      </button>
                    </div>
                  )}
                </div>
              </article>
            );
          }
        })}
      </main>

      {/* ===================== COMPOSER ===================== */}
      <footer className="composer">
        <form className="composer-form" id="composerForm" onSubmit={handleSubmit}>
          <textarea 
            id="composerInput" 
            className="composerInput"
            rows={1} 
            ref={inputRef}
            onInput={handleInput}
            onKeyDown={handleKeyDown}
            placeholder={persona === 'advocate' ? 'Enter citation, fact pattern, or research query…' : 'Describe your legal situation or ask about your rights…'}
            disabled={isLoading}
          ></textarea>
          <button type="submit" className="send-btn" aria-label="Send" disabled={isLoading}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none"><path d="M4 12L20 4L13 20L11 13L4 12Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"/></svg>
          </button>
        </form>
        <p className="disclaimer">NyayaBot provides legal information for awareness only. For matters that are pending before a court, consult an enrolled advocate.</p>
      </footer>

    </div>
  );
}
