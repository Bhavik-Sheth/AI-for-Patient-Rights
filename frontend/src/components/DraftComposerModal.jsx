import { useState, useEffect } from 'react';
import { api } from '../api';

export default function DraftComposerModal({ caseId, templateId, onClose, onDraftComplete }) {
  const [draft, setDraft] = useState(null);
  const [loading, setLoading] = useState(true);
  const [activeVarIndex, setActiveVarIndex] = useState(0);
  const [inputValue, setInputValue] = useState("");
  const [processing, setProcessing] = useState(false);

  useEffect(() => {
    const initDraft = async () => {
      try {
        const response = await api.post('/draft-complaint', {
          template_id: templateId,
          case_id: caseId
        });
        setDraft(response);
      } catch (error) {
        console.error("Failed to init draft:", error);
      } finally {
        setLoading(false);
      }
    };
    initDraft();
  }, [templateId, caseId]);

  const handleNextVariable = async () => {
    if (!inputValue.trim()) return;
    
    const currentVar = draft.missing_variables[activeVarIndex];
    setProcessing(true);
    
    try {
      const response = await api.patch(`/cases/${caseId}/drafts/${draft.draft_id}`, {
        variables: { [currentVar.key]: inputValue }
      });
      setDraft(response);
      setInputValue("");
      
      // Keep index at 0 since the missing_variables list shrinks
    } catch (error) {
      console.error("Failed to update draft:", error);
    } finally {
      setProcessing(false);
    }
  };

  const handleFinalize = async () => {
    setProcessing(true);
    try {
      await api.patch(`/cases/${caseId}/drafts/${draft.draft_id}`, {
        action: 'finalize'
      });
      onDraftComplete();
    } catch (error) {
      console.error("Failed to finalize:", error);
    } finally {
      setProcessing(false);
    }
  };

  const handleCopy = () => {
    if (draft?.rendered_letter) {
      navigator.clipboard.writeText(draft.rendered_letter);
      alert("Copied to clipboard!");
    }
  };

  if (loading) return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm">
      <div className="bg-surface rounded-xl p-xl shadow-xl flex items-center gap-md">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
        <p className="font-body-lg text-on-surface">Initializing Draft Composer...</p>
      </div>
    </div>
  );

  if (!draft) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm" onClick={onClose}>
      <div className="bg-surface rounded-xl shadow-xl w-full max-w-4xl h-[80vh] flex flex-col relative overflow-hidden" onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div className="bg-surface-container flex items-center justify-between p-md border-b border-outline-variant">
          <div>
            <h2 className="font-h2 text-h2 text-primary">{draft.template_name || 'Draft Composer'}</h2>
            <p className="font-body-md text-on-surface-variant">To: {draft.authority_name}</p>
          </div>
          <button className="text-on-surface-variant hover:text-primary transition-colors p-xs rounded-full hover:bg-surface-container-highest" onClick={onClose}>
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>

        <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
          {/* Left Panel: Variable Collection */}
          <div className="w-full md:w-1/3 bg-surface-container-lowest p-md flex flex-col border-r border-outline-variant overflow-y-auto">
            <h3 className="font-h3 text-h3 text-on-surface mb-md">Fill Missing Details</h3>
            
            {draft.status === 'incomplete' && draft.missing_variables.length > 0 ? (
              <div className="flex-1 flex flex-col">
                <div className="mb-md">
                  <div className="flex justify-between text-xs text-on-surface-variant font-label-caps mb-sm">
                    <span>Question {draft.variables_used ? Object.keys(draft.variables_used).length + 1 : 1}</span>
                    <span>{draft.missing_variables.length} remaining</span>
                  </div>
                  <div className="w-full bg-surface-variant h-1.5 rounded-full overflow-hidden">
                     <div className="bg-primary h-full" style={{ width: `${(Object.keys(draft.variables_used).length / (Object.keys(draft.variables_used).length + draft.missing_variables.length)) * 100}%` }}></div>
                  </div>
                </div>

                <div className="bg-surface rounded-xl p-md shadow-[inset_2px_2px_4px_#E3DED1] border border-outline-variant flex-1 flex flex-col">
                  <label className="font-body-lg text-on-surface mb-sm font-bold">
                    {draft.missing_variables[0].label}
                  </label>
                  
                  {draft.missing_variables[0].type === 'textarea' ? (
                    <textarea 
                      className="w-full flex-1 min-h-[100px] bg-surface-container-lowest rounded-md p-sm font-body-md border border-primary focus:outline-none focus:ring-2 resize-none"
                      value={inputValue}
                      onChange={(e) => setInputValue(e.target.value)}
                      placeholder="Type your answer here..."
                      autoFocus
                    />
                  ) : (
                    <input 
                      type={draft.missing_variables[0].type === 'date' ? 'date' : 'text'}
                      className="w-full bg-surface-container-lowest rounded-md p-sm font-body-md border border-primary focus:outline-none focus:ring-2"
                      value={inputValue}
                      onChange={(e) => setInputValue(e.target.value)}
                      placeholder="Type your answer here..."
                      autoFocus
                    />
                  )}
                  
                  <button 
                    className="mt-md bg-primary text-on-primary py-sm rounded-lg font-bold shadow hover:opacity-90 disabled:opacity-50 flex items-center justify-center gap-xs"
                    onClick={handleNextVariable}
                    disabled={!inputValue.trim() || processing}
                  >
                    {processing ? <span className="material-symbols-outlined animate-spin text-sm">sync</span> : 'Save & Next'}
                    {!processing && <span className="material-symbols-outlined text-sm">arrow_forward</span>}
                  </button>
                </div>
              </div>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-center p-md">
                <span className="material-symbols-outlined text-4xl text-tertiary mb-sm">check_circle</span>
                <p className="font-h3 text-h3 text-on-surface mb-xs">All details collected!</p>
                <p className="font-body-md text-on-surface-variant mb-lg">Your letter has been drafted and smoothed by the AI. Review it on the right.</p>
                
                {draft.status === 'draft' && (
                  <button 
                    className="w-full bg-tertiary-container text-on-tertiary-container py-sm rounded-lg font-bold shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-90 flex items-center justify-center gap-xs"
                    onClick={handleFinalize}
                    disabled={processing}
                  >
                    {processing ? 'Finalizing...' : 'Finalize Letter'}
                  </button>
                )}
              </div>
            )}
            
            {draft.filing_instructions && (
              <div className="mt-md bg-secondary-container/30 p-sm rounded-lg border border-secondary-container text-sm">
                <p className="font-bold text-secondary flex items-center gap-xs mb-xs"><span className="material-symbols-outlined text-[16px]">info</span> Filing Instructions</p>
                <p className="text-on-surface">{draft.filing_instructions}</p>
              </div>
            )}
          </div>

          {/* Right Panel: Letter Preview */}
          <div className="w-full md:w-2/3 bg-surface p-lg overflow-y-auto relative">
            <h3 className="font-h3 text-h3 text-on-surface mb-md flex items-center justify-between">
              Preview
              {draft.status !== 'incomplete' && (
                <button onClick={handleCopy} className="text-primary text-sm flex items-center gap-xs hover:underline">
                  <span className="material-symbols-outlined text-[16px]">content_copy</span> Copy Text
                </button>
              )}
            </h3>
            
            {draft.rendered_letter ? (
              <div className="bg-white text-black p-xl rounded border shadow-sm font-serif min-h-full whitespace-pre-wrap leading-relaxed relative">
                {draft.status === 'draft' && (
                  <div className="absolute inset-0 bg-white/50 backdrop-blur-[1px] flex items-center justify-center z-10 pointer-events-none">
                    <span className="border-4 border-error text-error text-4xl font-bold p-md rounded-lg transform -rotate-12 opacity-30 tracking-widest uppercase">DRAFT</span>
                  </div>
                )}
                {draft.rendered_letter}
              </div>
            ) : (
              <div className="bg-surface-container-lowest border border-dashed border-outline-variant h-full rounded-xl flex items-center justify-center text-on-surface-variant font-body-lg p-xl text-center">
                Fill the missing details on the left to generate your customized legal complaint.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
