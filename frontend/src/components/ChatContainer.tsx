'use client';

import React, { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Send,
  Sparkles,
  Calendar,
  Clock,
  Copy,
  Check,
  RotateCcw,
  Shield,
  FileText,
  AlertCircle,
  HelpCircle,
} from 'lucide-react';
import { PersonaToggle } from './PersonaToggle';
import { SourceBox } from './SourceBox';
import { useLegalChat } from '../hooks/useLegalChat';
import { Persona } from '../types/legal';

interface ChatContainerProps {
  initialQuery?: string;
  onClearInitialQuery?: () => void;
}

const SAMPLE_PROMPTS = [
  {
    title: 'Zero FIR Procedure',
    query: 'How do I file a Zero FIR under BNSS Section 173, and can police refuse registration?',
    category: 'Procedure',
  },
  {
    title: 'Cheating & Fraud Penalties',
    query: 'What is the punishment for cheating and dishonestly inducing delivery of property under BNS Section 318(4)?',
    category: 'Criminal Law',
  },
  {
    title: 'Right to Privacy (Puttaswamy)',
    query: 'Explain the Right to Privacy under Article 21 and how Puttaswamy overruled ADM Jabalpur.',
    category: 'Constitution',
  },
  {
    title: 'Consensual Acts (Navtej Johar)',
    query: 'Is Section 377 IPC good law today? Explain the partial overruling in Navtej Singh Johar.',
    category: 'Precedent',
  },
  {
    title: 'Pre-2024 Incident (Retroactivity)',
    query: 'I was cheated by an employer in May 2023. Which law applies, IPC or BNS?',
    category: 'Retroactivity',
  },
];

