'use client';

import React from 'react';

export const AnimatedBackground: React.FC = () => {
  return (
    <div className="fixed inset-0 z-[-1] overflow-hidden pointer-events-none bg-[var(--ios-bg-primary)]">
      {/* 
        Floating blurred orbs creating a dynamic, pseudo-3D mesh gradient effect.
        These use CSS animations defined in globals.css.
      */}
      <div className="absolute top-[-10%] left-[-10%] w-[40vw] h-[40vw] rounded-full bg-ios-blue/20 mix-blend-multiply blur-[80px] animate-blob" />
      
      <div className="absolute top-[20%] right-[-10%] w-[35vw] h-[35vw] rounded-full bg-ios-orange/15 mix-blend-multiply blur-[80px] animate-blob [animation-delay:2s]" />
      
      <div className="absolute bottom-[-10%] left-[20%] w-[45vw] h-[45vw] rounded-full bg-ios-green/15 mix-blend-multiply blur-[80px] animate-blob [animation-delay:4s]" />
      
      {/* Dark mode specific overlays for better contrast could be handled via CSS variables, 
          but the mix-blend-multiply naturally darkens in dark mode. We can add a slight overlay 
          to ensure text readability. */}
      <div className="absolute inset-0 bg-[var(--ios-bg-primary)]/40 backdrop-blur-[100px]" />
    </div>
  );
};
