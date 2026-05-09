import React, { useState } from 'react';
import { api } from '../api';

export default function PDFExportModal({ caseId, onClose }) {
  const [sections, setSections] = useState({
    query_thread: true,
    enforcement_timeline: true,
    complaint_drafts: true,
    legal_basis: true,
    sources_cited: true,
    wiki_entries: false,
    attachments: true
  });
  
  const [isExporting, setIsExporting] = useState(false);

  const toggleSection = (section) => {
    setSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  };

  const generatePDF = async () => {
    setIsExporting(true);
    try {
      const response = await api.post(`/cases/${caseId}/export`, {
        include: {
          query_thread: sections.query_thread,
          enforcement_timeline: sections.enforcement_timeline,
          complaint_drafts: sections.complaint_drafts ? [] : [], // If true, backend gets all drafts for now, or we can leave empty and backend grabs them
          legal_basis: sections.legal_basis,
          sources_cited: sections.sources_cited,
          wiki_entries: sections.wiki_entries,
          attachments: sections.attachments
        }
      });
      
      // Download the PDF
      window.open(response.download_url, '_blank');
      onClose();
    } catch (err) {
      console.error(err);
      alert("Failed to export PDF: " + (err.detail || err.message));
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm overflow-y-auto py-xl" onClick={onClose}>
      <div 
        className="w-full max-w-[1000px] bg-surface rounded-xl shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] p-lg flex flex-col gap-lg border border-outline-variant/30 relative"
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <header className="flex justify-between items-center">
          <h2 className="font-h2 text-h2 text-primary">Export Case Summary</h2>
          <button 
            className="w-10 h-10 rounded-full flex items-center justify-center text-on-surface-variant hover:text-primary transition-colors shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] active:shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF]"
            onClick={onClose}
          >
            <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 0" }}>close</span>
          </button>
        </header>

        <div className="flex flex-col lg:flex-row gap-xl items-stretch">
          {/* Left Column: Configuration */}
          <div className="flex-1 flex flex-col gap-md">
            <p className="font-body-md text-body-md text-on-surface">Select the sections you wish to include in the PDF export.</p>
            
            {/* Checklist */}
            <div className="flex flex-col gap-sm mt-sm">
              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.query_thread} 
                  onChange={() => toggleSection('query_thread')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Full Query Thread</span>
              </label>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.enforcement_timeline} 
                  onChange={() => toggleSection('enforcement_timeline')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Enforcement Timeline</span>
              </label>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.complaint_drafts} 
                  onChange={() => toggleSection('complaint_drafts')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Complaint Drafts</span>
              </label>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.legal_basis} 
                  onChange={() => toggleSection('legal_basis')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Legal Basis</span>
              </label>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.sources_cited} 
                  onChange={() => toggleSection('sources_cited')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Sources</span>
              </label>
              
              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.attachments} 
                  onChange={() => toggleSection('attachments')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Attachments (Evidence)</span>
              </label>
            </div>
          </div>

          {/* Right Column: PDF Visual Preview */}
          <div className="w-[380px] hidden lg:flex flex-col gap-sm">
            <h3 className="font-label-caps text-label-caps text-primary uppercase tracking-widest text-center">Document Preview</h3>
            <div className="flex-1 bg-[#fcfcfc] rounded-lg shadow-[inset_4px_4px_12px_rgba(0,0,0,0.05),_4px_4px_12px_#E3DED1,_-4px_-4px_12px_#FFFFFF] p-md overflow-hidden relative border border-outline-variant/30 aspect-[1/1.414]">
              {/* Paper styling */}
              <div className="w-full h-full flex flex-col gap-sm text-[9px] text-on-surface-variant overflow-y-auto pr-1">
                {/* Header */}
                <div className="border-b border-outline-variant/50 pb-sm mb-xs flex justify-between items-end flex-shrink-0">
                  <div className="font-bold text-[14px] text-primary">NyayaSwasth Report</div>
                  <div className="text-[8px] uppercase text-on-surface-variant/80">Confidential Legal Summary</div>
                </div>

                {sections.query_thread && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">1. Query Thread</div>
                    <div className="bg-surface-container-low p-1.5 rounded border border-outline-variant/20">
                      <span className="font-bold text-primary">User:</span> ...
                    </div>
                  </div>
                )}
                {sections.enforcement_timeline && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">2. Enforcement Timeline</div>
                    <div className="flex gap-2">
                      <div className="w-1.5 h-1.5 rounded-full bg-primary-container mt-1"></div>
                      <div className="flex-1 text-on-surface">
                        <strong className="block text-primary">Timeline loaded...</strong>
                      </div>
                    </div>
                  </div>
                )}
                {sections.complaint_drafts && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">3. Complaint Drafts</div>
                    <div className="border border-outline-variant/30 p-2 rounded bg-surface/50 text-[8px] leading-relaxed">
                        Drafts included...
                    </div>
                  </div>
                )}

                {/* Footer of the paper */}
                <div className="mt-auto pt-sm border-t border-outline-variant/30 flex justify-center flex-shrink-0">
                  <div className="text-[8px] text-outline-variant font-bold">Confidential & Privileged</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Footer Actions */}
        <footer className="flex items-center justify-between mt-sm pt-sm border-t-0">
          <button 
            className="px-md py-sm rounded-full font-body-md text-on-surface-variant hover:text-primary transition-colors shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] active:shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF]"
            onClick={onClose}
            disabled={isExporting}
          >
            Cancel
          </button>
          
          <div className="flex gap-md">
            <button 
              className="px-lg py-sm rounded-full bg-primary-container text-on-secondary-fixed font-h3 text-[16px] shadow-[6px_6px_12px_#e68a2e,-6px_-6px_12px_#ffa838] active:shadow-[inset_4px_4px_8px_#d9822b,inset_-4px_-4px_8px_#ffb04f] flex items-center gap-base relative overflow-hidden group hover:opacity-90 transition-opacity disabled:opacity-50"
              onClick={generatePDF}
              disabled={isExporting}
            >
              <span className="relative z-10">{isExporting ? 'Generating...' : 'Generate PDF'}</span>
              <span className={`material-symbols-outlined relative z-10 ${isExporting ? 'animate-spin' : ''}`} style={{ fontVariationSettings: "'FILL' 0" }}>{isExporting ? 'sync' : 'download'}</span>
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
