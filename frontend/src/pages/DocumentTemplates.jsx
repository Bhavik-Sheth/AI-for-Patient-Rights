import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';

export default function DocumentTemplates() {
  const navigate = useNavigate();
  const [selectedTpl, setSelectedTpl] = useState(null);
  const [cases, setCases] = useState([]);
  const [showCaseModal, setShowCaseModal] = useState(false);

  useEffect(() => {
    if (showCaseModal) {
      api.get('/cases').then(setCases).catch(console.error);
    }
  }, [showCaseModal]);

  const handleUseTemplate = (tpl) => {
    setSelectedTpl(tpl);
    setShowCaseModal(true);
  };

  const selectCase = (caseId) => {
    // Navigate to case dashboard and possibly trigger the template flow
    // For now, just navigate. We can pass template info via state or localStorage.
    localStorage.setItem(`pending_template_${caseId}`, JSON.stringify(selectedTpl));
    navigate(`/cases/${caseId}`);
  };

  const templates = [
    // ... same templates array
    {
      category: "Negligence",
      categoryColor: "text-primary-container",
      categoryBg: "bg-surface-container-high",
      icon: "local_hospital",
      iconColor: "text-primary-container",
      title: "Hospital Grievance Notice",
      to: "Chief Medical Officer",
      description: "A formal first-step communication to hospital administration outlining specific complaints regarding standard of care, staff behavior, or facility issues."
    },
    {
      category: "Malpractice",
      categoryColor: "text-on-secondary-fixed",
      categoryBg: "bg-secondary-fixed",
      icon: "gavel",
      iconColor: "text-secondary",
      title: "State Medical Council Complaint",
      to: "Disciplinary Committee",
      description: "Official format for reporting professional misconduct or gross negligence by a registered medical practitioner to the statutory state authority."
    },
    {
      category: "Billing",
      categoryColor: "text-on-tertiary-fixed",
      categoryBg: "bg-tertiary-fixed",
      icon: "receipt_long",
      iconColor: "text-tertiary",
      title: "Consumer Forum Petition",
      to: "District Commission",
      description: "Draft petition under the Consumer Protection Act for deficiency in medical services, excessive billing, or unfair trade practices by healthcare providers."
    },
    {
      category: "Records",
      categoryColor: "text-on-surface-variant",
      categoryBg: "bg-surface-container-high",
      icon: "find_in_page",
      iconColor: "text-primary",
      title: "RTI Application",
      to: "Public Information Officer",
      description: "Standard application to request medical records, post-mortem reports, or procedural details from government hospitals under the Right to Information Act."
    },
    {
      category: "Records",
      categoryColor: "text-on-surface-variant",
      categoryBg: "bg-surface-container-high",
      icon: "folder_shared",
      iconColor: "text-primary",
      title: "Medical Records Request",
      to: "Hospital Administration",
      description: "Formal demand letter citing patient rights to obtain complete copies of indoor case papers, test reports, and discharge summaries from private facilities."
    }
  ];

  return (
    <div className="p-gutter lg:p-lg pb-xl max-w-screen-xl mx-auto w-full flex-1">
      {/* Page Header & Filters */}
      <div className="mb-lg">
        <h1 className="font-h1 text-h1 text-on-surface mb-xs">Document Templates</h1>
        <p className="font-body-lg text-body-lg text-on-surface-variant mb-md max-w-2xl">
          Access professionally drafted legal templates designed specifically for healthcare grievances and patient rights enforcement.
        </p>

        {/* Filter Pills */}
        <div className="flex flex-wrap gap-sm mt-md">
          <button className="px-md py-sm rounded-full font-body-md text-body-md bg-surface text-primary font-bold shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF]">
            All Templates
          </button>
          <button className="px-md py-sm rounded-full font-body-md text-body-md bg-surface text-on-surface-variant hover:text-primary transition-colors shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 active:shadow-[inset_4px_4px_8px_#E3DED1]">
            Negligence
          </button>
          <button className="px-md py-sm rounded-full font-body-md text-body-md bg-surface text-on-surface-variant hover:text-primary transition-colors shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 active:shadow-[inset_4px_4px_8px_#E3DED1]">
            Billing Disputes
          </button>
          <button className="px-md py-sm rounded-full font-body-md text-body-md bg-surface text-on-surface-variant hover:text-primary transition-colors shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 active:shadow-[inset_4px_4px_8px_#E3DED1]">
            Right to Information
          </button>
          <button className="px-md py-sm rounded-full font-body-md text-body-md bg-surface text-on-surface-variant hover:text-primary transition-colors shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 active:shadow-[inset_4px_4px_8px_#E3DED1]">
            Medical Records
          </button>
        </div>
      </div>

      {/* Template Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-lg">
        {templates.map((tpl, idx) => (
          <div key={idx} className="bg-surface rounded-xl p-md shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] flex flex-col hover:scale-[1.01] transition-transform duration-300 cursor-pointer border border-outline-variant/10">
            <div className="flex justify-between items-start mb-md">
              <div className={`w-12 h-12 rounded-full shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] flex items-center justify-center ${tpl.iconColor}`}>
                <span className="material-symbols-outlined text-[28px]">{tpl.icon}</span>
              </div>
              <span className={`px-sm py-xs rounded-full font-label-caps text-label-caps uppercase tracking-widest shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] ${tpl.categoryBg} ${tpl.categoryColor}`}>
                {tpl.category}
              </span>
            </div>
            
            <h3 className="font-h3 text-h3 text-primary mb-xs">{tpl.title}</h3>
            <p className="font-label-caps text-label-caps text-on-surface-variant uppercase mb-sm">To: {tpl.to}</p>
            <p className="font-body-md text-body-md text-on-surface-variant flex-1 line-clamp-3">
              {tpl.description}
            </p>
            
            <button 
              onClick={() => handleUseTemplate(tpl)}
              className="mt-md bg-primary-container text-on-primary-container rounded-full px-md py-sm font-label-caps text-label-caps uppercase inline-flex items-center justify-center gap-xs shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 transition-opacity active:shadow-[inset_4px_4px_8px_#69380020] self-start"
            >
              Use Template <span className="material-symbols-outlined text-[16px]">arrow_forward</span>
            </button>
          </div>
        ))}

        {/* Empty State / Request New Template */}
        <div className="bg-surface rounded-xl p-md shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] flex flex-col items-center justify-center text-center min-h-[300px] border-2 border-dashed border-outline-variant opacity-80">
          <div className="w-16 h-16 rounded-full bg-surface shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] flex items-center justify-center text-outline mb-md">
            <span className="material-symbols-outlined text-[32px]">post_add</span>
          </div>
          <h3 className="font-h3 text-h3 text-on-surface-variant mb-xs">Can't find what you need?</h3>
          <p className="font-body-md text-body-md text-on-surface-variant mb-md max-w-[200px]">
            Request a custom document template from our legal experts.
          </p>
          <button className="bg-surface text-primary rounded-full px-md py-sm font-label-caps text-label-caps uppercase inline-flex items-center justify-center shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 transition-opacity active:shadow-[inset_4px_4px_8px_#E3DED1]">
            Request Template
          </button>
        </div>
      </div>

      {showCaseModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm" onClick={() => setShowCaseModal(false)}>
          <div className="bg-surface rounded-xl p-lg shadow-xl w-full max-w-[512px] relative border border-outline-variant/30" onClick={e => e.stopPropagation()}>
            <button className="absolute top-md right-md text-on-surface-variant hover:text-primary transition-colors p-xs rounded-full hover:bg-surface-container-highest" onClick={() => setShowCaseModal(false)}>
              <span className="material-symbols-outlined">close</span>
            </button>
            <h3 className="font-h2 text-h2 text-primary mb-md">Select Case</h3>
            <p className="font-body-md text-on-surface-variant mb-lg">Choose a case to apply the "{selectedTpl?.title}" template to.</p>
            
            <div className="flex flex-col gap-sm max-h-[300px] overflow-y-auto pr-xs">
              {cases.length > 0 ? cases.map(c => (
                <button 
                  key={c.case_id}
                  onClick={() => selectCase(c.case_id)}
                  className="w-full text-left p-md bg-surface-container-high rounded-xl shadow-[4px_4px_8px_#E3DED1] hover:shadow-[inset_2px_2px_4px_rgba(0,0,0,0.1)] transition-all flex flex-col gap-xs"
                >
                  <span className="font-h3 text-primary">{c.name}</span>
                  <span className="text-xs text-on-surface-variant line-clamp-1">{c.description}</span>
                </button>
              )) : (
                <p className="text-center py-xl text-on-surface-variant">No active cases found. Create a case first.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
