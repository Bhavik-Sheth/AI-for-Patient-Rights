import React, { useState } from 'react';

export default function StateSelectionModal({ onClose }) {
  const states = [
    { name: "Delhi", code: "DL" },
    { name: "Karnataka", code: "KA" },
    { name: "Tamil Nadu", code: "TN" },
    { name: "Gujarat", code: "GJ" },
    { name: "Uttar Pradesh", code: "UP" },
    { name: "West Bengal", code: "WB" },
    { name: "Rajasthan", code: "RJ" },
    { name: "Kerala", code: "KL" },
    { name: "Punjab", code: "PB" },
    { name: "Haryana", code: "HR" },
    { name: "Assam", code: "AS" },
  ];

  const [selectedState, setSelectedState] = useState("MH");

  return (
    <div className="fixed inset-0 bg-surface/80 backdrop-blur-sm z-50 flex items-center justify-center p-gutter" onClick={onClose}>
      <div 
        className="w-full max-w-[480px] bg-surface rounded-xl shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] p-lg flex flex-col gap-lg border border-outline-variant/30"
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex justify-between items-center">
          <h2 className="font-h3 text-h3 text-primary">Change Your State</h2>
          <button 
            className="w-10 h-10 rounded-full flex items-center justify-center text-on-surface-variant hover:text-primary transition-colors shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF]"
            onClick={onClose}
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>

        {/* Search Input */}
        <div className="relative w-full">
          <span className="absolute inset-y-0 left-0 flex items-center pl-sm text-on-surface-variant">
            <span className="material-symbols-outlined">search</span>
          </span>
          <input 
            className="w-full bg-surface-container-high text-on-surface placeholder-on-surface-variant/70 border-none rounded-lg shadow-[inset_8px_8px_16px_#E3DED1,inset_-8px_-8px_16px_#FFFFFF] py-sm pl-xl pr-sm focus:ring-2 focus:ring-primary-container focus:outline-none font-body-md text-body-md" 
            placeholder="Search state or territory..." 
            type="text"
          />
        </div>

        {/* Scrollable Grid */}
        <div className="overflow-y-auto max-h-[360px] scrollbar-hide pr-xs -mr-xs">
          <div className="grid grid-cols-2 gap-md pb-xs">
            {/* Selected State Pill */}
            <button 
              className={`group flex items-center justify-between p-sm rounded-lg border border-transparent focus:outline-none ${selectedState === 'MH' ? 'bg-primary-container text-on-primary-container shadow-[inset_8px_8px_16px_rgba(105,56,0,0.2)]' : 'bg-surface text-on-surface shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] hover:border-primary-container'}`}
              onClick={() => setSelectedState('MH')}
            >
              <span className="font-body-md text-body-md font-semibold truncate">Maharashtra</span>
              <span className="font-label-caps text-label-caps opacity-80">MH</span>
            </button>
            
            {/* Unselected State Pills */}
            {states.map(state => (
              <button 
                key={state.code}
                className={`group flex items-center justify-between p-sm rounded-lg border border-transparent focus:outline-none transition-colors ${selectedState === state.code ? 'bg-primary-container text-on-primary-container shadow-[inset_8px_8px_16px_rgba(105,56,0,0.2)]' : 'bg-surface text-on-surface shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] hover:border-primary-container'}`}
                onClick={() => setSelectedState(state.code)}
              >
                <span className="font-body-md text-body-md truncate">{state.name}</span>
                <span className={`font-label-caps text-label-caps ${selectedState === state.code ? 'opacity-80' : 'text-on-surface-variant group-hover:text-primary'}`}>{state.code}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Footer Actions & Disclaimer */}
        <div className="flex flex-col gap-md pt-base">
          <p className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest text-center px-sm">
            Changing state updates your legal jurisdiction context and may affect available rights library content.
          </p>
          <button 
            className="w-full bg-primary-container text-on-primary-container font-h3 text-h3 font-bold py-sm rounded-lg shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] active:shadow-[inset_6px_6px_12px_rgba(105,56,0,0.2)] transition-all"
            onClick={onClose}
          >
            Confirm Selection
          </button>
        </div>
      </div>
    </div>
  );
}
