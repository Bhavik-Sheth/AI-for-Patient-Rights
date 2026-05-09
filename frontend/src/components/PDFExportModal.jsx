import React, { useState } from 'react';

export default function PDFExportModal({ onClose }) {
  const [sections, setSections] = useState({
    queryThread: true,
    enforcementTimeline: true,
    complaintDrafts: true,
    initialLetter: true,
    followUpNotice: true,
    legalBasis: false,
    sources: true,
    wiki: false
  });

  const toggleSection = (section) => {
    setSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  };

  const generatePDF = () => {
    console.log("Generating PDF with sections:", sections);
    // You could set a state here to show it's downloaded, but for now we'll just log.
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
            {/* Case Meta */}
            <div className="bg-surface-container-low rounded-lg p-sm shadow-[inset_6px_6px_12px_#E3DED1,inset_-6px_-6px_12px_#FFFFFF] flex flex-col gap-xs">
              <span className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest">Case: Medical Negligence #204</span>
              <span className="font-label-caps text-label-caps text-on-surface-variant uppercase tracking-widest">Date: 24 Oct 2023</span>
            </div>
            
            <p className="font-body-md text-body-md text-on-surface">Select the sections you wish to include in the PDF export.</p>
            
            {/* Checklist */}
            <div className="flex flex-col gap-sm mt-sm">
              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.queryThread} 
                  onChange={() => toggleSection('queryThread')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Full Query Thread</span>
              </label>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.enforcementTimeline} 
                  onChange={() => toggleSection('enforcementTimeline')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Enforcement Timeline</span>
              </label>

              <div className="flex flex-col gap-xs">
                <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                  <input 
                    checked={sections.complaintDrafts} 
                    onChange={() => {
                      const newVal = !sections.complaintDrafts;
                      setSections(prev => ({ ...prev, complaintDrafts: newVal, initialLetter: newVal, followUpNotice: newVal }));
                    }}
                    className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                    type="checkbox"
                  />
                  <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Complaint Drafts</span>
                </label>
                
                <div className="pl-xl flex flex-col gap-xs">
                  <label className="flex items-center gap-sm p-xs rounded-md hover:bg-surface-container-low transition-colors cursor-pointer">
                    <input 
                      checked={sections.initialLetter} 
                      onChange={() => toggleSection('initialLetter')}
                      className="appearance-none w-5 h-5 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[14px] before:text-on-secondary-fixed before:font-bold" 
                      type="checkbox"
                    />
                    <span className="font-body-md text-body-md text-on-surface-variant text-sm">Initial Letter</span>
                  </label>
                  <label className="flex items-center gap-sm p-xs rounded-md hover:bg-surface-container-low transition-colors cursor-pointer">
                    <input 
                      checked={sections.followUpNotice} 
                      onChange={() => toggleSection('followUpNotice')}
                      className="appearance-none w-5 h-5 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[14px] before:text-on-secondary-fixed before:font-bold" 
                      type="checkbox"
                    />
                    <span className="font-body-md text-body-md text-on-surface-variant text-sm">Follow-up Notice</span>
                  </label>
                </div>
              </div>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.legalBasis} 
                  onChange={() => toggleSection('legalBasis')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Legal Basis</span>
              </label>

              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.sources} 
                  onChange={() => toggleSection('sources')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Sources</span>
              </label>
              
              <label className="flex items-center gap-sm p-sm rounded-lg hover:bg-surface-container-highest transition-colors cursor-pointer group">
                <input 
                  checked={sections.wiki} 
                  onChange={() => toggleSection('wiki')}
                  className="appearance-none w-6 h-6 rounded-md bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] relative cursor-pointer outline-none flex items-center justify-center checked:bg-primary-container checked:shadow-[inset_3px_3px_6px_#d9822b,inset_-3px_-3px_6px_#ffb04f] before:content-[''] checked:before:content-['check'] before:font-['Material_Symbols_Outlined'] before:text-[16px] before:text-on-secondary-fixed before:font-bold" 
                  type="checkbox"
                />
                <span className="font-body-md text-body-md text-on-background group-hover:text-primary transition-colors">Wiki</span>
              </label>
            </div>

            {/* Filename Preview */}
            <div className="mt-md flex flex-col gap-base">
              <label className="font-label-caps text-label-caps text-primary uppercase tracking-widest" htmlFor="filename">Filename</label>
              <div className="relative flex items-center">
                <input 
                  id="filename" 
                  type="text" 
                  defaultValue="NyayaSwasth_MedNeg204_24Oct2023"
                  className="w-full bg-surface-container-low text-on-secondary-fixed shadow-[inset_6px_6px_12px_#E3DED1,inset_-6px_-6px_12px_#FFFFFF] border-none rounded-lg py-sm px-md font-body-md focus:ring-0 focus:outline-none placeholder-on-surface-variant pr-xl" 
                />
                <span className="absolute right-md font-body-md text-on-surface-variant">.pdf</span>
              </div>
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
                  <div className="text-[8px] uppercase text-on-surface-variant/80">Case #204 • 24 Oct 2023</div>
                </div>

                {sections.queryThread && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">1. Query Thread</div>
                    <div className="bg-surface-container-low p-1.5 rounded border border-outline-variant/20">
                      <span className="font-bold text-primary">User:</span> My father was admitted for a severe stomach ache on Oct 20. They diagnosed appendicitis but didn't operate until Oct 22. By then it ruptured, causing sepsis. Is this negligence?
                    </div>
                    <div className="bg-surface-container-low p-1.5 rounded border border-outline-variant/20">
                      <span className="font-bold text-secondary">Assistant:</span> Yes, an unreasonable delay in an emergency appendectomy that results in a rupture can constitute medical negligence (deficiency in service). You have grounds to file a complaint.
                    </div>
                  </div>
                )}

                {sections.enforcementTimeline && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">2. Enforcement Timeline</div>
                    <div className="flex gap-2">
                      <div className="w-1.5 h-1.5 rounded-full bg-primary-container mt-1"></div>
                      <div className="flex-1 text-on-surface">
                        <strong className="block text-primary">24 Oct 2023 (Today)</strong>
                        Draft and send the initial grievance letter to the hospital's administration/CMO.
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <div className="w-1.5 h-1.5 rounded-full bg-outline-variant mt-1"></div>
                      <div className="flex-1 text-on-surface">
                        <strong className="block text-on-surface-variant">07 Nov 2023 (Expected)</strong>
                        Deadline for hospital response (14 days). If unsatisfactory, send follow-up notice or proceed to State Medical Council.
                      </div>
                    </div>
                  </div>
                )}

                {sections.complaintDrafts && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">3. Complaint Drafts</div>
                    {sections.initialLetter && (
                      <div className="border border-outline-variant/30 p-2 rounded bg-surface/50 text-[8px] leading-relaxed">
                        <div className="font-bold text-[9px] text-primary mb-1 underline">Initial Letter to Hospital</div>
                        To: Chief Medical Officer, City Hospital<br/>
                        Subject: Formal Grievance regarding delayed appendectomy (Patient ID: 9021)<br/><br/>
                        Dear Sir/Madam,<br/>
                        I am writing to formally lodge a grievance regarding the treatment of my father, admitted on Oct 20. Despite a clear diagnosis of appendicitis, surgery was unjustifiably delayed by 48 hours, resulting in a rupture and subsequent sepsis...
                      </div>
                    )}
                    {sections.followUpNotice && (
                      <div className="border border-outline-variant/30 p-2 rounded bg-surface/50 text-[8px] leading-relaxed mt-1">
                        <div className="font-bold text-[9px] text-primary mb-1 underline">Follow-up Notice</div>
                        To: Hospital Administration<br/>
                        Subject: Second Notice - Unresolved Grievance (Ref: Oct 24 Letter)<br/><br/>
                        This serves as a formal follow-up to our initial grievance filed on Oct 24. We have not received a satisfactory explanation for the surgical delay...
                      </div>
                    )}
                  </div>
                )}

                {sections.legalBasis && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">4. Legal Basis</div>
                    <p className="text-justify text-on-surface">
                      Under the <strong>Consumer Protection Act, 2019</strong>, healthcare is considered a "service". A failure to provide standard care (e.g., timely emergency surgery) qualifies as a "deficiency in service". Furthermore, the Supreme Court has established that hospitals are vicariously liable for the negligence of their staff.
                    </p>
                  </div>
                )}

                {sections.sources && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">5. Sources & Precedents</div>
                    <div className="flex items-start gap-1"><span className="text-primary mt-0.5">🔗</span><span>Indian Medical Association v. V.P. Shantha (1995) 6 SCC 651 - Healthcare falls under CPA.</span></div>
                    <div className="flex items-start gap-1"><span className="text-primary mt-0.5">🔗</span><span>National Consumer Disputes Redressal Commission (NCDRC) judgments on surgical delays.</span></div>
                  </div>
                )}

                {sections.wiki && (
                  <div className="animate-fade-in flex flex-col gap-1 mb-2">
                    <div className="font-bold text-[10px] text-on-background uppercase mb-1">6. Wiki Appendix</div>
                    <p><strong>Medical Negligence:</strong> An act or omission by a medical professional that deviates from the accepted medical standard of care.</p>
                    <p><strong>Sepsis:</strong> A life-threatening complication of an infection (in this case, from the ruptured appendix).</p>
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
          >
            Cancel
          </button>
          
          <div className="flex gap-md">
            <button 
              className="px-md py-sm rounded-full bg-surface text-primary font-h3 text-[16px] shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] active:shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] flex items-center gap-xs hover:opacity-90 transition-opacity"
              onClick={onClose}
            >
              Done
            </button>
            <button 
              className="px-lg py-sm rounded-full bg-primary-container text-on-secondary-fixed font-h3 text-[16px] shadow-[6px_6px_12px_#e68a2e,-6px_-6px_12px_#ffa838] active:shadow-[inset_4px_4px_8px_#d9822b,inset_-4px_-4px_8px_#ffb04f] flex items-center gap-base relative overflow-hidden group hover:opacity-90 transition-opacity"
              onClick={generatePDF}
            >
              <span className="relative z-10">Generate PDF</span>
              <span className="material-symbols-outlined relative z-10" style={{ fontVariationSettings: "'FILL' 0" }}>download</span>
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
