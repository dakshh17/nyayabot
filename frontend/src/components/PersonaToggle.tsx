import React from 'react';
import { User, Gavel } from 'lucide-react';
import { Persona } from '../types/legal';

interface PersonaToggleProps {
  currentPersona: Persona;
  onChange: (persona: Persona) => void;
  disabled?: boolean;
}

export const PersonaToggle: React.FC<PersonaToggleProps> = ({
  currentPersona,
  onChange,
  disabled = false,
}) => {
  return (
    <div className="ios-segmented-control w-full sm:w-[320px]">
      <div
        className="segment-pill"
        style={{
          transform: currentPersona === 'advocate' ? 'translateX(100%)' : 'translateX(0)',
        }}
      />
      
      {/* Citizen Tier */}
      <button
        type="button"
        disabled={disabled}
        onClick={() => onChange('citizen')}
        className={`segment-btn flex items-center justify-center gap-2 ${
          currentPersona === 'citizen' ? 'active' : ''
        }`}
      >
        <User className="w-4 h-4" />
        <span>Citizen Awareness</span>
      </button>

      {/* Advocate Tier */}
      <button
        type="button"
        disabled={disabled}
        onClick={() => onChange('advocate')}
        className={`segment-btn flex items-center justify-center gap-2 ${
          currentPersona === 'advocate' ? 'active' : ''
        }`}
      >
        <Gavel className="w-4 h-4" />
        <span>Advocate Research</span>
      </button>
    </div>
  );
};
