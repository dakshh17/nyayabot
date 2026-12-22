'use client';

import React, { useState } from 'react';
import { X, ArrowRight, ShieldAlert, Scale, Search, CheckCircle, BookOpen, ArrowRightLeft } from 'lucide-react';

interface StatuteBridgeModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectQuery?: (query: string) => void;
}

interface MappingItem {
  oldCode: string;
  oldSection: string;
  newCode: string;
  newSection: string;
  offence: string;
  status: string;
  note: string;
}

const STATUTE_MAPPINGS: MappingItem[] = [
  {
    oldCode: 'IPC 1860',
    oldSection: 'Section 420',
    newCode: 'BNS 2023',
    newSection: 'Section 318(4)',
    offence: 'Cheating & Dishonestly Inducing Delivery',
    status: 'Active Law',
    note: 'Up to 7 years imprisonment + fine.'
  },
  {
    oldCode: 'IPC 1860',
    oldSection: 'Section 302',
    newCode: 'BNS 2023',
    newSection: 'Section 103(1)',
    offence: 'Punishment for Murder',
    status: 'Active Law',
    note: 'Death or Life Imprisonment. BNS 103(2) introduces Mob Lynching provisions.'
  },
  {
    oldCode: 'IPC 1860',
    oldSection: 'Sections 378 / 379',
    newCode: 'BNS 2023',
    newSection: 'Section 303',
    offence: 'Theft & Punishment for Theft',
    status: 'Active Law',
    note: 'Consolidated under single section with community service for minor value.'
  },
  {
    oldCode: 'IPC 1860',
    oldSection: 'Sections 499 / 500',
    newCode: 'BNS 2023',
    newSection: 'Section 356',
    offence: 'Defamation',
    status: 'Active Law',
    note: 'Simple imprisonment up to 2 years, fine, or community service.'
  },
  {
    oldCode: 'IPC 1860',
    oldSection: 'N/A (New)',
    newCode: 'BNS 2023',
    newSection: 'Section 69',
    offence: 'Sexual Intercourse by Deceitful Means (False Promise of Marriage)',
    status: 'Active Law',
    note: 'Up to 10 years imprisonment + fine. Distinct from rape.'
  },
  {
    oldCode: 'CrPC 1973',
    oldSection: 'Section 154',
    newCode: 'BNSS 2023',
    newSection: 'Section 173',
    offence: 'Zero FIR & Electronic Registration',
    status: 'Active Law',
    note: 'Mandates FIR registration regardless of jurisdiction; e-FIR must be signed in 3 days.'
  },
  {
    oldCode: 'CrPC 1973',
    oldSection: 'Section 438',
    newCode: 'BNSS 2023',
    newSection: 'Section 482',
    offence: 'Anticipatory Bail',
    status: 'Active Law',
    note: 'Bail application for apprehension of arrest in non-bailable offences.'
  },
  {
    oldCode: 'IPC 1860',
    oldSection: 'Section 497',
    newCode: 'None (Omitted)',
    newSection: 'Struck Down',
    offence: 'Adultery',
    status: 'Overruled / Struck Down',
    note: 'Declared unconstitutional by Supreme Court in Joseph Shine v. UOI (2018).'
  },
  {
    oldCode: 'IPC 1860',
    oldSection: 'Section 377',
    newCode: 'None / Narrowed',
    newSection: 'Partially Struck Down',
    offence: 'Unnatural Offences (Consensual Adult Acts)',
    status: 'Partially Overruled',
    note: 'Decriminalized for consenting adults in Navtej Singh Johar v. UOI (2018).'
  }
];

