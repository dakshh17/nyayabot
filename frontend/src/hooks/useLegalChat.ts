'use client';

import { useState, useCallback, useRef } from 'react';
import { ChatMessage, Persona, QueryIntent, SourceChunk } from '../types/legal';

export const useLegalChat = () => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [persona, setPersona] = useState<Persona>('citizen');
  const [incidentDate, setIncidentDate] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  const sendMessage = useCallback(
    async (queryText: string) => {
      if (!queryText.trim() || isLoading) return;

      const userMsgId = `user-${Date.now()}`;
      const assistantMsgId = `asst-${Date.now()}`;
      const startTime = performance.now();

      const userMessage: ChatMessage = {
        id: userMsgId,
        role: 'user',
        content: queryText.trim(),
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      const initialAssistantMessage: ChatMessage = {
        id: assistantMsgId,
        role: 'assistant',
        content: '',
        intent: null,
        sources: null,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        isStreaming: true,
      };

      setMessages((prev) => [...prev, userMessage, initialAssistantMessage]);
      setIsLoading(true);

      abortControllerRef.current = new AbortController();

      try {
        const apiBase = (process.env.NEXT_PUBLIC_API_URL || '').replace(/\/$/, '');
        const response = await fetch(`${apiBase}/api/v1/chat`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            query: queryText.trim(),
            persona: persona,
            incident_date: incidentDate || null,
          }),
          signal: abortControllerRef.current.signal,
        });

        if (!response.ok) {
          throw new Error(`Server returned HTTP ${response.status}`);
        }

        const reader = response.body?.getReader();
        if (!reader) throw new Error('No readable stream available');

        const decoder = new TextDecoder('utf-8');
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n\n');
          buffer = lines.pop() || '';

          for (const block of lines) {
            if (!block.trim()) continue;

            const eventMatch = block.match(/^event:\s*(.+)$/m);
            const dataMatch = block.match(/^data:\s*(.+)$/m);

            if (eventMatch && dataMatch) {
              const eventType = eventMatch[1].trim();
              const rawData = dataMatch[1].trim();

              try {
                const parsedData = JSON.parse(rawData);

                setMessages((prev) =>
                  prev.map((msg) => {
                    if (msg.id !== assistantMsgId) return msg;

                    if (eventType === 'intent') {
                      return { ...msg, intent: parsedData as QueryIntent };
                    } else if (eventType === 'sources') {
                      return { ...msg, sources: parsedData as SourceChunk[] };
                    } else if (eventType === 'delta') {
                      return { ...msg, content: msg.content + (parsedData.text || '') };
                    } else if (eventType === 'done') {
                      const endTime = performance.now();
                      return {
                        ...msg,
                        isStreaming: false,
                        latencyMs: Math.round(endTime - startTime),
                      };
                    }
                    return msg;
                  })
                );
              } catch (e) {
                console.error('Error parsing SSE payload:', e, rawData);
              }
            }
          }
        }
      } catch (err: any) {
        if (err.name === 'AbortError') {
          console.log('Stream request aborted');
        } else {
          console.error('Chat stream error:', err);
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantMsgId
                ? {
                    ...msg,
                    content:
                      msg.content ||
                      `⚠️ An error occurred while contacting the NyayaBot legal reasoning engine: ${err.message}`,
                    isStreaming: false,
                  }
                : msg
            )
          );
        }
      } finally {
        setIsLoading(false);
        abortControllerRef.current = null;
      }
    },
    [isLoading, persona, incidentDate]
  );

  const clearMessages = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setMessages([]);
  }, []);

  return {
    messages,
    persona,
    setPersona,
    incidentDate,
    setIncidentDate,
    isLoading,
    sendMessage,
    clearMessages,
  };
};