export const ChatContainer: React.FC<ChatContainerProps> = ({
  initialQuery,
  onClearInitialQuery,
}) => {
  const {
    messages,
    persona,
    setPersona,
    incidentDate,
    setIncidentDate,
    isLoading,
    sendMessage,
    clearMessages,
  } = useLegalChat();

  const [inputQuery, setInputQuery] = useState('');
  const [showDatePicker, setShowDatePicker] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (initialQuery) {
      sendMessage(initialQuery);
      if (onClearInitialQuery) onClearInitialQuery();
    }
  }, [initialQuery, sendMessage, onClearInitialQuery]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputQuery.trim() || isLoading) return;
    sendMessage(inputQuery);
    setInputQuery('');
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleCopyContent = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] max-w-5xl mx-auto px-4 sm:px-6 py-4">
      {/* Control Bar: Persona Switcher & Incident Timeline */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-4 border-b border-nyaya-200">
        <PersonaToggle
          currentPersona={persona}
          onChange={(newPersona: Persona) => setPersona(newPersona)}
          disabled={isLoading}
        />

          <div className="flex items-center gap-2 w-full sm:w-auto justify-between sm:justify-end">
          {/* Incident Timeline / Retroactivity Selector */}
          <div className="relative">
            <button
              onClick={() => setShowDatePicker(!showDatePicker)}
              className={`flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-full border transition-all ${
                incidentDate
                  ? 'bg-ios-orange text-white border-ios-orange'
                  : 'bg-[var(--ios-bg-secondary)] text-[var(--ios-label-primary)] border-[var(--ios-separator)] active:scale-95'
              }`}
              title="Set Incident Date to switch between Pre-July 1, 2024 (IPC) and Post-July 1, 2024 (BNS)"
            >
              <Calendar className="w-3.5 h-3.5" />
              <span>
                {incidentDate ? `Incident: ${incidentDate}` : 'Timeline: Active Codes (Post-2024)'}
              </span>
            </button>

            {showDatePicker && (
              <div className="ios-material-regular absolute right-0 mt-2 w-72 p-3 rounded-2xl shadow-xl z-30 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[var(--ios-label-primary)]">Incident Date Router</span>
                  <button
                    onClick={() => {
                      setIncidentDate('');
                      setShowDatePicker(false);
                    }}
                    className="text-[10px] text-[var(--ios-blue)] hover:underline"
                  >
                    Reset
                  </button>
                </div>
                <p className="text-[11px] text-[var(--ios-label-secondary)]">
                  Offences prior to July 1, 2024 are substantively tried under IPC 1860; offences on or after are tried under BNS 2023.
                </p>
                <input
                  type="date"
                  value={incidentDate}
                  onChange={(e) => {
                    setIncidentDate(e.target.value);
                    setShowDatePicker(false);
                  }}
                  className="w-full bg-[var(--ios-bg-primary)] border border-[var(--ios-separator)] text-[var(--ios-label-primary)] rounded-lg p-2 text-xs focus:outline-none focus:border-ios-blue"
                />
              </div>
            )}
          </div>

          {/* Reset / New Consultation */}
          {messages.length > 0 && (
            <button
              onClick={clearMessages}
              disabled={isLoading}
              className="p-1.5 rounded-lg text-nyaya-500 hover:text-nyaya-800 hover:bg-nyaya-100 transition-colors"
              title="Clear conversation"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Message Feed */}
      <div className="flex-1 overflow-y-auto py-4 space-y-6">
        {messages.length === 0 ? (
          /* Empty State / Welcome Screen */
          <div className="h-full flex flex-col items-center justify-center text-center px-4 py-8 space-y-6 max-w-2xl mx-auto animate-in fade-in duration-300">
            <div className="w-16 h-16 rounded-[22px] bg-ios-blue shadow-lg flex items-center justify-center text-white">
              <Shield className="w-8 h-8" />
            </div>

            <div className="space-y-2">
              <h2 className="ios-large-title text-[var(--ios-label-primary)]">
                NyayaBot
              </h2>
              <p className="ios-body text-[var(--ios-label-secondary)]">
                An authoritative, hallucination-resistant legal awareness & research platform.
                Grounded strictly in active statutes (BNS 2023, BNSS 2023), constitutional provisions, and reigning Supreme Court precedents.
              </p>
            </div>

            {/* Persona Guidance Banner */}
            <div className="ios-material-thin w-full rounded-[16px] p-4 text-left flex items-start gap-3">
              <div className="w-8 h-8 rounded-[10px] bg-ios-blue/10 flex items-center justify-center text-ios-blue shrink-0">
                <HelpCircle className="w-5 h-5" />
              </div>
              <div className="space-y-1">
                <span className="ios-headline text-[var(--ios-label-primary)]">
                  {persona === 'citizen'
                    ? 'Citizen Awareness Mode Active'
                    : 'Advocate Research Mode Active'}
                </span>
                <p className="ios-subhead text-[var(--ios-label-secondary)]">
                  {persona === 'citizen'
                    ? 'Delivering clear, plain-language rights, procedures, and remedies without complex legal jargon.'
                    : 'Synthesizing rigorous case law ratios, statutory interpretation, and formal SCC citations.'}
                </p>
              </div>
            </div>

            {/* Prompt Starter Chips (iOS Grouped List) */}
            <div className="ios-list-group text-left mt-4 w-full">
              <div className="ios-list-header px-4 pb-2 text-[13px] font-semibold text-[var(--ios-label-secondary)] uppercase tracking-wide">
                Suggested Legal Inquiries
              </div>
              <div className="ios-list-card">
                {SAMPLE_PROMPTS.map((item, idx) => (
                  <React.Fragment key={idx}>
                    <div 
                      onClick={() => sendMessage(item.query)}
                      className="ios-list-item flex-col items-start gap-1 py-3"
                    >
                      <div className="w-full flex justify-between items-center">
                        <span className="text-[12px] font-bold uppercase tracking-wide text-ios-blue">
                          {item.category}
                        </span>
                        <span className="text-[var(--ios-label-tertiary)]">›</span>
                      </div>
                      <p className="ios-body text-[var(--ios-label-primary)]">
                        {item.query}
                      </p>
                    </div>
                    {idx < SAMPLE_PROMPTS.length - 1 && <div className="ios-list-separator" />}
                  </React.Fragment>
                ))}
              </div>
            </div>
          </div>
        ) : (
          /* Render Active Conversation */
          messages.map((msg) => (
            <div key={msg.id} className="space-y-2">
              {msg.role === 'user' ? (
                /* User Query Message (iOS Blue Bubble) */
                <div className="flex justify-end">
                  <div className="max-w-[85%] bg-ios-blue text-white rounded-2xl rounded-tr-sm px-4 py-3 shadow-sm ios-body">
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                    <div className="mt-1.5 flex items-center justify-end gap-1.5 text-[10px] text-white/70">
                      <Clock className="w-3 h-3" />
                      <span>{msg.timestamp}</span>
                    </div>
                  </div>
                </div>
              ) : (
                /* Assistant Legal Response (iOS Glass Card) */
                <div className="flex flex-col space-y-2">
                  <div className="ios-material-thin rounded-2xl rounded-tl-sm p-5 shadow-sm space-y-4 text-[var(--ios-label-primary)] ios-body">
                    {/* Header: Persona tag, Latency & Copy Button */}
                    <div className="flex items-center justify-between border-b border-[var(--ios-separator)] pb-3">
                      <div className="flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full bg-ios-green animate-pulse" />
                        <span className="ios-subhead font-bold uppercase tracking-wider text-[var(--ios-label-primary)]">
                          NyayaBot Legal Analysis
                        </span>
                        {msg.latencyMs && (
                          <span className="text-[10px] text-[var(--ios-label-secondary)]">
                            • Generated in {msg.latencyMs}ms
                          </span>
                        )}
                      </div>

                      <button
                        onClick={() => handleCopyContent(msg.id, msg.content)}
                        className="p-1.5 rounded-full active:bg-[var(--ios-bg-tertiary)] text-[var(--ios-label-secondary)] hover:text-[var(--ios-label-primary)] transition-colors"
                        title="Copy analysis"
                      >
                        {copiedId === msg.id ? (
                          <Check className="w-4 h-4 text-ios-green" />
                        ) : (
                          <Copy className="w-4 h-4" />
                        )}
                      </button>
                    </div>

                    {/* Detected Intent Tags (if parsed) */}
                    {msg.intent && (
                      <div className="flex flex-wrap items-center gap-1.5 text-[10px] text-[var(--ios-label-secondary)] bg-[var(--ios-bg-secondary)] p-2 rounded-lg border border-[var(--ios-separator)]">
                        <span className="font-semibold text-[var(--ios-label-primary)]">Scope:</span>
                        {msg.intent.extracted_acts.map((act, i) => (
                          <span key={i} className="bg-[var(--ios-bg-tertiary)] border border-[var(--ios-separator)] px-1.5 py-0.5 rounded font-medium text-[var(--ios-label-primary)]">
                            {act}
                          </span>
                        ))}
                        {msg.intent.extracted_sections.map((sec, i) => (
                          <span key={i} className="bg-[var(--ios-bg-tertiary)] border border-[var(--ios-separator)] px-1.5 py-0.5 rounded font-medium text-[var(--ios-label-primary)]">
                            {sec}
                          </span>
                        ))}
                        <span className="text-[var(--ios-label-tertiary)]">|</span>
                        <span className="text-[var(--ios-label-secondary)]">
                          {msg.intent.incident_timeline.reason}
                        </span>
                      </div>
                    )}

                    {/* Markdown Body */}
                    <div className="prose-legal">
                      {msg.content ? (
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {msg.content}
                        </ReactMarkdown>
                      ) : (
                        <div className="flex items-center gap-2 text-[var(--ios-label-secondary)] ios-body py-2">
                          <span className="w-1.5 h-1.5 rounded-full bg-ios-blue animate-bounce" />
                          <span className="w-1.5 h-1.5 rounded-full bg-ios-blue animate-bounce [animation-delay:0.2s]" />
                          <span className="w-1.5 h-1.5 rounded-full bg-ios-blue animate-bounce [animation-delay:0.4s]" />
                          <span>Synthesizing verified legal authorities...</span>
                        </div>
                      )}
                    </div>

                    {/* Verified Sources Collapsible Drawer */}
                    {msg.sources && <SourceBox sources={msg.sources} />}
                  </div>
                </div>
              )}
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Query Input Bar */}
      <div className="pt-2 pb-4">
        <form
          onSubmit={handleSubmit}
          className="relative bg-[var(--ios-bg-secondary)] border border-[var(--ios-separator)] focus-within:border-ios-blue rounded-3xl shadow-sm overflow-hidden transition-all"
        >
          <textarea
            ref={textareaRef}
            rows={2}
            value={inputQuery}
            onChange={(e) => setInputQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              persona === 'citizen'
                ? "Describe your legal situation or ask about rights..."
                : "Enter statutory section, legal issue, or precedent query..."
            }
            className="w-full p-4 pr-20 ios-body bg-transparent resize-none focus:outline-none placeholder:text-[var(--ios-label-secondary)] text-[var(--ios-label-primary)]"
          />

          <div className="absolute right-3 bottom-3 flex items-center gap-2">
            <button
              type="submit"
              disabled={!inputQuery.trim() || isLoading}
              className="p-2.5 rounded-full bg-ios-blue hover:bg-ios-blue/80 disabled:bg-[var(--ios-separator)] text-white transition-all shadow-sm flex items-center justify-center active:scale-90"
              title="Submit query"
            >
              <Send className="w-5 h-5" />
            </button>
          </div>
        </form>

        <p className="ios-caption-1 text-center text-[var(--ios-label-secondary)] mt-2">
          NyayaBot provides legal information and awareness. For pending court matters, consult an enrolled legal advocate.
        </p>
      </div>
    </div>
  );
};
