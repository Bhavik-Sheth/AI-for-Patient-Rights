import React from 'react';

export default function EmergencyRightsModal({ onClose }) {
  const cards = [
    { title: "Right to Emergency Treatment", icon: "local_hospital", text: "Hospitals cannot refuse emergency medical care citing inability to pay or lack of police clearance.", source: "Pt. Parmanand Katara Case" },
    { title: "Right to Information", icon: "info", text: "You have the right to know your diagnosis, treatment plan, risks involved, and expected costs upfront.", source: "Clinical Establishments Act" },
    { title: "Right to Informed Consent", icon: "edit_document", text: "No procedure or surgery can be performed without explicit, documented consent from the patient or guardian.", source: "MCI Regulations 2002" },
    { title: "Right to Confidentiality", icon: "lock", text: "Your medical records and health status must be kept strictly confidential by healthcare providers.", source: "MCI Regulations 2002" },
    { title: "Right to Second Opinion", icon: "groups", text: "Patients can seek an independent medical opinion, and hospitals must facilitate sharing records for this purpose.", source: "Patient Charter, MoHFW" },
    { title: "Right to Transparent Billing", icon: "receipt_long", text: "Hospitals must provide an itemized, detailed bill and display tariff charts prominently in the facility.", source: "Clinical Establishments Act" },
    { title: "Right to Medical Records", icon: "folder_open", text: "You are entitled to receive a copy of your medical records and investigation reports within 72 hours of request.", source: "MCI Regulations 2002" },
    { title: "Right against Discrimination", icon: "balance", text: "Medical care cannot be denied based on illness (like HIV), religion, caste, gender, or social status.", source: "Constitution of India (Art 21)" }
  ];

  return (
    <div className="fixed inset-0 z-50 bg-on-background/50 backdrop-blur-sm flex items-center justify-center p-md font-body-md text-on-surface" onClick={onClose}>
      <div 
        className="w-full max-w-[600px] bg-surface rounded-xl flex flex-col max-h-[90vh] overflow-hidden relative shadow-[10px_10px_30px_rgba(227,222,209,0.8),-10px_-10px_30px_rgba(255,255,255,0.8)] border border-outline-variant/30"
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <header className="p-lg flex items-center justify-between shrink-0 bg-surface z-20 shadow-[0_10px_30px_-15px_rgba(227,222,209,0.5)]">
          <div className="flex items-center gap-sm">
            <span className="material-symbols-outlined text-tertiary text-h2" style={{ fontVariationSettings: "'FILL' 1" }}>shield</span>
            <h2 className="font-h2 text-h2 text-on-surface">Your Rights Right Now</h2>
          </div>
          <button 
            className="w-10 h-10 rounded-full flex items-center justify-center text-on-surface-variant hover:text-on-surface transition-colors shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] active:shadow-[inset_4px_4px_8px_#E3DED1]"
            onClick={onClose}
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        </header>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto px-lg py-lg flex flex-col gap-lg bg-surface">
          {cards.map((card, idx) => (
            <article key={idx} className="bg-surface p-md rounded-lg shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] flex flex-col gap-sm">
              <div className="flex justify-between items-start gap-sm">
                <h3 className="font-h3 text-h3 text-on-surface leading-tight">{card.title}</h3>
                <span className="material-symbols-outlined text-tertiary shrink-0">{card.icon}</span>
              </div>
              <p className="font-body-md text-body-md text-on-surface-variant line-clamp-2">{card.text}</p>
              <div className="flex items-center justify-between mt-xs">
                <span className="font-label-caps text-label-caps text-tertiary uppercase">{card.source}</span>
                <button 
                  className="font-body-md text-primary font-semibold flex items-center gap-xs hover:opacity-80 transition-opacity"
                  onClick={onClose}
                >
                  Start a Case <span className="material-symbols-outlined text-sm">arrow_forward</span>
                </button>
              </div>
            </article>
          ))}
        </div>

        {/* Sticky Footer */}
        <footer className="p-lg bg-surface z-20 shrink-0 flex flex-col gap-md shadow-[0_-10px_30px_-15px_rgba(227,222,209,0.8)]">
          <button 
            className="bg-primary-container text-on-primary-container font-h3 text-h3 py-md px-md rounded-lg shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] active:shadow-[inset_4px_4px_8px_#69380020] transition-all w-full flex items-center justify-center gap-sm"
            onClick={onClose}
          >
            Start a New Case
            <span className="material-symbols-outlined">add_circle</span>
          </button>
          <p className="font-label-caps text-label-caps text-on-surface-variant text-center opacity-70 px-lg">
            This information is for educational purposes. For immediate medical emergencies, please dial national emergency services.
          </p>
        </footer>
      </div>
    </div>
  );
}
