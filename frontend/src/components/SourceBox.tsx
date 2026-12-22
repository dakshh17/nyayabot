'use client';

import React, { useState } from 'react';
import { BookOpen, CheckCircle2, ChevronDown, ChevronUp, Copy, Check, AlertCircle, Scale, FileText } from 'lucide-react';
import { SourceChunk } from '../types/legal';

interface SourceBoxProps {
  sources?: SourceChunk[] | null;
}

export const SourceBox: React.FC<SourceBoxProps> = ({ sources }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  if (!sources || sources.length === 0) {
    return null;
  }

  const handleCopyCitation = (source: SourceChunk) => {
    const textToCopy = source.citation 
      ? `${source.doc_title}, ${source.citation}` 
      : `${source.doc_title} (${source.section || 'Statutory Provision'})`;
    navigator.clipboard.writeText(textToCopy);
    setCopiedId(source.chunk_id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <div className="ios-material-thin border border-[var(--ios-separator)] rounded-2xl overflow-hidden mt-4">
      {/* Toggle Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full px-4 py-3 bg-[var(--ios-bg-secondary)] flex items-center justify-between transition-colors active:bg-[var(--ios-bg-tertiary)]"
      >
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-ios-blue" />
          <span className="ios-subhead font-semibold text-[var(--ios-label-primary)]">
            Verified Legal Authorities ({sources.length})
          </span>
        </div>
        {isExpanded ? (
          <ChevronUp className="w-4 h-4 text-[var(--ios-label-secondary)]" />
        ) : (
          <ChevronDown className="w-4 h-4 text-[var(--ios-label-secondary)]" />
        )}
      </button>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="border-t border-[var(--ios-separator)] bg-[var(--ios-bg-primary)] p-4 max-h-[400px] overflow-y-auto space-y-4">
          {sources.map((src, idx) => (
            <div
              key={src.chunk_id || idx}
              className="bg-[var(--ios-bg-secondary)] border border-[var(--ios-separator)] rounded-xl p-4 ios-body relative shadow-sm"
            >
              {/* Status Badge */}
              <div className="absolute top-4 right-4">
                {src.is_good_law ? (
                  <span className="px-2 py-1 bg-ios-green/10 text-ios-green border border-ios-green/20 rounded font-bold text-[10px] uppercase tracking-wider">
                    Active Precedent
                  </span>
                ) : (
                  <span className="px-2 py-1 bg-ios-red/10 text-ios-red border border-ios-red/20 rounded font-bold text-[10px] uppercase tracking-wider flex items-center gap-1">
                    <AlertCircle className="w-3 h-3" /> Overruled
                  </span>
                )}
              </div>

              {/* Source Metadata */}
              <div className="mb-3 pr-24 space-y-1">
                <h4 className="ios-headline text-[var(--ios-label-primary)]">
                  {src.doc_title}
                </h4>
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--ios-label-secondary)] font-medium">
                  <span className="flex items-center gap-1">
                    <FileText className="w-3.5 h-3.5" />
                    {src.doc_type.replace('_', ' ').toUpperCase()}
                  </span>
                  {src.citation && (
                    <>
                      <span className="w-1 h-1 rounded-full bg-[var(--ios-label-tertiary)]" />
                      <span>{src.citation}</span>
                    </>
                  )}
                  {src.section && (
                    <>
                      <span className="w-1 h-1 rounded-full bg-[var(--ios-label-tertiary)]" />
                      <span>{src.section.startsWith('Article') ? src.section : `Section ${src.section}`}</span>
                    </>
                  )}
                </div>
              </div>

              {/* Cross-Reference Notice */}
              {src.cross_reference_act && (
                <div className="mb-3 p-2 bg-amber-50 rounded border border-amber-200 text-[11px] text-amber-800 flex items-center gap-1.5">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  <span>
                    Modern Active Counterpart: <strong>{src.cross_reference_section}</strong> of <strong>{src.cross_reference_act}</strong>
                  </span>
                </div>
              )}

              {/* Chunk Text Excerpt */}
              <div className="bg-[var(--ios-bg-tertiary)] p-3 rounded-lg border-l-2 border-ios-blue">
                <p className="ios-footnote text-[var(--ios-label-primary)] leading-relaxed italic">
                  "{src.chunk_text}"
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