export const StatuteBridgeModal: React.FC<StatuteBridgeModalProps> = ({
  isOpen,
  onClose,
  onSelectQuery
}) => {
  const [searchTerm, setSearchTerm] = useState('');

  if (!isOpen) return null;

  return (
    <>
      <div className={`ios-sheet-backdrop ${isOpen ? 'active' : ''}`} onClick={onClose} />
      
      <div className={`ios-sheet-container large flex flex-col ${isOpen ? 'translate-y-0' : 'translate-y-[100%]'}`}>
        <div className="sheet-drag-handle" />
        
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-[var(--ios-separator)]">
          <div className="flex items-center gap-2">
            <div className="p-1.5 bg-ios-orange/10 rounded-lg text-ios-orange">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <h2 className="ios-title-3 font-semibold text-[var(--ios-label-primary)]">Statute Bridge</h2>
              <p className="ios-caption-1 text-[var(--ios-label-secondary)]">IPC to BNS Transition Explorer</p>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="p-1.5 rounded-full bg-[var(--ios-bg-tertiary)] text-[var(--ios-label-secondary)] hover:text-[var(--ios-label-primary)] transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Search Bar */}
        <div className="pt-4 px-4">
          <div className="flex items-center gap-2 bg-[var(--ios-bg-tertiary)] px-3 py-2 rounded-lg">
            <Search className="w-4 h-4 text-[var(--ios-label-tertiary)]" />
            <input
              type="text"
              placeholder="Search transition..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full bg-transparent ios-body text-[var(--ios-label-primary)] focus:outline-none"
            />
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {/* Quick Notice */}
          <div className="bg-ios-blue/10 border border-ios-blue/20 rounded-xl p-3 flex items-start gap-3">
            <ArrowRightLeft className="w-4 h-4 text-ios-blue shrink-0 mt-0.5" />
            <p className="ios-footnote text-[var(--ios-label-primary)]">
              The Bharatiya Nyaya Sanhita (BNS) replaced the Indian Penal Code (IPC) on <strong className="font-semibold text-ios-blue">July 1, 2024</strong>. 
              The date of commission determines the applicable law.
            </p>
          </div>

          <div className="ios-list-group mt-2">
            <div className="ios-list-header px-4 pb-2 text-[13px] font-semibold text-[var(--ios-label-secondary)] uppercase tracking-wide">Major Transitions</div>
            <div className="ios-list-card">
              {STATUTE_MAPPINGS.filter(t => 
                t.oldSection.toLowerCase().includes(searchTerm.toLowerCase()) || 
                t.newSection.toLowerCase().includes(searchTerm.toLowerCase()) ||
                t.offence.toLowerCase().includes(searchTerm.toLowerCase())
              ).map((t, idx) => (
                <React.Fragment key={idx}>
                  <div className="ios-list-item flex-col items-start gap-2 py-4">
                    <div className="flex items-center justify-between w-full">
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-1 bg-[var(--ios-separator)] text-[var(--ios-label-secondary)] rounded text-[11px] font-bold line-through">
                          {t.oldCode} {t.oldSection}
                        </span>
                        <ArrowRightLeft className="w-3 h-3 text-[var(--ios-label-tertiary)]" />
                        <span className="px-2 py-1 bg-ios-green/20 text-ios-green rounded text-[11px] font-bold">
                          {t.newCode} {t.newSection}
                        </span>
                      </div>
                      <span className="ios-footnote font-semibold text-[var(--ios-label-primary)]">
                        {t.status}
                      </span>
                    </div>

                    <p className="ios-body text-[var(--ios-label-primary)] leading-tight">{t.offence}</p>
                    <p className="ios-footnote text-[var(--ios-label-secondary)]">{t.note}</p>

                    {onSelectQuery && (
                      <button
                        onClick={() => {
                          onSelectQuery(`What are the legal provisions and penalties for ${t.offence.toLowerCase()} under ${t.newCode} ${t.newSection}?`);
                          onClose();
                        }}
                        className="mt-2 w-full py-2 bg-[var(--ios-bg-tertiary)] hover:bg-[var(--ios-separator)] text-[var(--ios-label-primary)] rounded-[8px] ios-subhead font-medium transition-colors"
                      >
                        Ask NyayaBot
                      </button>
                    )}
                  </div>
                  {idx < STATUTE_MAPPINGS.length - 1 && <div className="ios-list-separator" />}
                </React.Fragment>
              ))}
            </div>
          </div>
        </div>
      </div>
    </>
  );
};
