'use client';

import React from 'react';
import { Scale, BookOpen, ShieldCheck, ArrowRightLeft, Moon, Sun } from 'lucide-react';

interface NavbarProps {
  onOpenBridgeModal: () => void;
  isDarkMode: boolean;
  onToggleDarkMode: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ onOpenBridgeModal, isDarkMode, onToggleDarkMode }) => {
  return (
    <header className="ios-material-regular sticky top-0 z-40 border-b border-[var(--ios-separator)]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand & Emblem */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-[10px] bg-ios-blue text-white flex items-center justify-center shadow-sm">
            <Scale className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="ios-title-3 font-semibold tracking-tight text-[var(--ios-label-primary)]">
                NyayaBot
              </span>
              <span className="text-[10px] uppercase font-bold tracking-widest px-1.5 py-0.5 rounded bg-[var(--ios-separator)] text-[var(--ios-label-secondary)]">
                Bharat
              </span>
            </div>
            <p className="ios-footnote text-[var(--ios-label-secondary)] hidden sm:block">
              Legal Awareness & Research Engine
            </p>
          </div>
        </div>

        {/* Active Codes Pill & Transition Explorer Button */}
        <div className="flex items-center gap-3">
          <div className="hidden md:flex items-center gap-2 text-xs bg-[var(--ios-bg-secondary)] border border-[var(--ios-separator)] px-3 py-1.5 rounded-full text-[var(--ios-label-secondary)] shadow-sm">
            <ShieldCheck className="w-3.5 h-3.5 text-ios-green" />
            <span className="font-medium text-[var(--ios-label-primary)]">Active Codes:</span>
            <span>BNS 2023</span>
            <span>•</span>
            <span>BNSS 2023</span>
          </div>

          <button
            onClick={onOpenBridgeModal}
            className="flex items-center gap-1.5 text-xs font-medium bg-[var(--ios-blue)] text-white px-3 py-1.5 rounded-[8px] transition-transform active:scale-95 shadow-sm"
            title="Explore IPC to BNS Transitions & Landmark Overrulings"
          >
            <ArrowRightLeft className="w-3.5 h-3.5" />
            <span>Statute Bridge</span>
          </button>
          
          {/* Dark Mode Toggle */}
          <button
            onClick={onToggleDarkMode}
            className="p-1.5 rounded-full bg-[var(--ios-bg-secondary)] border border-[var(--ios-separator)] text-[var(--ios-label-primary)] shadow-sm active:scale-95 transition-transform"
            title="Toggle Dark Mode"
          >
            {isDarkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </div>
    </header>
  );
};
