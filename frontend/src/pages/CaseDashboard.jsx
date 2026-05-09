import { useState, useEffect } from 'react';
import { Link, useParams } from 'react-router-dom';
import FileAttachmentModal from '../components/FileAttachmentModal';
import PDFExportModal from '../components/PDFExportModal';
import { api, streamRequest } from '../api';

export default function CaseDashboard() {
  const { id } = useParams();
  const [caseData, setCaseData] = useState(null);
  const [isEditingName, setIsEditingName] = useState(false);
  const [editedName, setEditedName] = useState('');
  const [timeline, setTimeline] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showExportModal, setShowExportModal] = useState(false);
  const [showLegalModal, setShowLegalModal] = useState(false);
  const [showFileModal, setShowFileModal] = useState(false);
  const [expandedSteps, setExpandedSteps] = useState({});
  const [chatInput, setChatInput] = useState('');
  const [messages, setMessages] = useState([]);

  // Suggestions state
  const [suggestions, setSuggestions] = useState(null);
  const [generatingSuggestions, setGeneratingSuggestions] = useState(false);
  const [editingIndex, setEditingIndex] = useState(null);
  const [editValue, setEditValue] = useState("");

  const fetchData = async () => {
    try {
      const [caseRes, timelineRes] = await Promise.all([
        api.get(`/cases/${id}`),
        api.get(`/cases/${id}/timeline`)
      ]);
      setCaseData(caseRes);
      setTimeline(timelineRes);
      
      if (caseRes.suggested_actions) {
        setSuggestions(caseRes.suggested_actions);
      }
      
      if (caseRes.queries && caseRes.queries.length > 0) {
        const msgs = [];
        caseRes.queries.forEach(q => {
          msgs.push({ role: 'user', content: q.user_query });
          msgs.push({ role: 'assistant', content: q.llm_response });
        });
        setMessages(msgs);
      }

      return caseRes;
    } catch (error) {
      console.error("Failed to fetch case data:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData().then((caseRes) => {
      if (caseRes) {
        const initialQuery = localStorage.getItem(`initial_query_${id}`);
        if (initialQuery && (!caseRes.queries || caseRes.queries.length === 0)) {
          localStorage.removeItem(`initial_query_${id}`);
          sendQuery(initialQuery);
        }
      }
    });
  }, [id]);

  // Auto-enforce logic
  useEffect(() => {
    if (caseData && caseData.grievance_type && !caseData.enforcement) {
      const loadPathway = async () => {
        try {
          const response = await api.post('/enforce', {
            grievance_type: caseData.grievance_type,
            state_code: caseData.state_code || 'MH',
            case_id: id
          });
          setCaseData(prev => ({ ...prev, enforcement: response }));
          const timelineRes = await api.get(`/cases/${id}/timeline`);
          setTimeline(timelineRes);
        } catch (err) {
          console.error("Failed to load enforcement pathway", err);
        }
      };
      loadPathway();
    }
  }, [caseData?.grievance_type, caseData?.enforcement, id]);

  const sendQuery = async (text) => {
    const userMsg = { role: 'user', content: text };
    const assistantMsg = { role: 'assistant', content: '' };
    setMessages(prev => [...prev, userMsg, assistantMsg]);

    try {
      await streamRequest('/query', {
        method: 'POST',
        body: JSON.stringify({
          query: text,
          state_code: caseData?.state_code || 'MH',
          case_id: id
        })
      }, (chunk) => {
        setMessages(prev => {
          const newMsgs = [...prev];
          newMsgs[newMsgs.length - 1].content += chunk;
          return newMsgs;
        });
      }, (metadata) => {
        console.log("Stream Metadata:", metadata);
      });
      
      // Refresh case to get updated grievance_type and timeline
      await fetchData();
    } catch (error) {
      console.error("Streaming error:", error);
      setMessages(prev => {
        const newMsgs = [...prev];
        newMsgs[newMsgs.length - 1].content = "Sorry, I encountered an error while processing your request.";
        return newMsgs;
      });
    }
  };

  const handleUpdateName = async () => {
    try {
      const updatedCase = await api.patch(`/cases/${id}`, { name: editedName });
      setCaseData(prev => ({ ...prev, name: updatedCase.name }));
      setIsEditingName(false);
    } catch (error) {
      console.error("Failed to update name:", error);
    }
  };

  const handleSendMessage = () => {
    if (!chatInput.trim()) return;
    const text = chatInput;
    setChatInput('');
    sendQuery(text);
  };

  const handleGenerateSuggestions = async () => {
    setGeneratingSuggestions(true);
    try {
      const res = await api.post(`/cases/${id}/suggest-actions`, {});
      setSuggestions(res);
      const timelineRes = await api.get(`/cases/${id}/timeline`);
      setTimeline(timelineRes);
    } catch (error) {
      console.error("Failed to generate suggestions", error);
    } finally {
      setGeneratingSuggestions(false);
    }
  };

  const handleAcknowledgeProceed = async () => {
    if (!suggestions) return;
    try {
      const edits = suggestions.suggested_actions.map(s => ({
        order: s.order,
        patient_edited_text: s.action_text
      }));
      
      await api.post(`/cases/${id}/acknowledge`, {
        suggestion_id: suggestions.suggestion_id,
        patient_edited_actions: edits
      });
      
      // Refresh data
      await fetchData();
    } catch (error) {
      console.error("Failed to acknowledge:", error);
    }
  };

  const markStepDone = async (stepId) => {
    try {
      await api.patch(`/cases/${id}/enforcement/steps/${stepId}`, { status: 'done' });
      await fetchData(); // Refetches everything including computed deadlines
    } catch (err) {
      console.error("Failed to mark step done", err);
    }
  };

  const toggleStep = (stepId) => {
    setExpandedSteps(prev => ({ ...prev, [stepId]: !prev[stepId] }));
  };

  if (loading) return <div className="flex-1 flex items-center justify-center"><div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div></div>;
  if (!caseData) return <div className="p-xl text-center">Case not found.</div>;

  const enforcement = caseData.enforcement;

  return (
    <div className="max-w-screen-xl mx-auto px-gutter py-xl flex flex-col md:flex-row gap-lg w-full">
      <div className="flex-1 flex flex-col gap-lg">
        <section className="bg-surface rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF]">
          <div className="flex items-start justify-between mb-md">
            <div>
              <h2 className="font-h2 text-h2 text-primary mb-sm">{caseData.grievance_type || 'Unclassified Case'} #{caseData.case_id.substring(0, 8)}</h2>
              <div className="flex items-center gap-sm">
                <span className="inline-flex items-center px-sm py-xs rounded-full bg-tertiary-container text-on-tertiary-container font-label-caps text-label-caps">
                  <span className="material-symbols-outlined text-[16px] mr-xs">check_circle</span> {caseData.status}
                </span>
                <span className="font-body-md text-on-surface-variant">Created: {new Date(caseData.created_at).toLocaleDateString()}</span>
              </div>
            </div>
            <button 
              className="bg-primary-container text-on-primary-container font-h3 text-h3 px-md py-sm rounded-lg shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] hover:shadow-[inset_4px_4px_8px_#69380020] transition-shadow flex items-center gap-xs"
              onClick={() => setShowExportModal(true)}
            >
              <span className="material-symbols-outlined">description</span> Export
            </button>
          </div>
          
          <div className="flex items-center gap-md group">
            {isEditingName ? (
              <div className="flex-1 flex gap-sm items-center">
                <input
                  type="text"
                  value={editedName}
                  onChange={(e) => setEditedName(e.target.value)}
                  className="flex-1 bg-surface-container-low border border-primary rounded px-md py-sm font-body-lg text-on-surface focus:outline-none"
                  autoFocus
                />
                <button onClick={handleUpdateName} className="text-primary hover:opacity-80">
                  <span className="material-symbols-outlined">check</span>
                </button>
                <button onClick={() => setIsEditingName(false)} className="text-error hover:opacity-80">
                  <span className="material-symbols-outlined">close</span>
                </button>
              </div>
            ) : (
              <>
                <p className="font-body-lg text-on-surface flex-1">
                  {caseData.name}
                </p>
                <button 
                  onClick={() => { setIsEditingName(true); setEditedName(caseData.name); }}
                  className="opacity-0 group-hover:opacity-100 transition-opacity text-primary-container hover:text-primary"
                >
                  <span className="material-symbols-outlined text-sm">edit</span>
                </button>
              </>
            )}
          </div>
        </section>

        <section className="bg-surface rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] flex flex-col min-h-[400px]">
          <div className="flex items-center justify-between border-b border-surface-variant pb-md mb-md">
            <h3 className="font-h3 text-h3 text-primary flex items-center gap-sm">
              <span className="material-symbols-outlined">smart_toy</span> Case Assistant
            </h3>
            <div className="flex items-center gap-xs text-sm font-label-caps text-on-surface-variant">
              <span className="w-2 h-2 rounded-full bg-tertiary-container"></span> Online
            </div>
          </div>
          <div className="flex flex-col gap-md mb-md flex-1 overflow-y-auto max-h-[500px] pr-sm">
            {messages.map((msg, idx) => (
              <div key={idx} className={`flex items-start gap-sm ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 shadow-[inset_2px_2px_4px_rgba(0,0,0,0.1)] ${msg.role === 'user' ? 'bg-secondary-container text-on-secondary-container' : 'bg-primary-container text-on-primary-container'}`}>
                  <span className="material-symbols-outlined text-[18px]">{msg.role === 'user' ? 'person' : 'smart_toy'}</span>
                </div>
                <div className={`p-sm rounded-2xl shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] ${msg.role === 'user' ? 'bg-primary text-on-primary rounded-tr-none' : 'bg-surface-container-high text-on-surface rounded-tl-none'}`}>
                  <p className="font-body-md whitespace-pre-wrap">{msg.content || '...'}</p>
                </div>
              </div>
            ))}
          </div>
          <div className="flex items-center gap-sm mt-auto pt-sm border-t border-surface-variant">
            <button 
              className="text-on-surface-variant hover:text-primary transition-colors p-xs rounded-full hover:bg-surface-container-highest flex items-center justify-center shadow-[inset_2px_2px_4px_#E3DED1]"
              onClick={() => setShowFileModal(true)}
            >
              <span className="material-symbols-outlined">attach_file</span>
            </button>
            <input 
              type="text" 
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSendMessage()}
              className="flex-1 bg-surface-container-lowest border-none rounded-full px-md py-sm font-body-md text-on-surface focus:ring-2 focus:ring-primary shadow-[inset_4px_4px_8px_#E3DED1] placeholder:text-on-surface-variant/50 outline-none" 
              placeholder="Type your message..." 
            />
            <button 
              className="bg-primary text-on-primary p-sm rounded-full shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:shadow-[inset_2px_2px_4px_rgba(0,0,0,0.2)] transition-shadow flex items-center justify-center"
              onClick={handleSendMessage}
            >
              <span className="material-symbols-outlined text-[20px]">send</span>
            </button>
          </div>
        </section>

        <section className="bg-surface-container-high rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-primary-container opacity-20 rounded-bl-full"></div>
          <div className="flex items-center justify-between mb-md">
            <h3 className="font-h3 text-h3 text-primary flex items-center gap-sm">
              <span className="material-symbols-outlined text-primary-container">lightbulb</span> Suggested Course of Action
            </h3>
          </div>
          
          {!suggestions && !generatingSuggestions && (
             <div className="relative z-10 text-center py-md">
               <button 
                onClick={handleGenerateSuggestions}
                className="bg-primary text-on-primary px-lg py-sm rounded-lg font-h3 text-h3 shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-90"
               >
                 Generate Action Plan
               </button>
             </div>
          )}

          {generatingSuggestions && (
             <div className="relative z-10 text-center py-md">
               <p className="text-on-surface-variant animate-pulse">Analyzing case and legal precedents...</p>
             </div>
          )}

          {suggestions && !suggestions.acknowledged && (
            <ul className="flex flex-col gap-sm mb-lg relative z-10">
              {suggestions.suggested_actions.map((sugg, idx) => (
                <li key={idx} className="flex items-start gap-md group">
                  <div className="mt-xs text-primary-container"><span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>arrow_right_alt</span></div>
                  {editingIndex === idx ? (
                    <div className="flex-1 flex gap-sm items-start">
                      <textarea 
                        className="flex-1 bg-surface-container-lowest rounded-md p-sm text-on-surface border border-outline-variant resize-none" 
                        value={editValue} 
                        onChange={e => setEditValue(e.target.value)} 
                      />
                      <div className="flex flex-col gap-2">
                        <button className="text-tertiary hover:bg-surface-container p-xs rounded-md" onClick={() => {
                          const newSugg = { ...suggestions };
                          newSugg.suggested_actions[idx].action_text = editValue;
                          setSuggestions(newSugg);
                          setEditingIndex(null);
                        }}><span className="material-symbols-outlined text-[18px]">check</span></button>
                        <button className="text-error hover:bg-surface-container p-xs rounded-md" onClick={() => setEditingIndex(null)}><span className="material-symbols-outlined text-[18px]">close</span></button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <p className="font-body-md text-on-surface flex-1">{sugg.action_text}</p>
                      <button 
                        className="text-on-surface-variant hover:text-primary transition-colors p-xs rounded-full hover:bg-surface-container-highest shadow-[2px_2px_4px_#E3DED1,-2px_-2px_4px_#FFFFFF] flex items-center justify-center" 
                        onClick={() => { setEditingIndex(idx); setEditValue(sugg.action_text); }}
                      >
                        <span className="material-symbols-outlined text-[18px]">edit</span>
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}

          {suggestions && suggestions.acknowledged && (
            <div className="relative z-10 py-sm">
              <p className="text-tertiary flex items-center gap-sm font-body-lg">
                 <span className="material-symbols-outlined">verified</span> Actions Acknowledged
              </p>
            </div>
          )}

          {suggestions && !suggestions.acknowledged && (
            <button 
              className="w-full md:w-auto bg-primary-container text-on-primary-container font-h3 text-h3 px-lg py-sm rounded-lg shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] hover:shadow-[inset_4px_4px_8px_#69380020] transition-shadow relative z-10"
              onClick={handleAcknowledgeProceed}
            >
              Acknowledge & Proceed
            </button>
          )}
        </section>

      </div>

      <aside className="w-full md:w-80 flex-shrink-0">
        {enforcement ? (
          <div className="bg-surface rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] sticky top-lg">
            <h3 className="font-h3 text-h3 text-primary mb-xs">Enforcement Tracker</h3>
            <p className="font-label-caps text-on-surface-variant mb-lg">{enforcement.pathway_name}</p>
            <div className="relative">
              <div className="absolute left-3 top-2 bottom-2 w-0.5 bg-surface-variant"></div>
              {enforcement.steps.map((step) => (
                <div key={step.step_id} className="relative flex items-start gap-md mb-lg">
                  <div className={`w-6 h-6 rounded-full shadow-[inset_2px_2px_4px_rgba(0,0,0,0.1)] flex items-center justify-center z-10 mt-1 shrink-0 ${
                    step.status === 'done' ? 'bg-tertiary-container text-tertiary' : 
                    step.status === 'pending' && !step.deadline_date ? 'bg-surface-variant text-on-surface-variant' :
                    step.is_overdue ? 'bg-error-container text-error' : 'bg-primary-container text-primary'
                  }`}>
                    {step.status === 'done' ? (
                       <span className="material-symbols-outlined text-[16px]" style={{ fontVariationSettings: "'FILL' 1" }}>check_circle</span>
                    ) : (
                       <span className="font-label-caps text-xs">{step.step_order}</span>
                    )}
                  </div>
                  <div className="flex-1">
                    <div className="cursor-pointer group" onClick={() => toggleStep(step.step_id)}>
                      <p className={`font-body-lg transition-colors capitalize ${step.status === 'done' ? 'text-on-surface-variant line-through' : 'text-on-surface group-hover:text-primary'}`}>
                        {step.action_description}
                      </p>
                      
                      {step.deadline_date && step.status !== 'done' && (
                        <p className={`font-label-caps mt-xs ${step.is_overdue ? 'text-error font-bold' : 'text-on-surface-variant'}`}>
                           {step.is_overdue ? `Overdue by ${Math.abs(step.days_remaining)} days` : `Due: ${step.deadline_date}`}
                        </p>
                      )}
                    </div>
                    
                    {expandedSteps[step.step_id] && (
                      <div className="mt-sm p-sm bg-surface-container-lowest rounded-lg text-sm text-on-surface shadow-[inset_2px_2px_4px_#E3DED1]">
                        <p className="font-bold mb-xs">{step.authority.authority_name}</p>
                        <p className="mb-xs text-on-surface-variant">{step.authority.jurisdiction_desc}</p>
                        {step.authority.contact_info?.address && (
                          <p className="mb-sm text-xs"><span className="font-bold">Address:</span> {step.authority.contact_info.address}</p>
                        )}
                        {step.legal_basis && (
                          <p className="text-xs bg-surface-variant/30 p-xs rounded"><span className="material-symbols-outlined text-[12px] inline-block align-middle mr-xs">gavel</span>{step.legal_basis.law} {step.legal_basis.section && `(${step.legal_basis.section})`}</p>
                        )}
                        
                        {step.status !== 'done' && step.deadline_date && (
                          <button 
                            className="mt-sm w-full py-xs bg-tertiary text-on-tertiary rounded shadow hover:opacity-90 font-bold"
                            onClick={() => markStepDone(step.step_id)}
                          >
                            Mark as Done
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="bg-surface rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] sticky top-lg">
            <h3 className="font-h3 text-h3 text-primary mb-lg">Enforcement Tracker</h3>
            <div className="text-center py-xl opacity-50">
               <span className="material-symbols-outlined text-4xl mb-sm block">route</span>
               <p className="font-body-md text-on-surface-variant">Pathway not yet loaded. Chat with the assistant to identify the grievance type.</p>
            </div>
          </div>
        )}
        
        <div className="bg-surface rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] mt-lg">
           <h3 className="font-h3 text-h3 text-primary mb-md">Timeline</h3>
           <div className="relative">
             <div className="absolute left-3 top-2 bottom-2 w-0.5 bg-surface-variant"></div>
             {timeline.length > 0 ? (
               timeline.map((event) => (
                  <div key={event.event_id} className="relative flex items-start gap-md mb-md">
                     <div className="w-6 h-6 rounded-full bg-surface-container-lowest shadow-[inset_2px_2px_4px_#E3DED1] flex items-center justify-center z-10 mt-1 shrink-0">
                        <div className="w-2 h-2 rounded-full bg-primary"></div>
                     </div>
                     <div>
                       <p className="font-body-md text-on-surface capitalize">{event.event_type.replace(/_/g, ' ')}</p>
                       <p className="font-label-caps text-on-surface-variant mt-xs">{new Date(event.created_at).toLocaleString()}</p>
                     </div>
                  </div>
               ))
             ) : (
               <p className="text-on-surface-variant text-sm">No activity recorded yet.</p>
             )}
           </div>
        </div>
      </aside>

      {showLegalModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm" onClick={() => setShowLegalModal(false)}>
          <div className="bg-surface rounded-xl p-lg shadow-xl w-full max-w-[512px] relative border border-outline-variant/30" onClick={e => e.stopPropagation()}>
            <button className="absolute top-md right-md text-on-surface-variant hover:text-primary transition-colors p-xs rounded-full hover:bg-surface-container-highest" onClick={() => setShowLegalModal(false)}>
              <span className="material-symbols-outlined">close</span>
            </button>
            <h3 className="font-h2 text-h2 text-primary mb-md pr-lg">Legal Basis</h3>
            <div className="bg-surface-container-high p-md rounded-xl shadow-[inset_4px_4px_8px_#E3DED1]">
              <p className="font-body-md text-on-surface italic leading-relaxed">
                Referencing relevant healthcare and safety regulations for your jurisdiction.
              </p>
            </div>
          </div>
        </div>
      )}
      {showFileModal && <FileAttachmentModal onClose={() => setShowFileModal(false)} />}
      {showExportModal && <PDFExportModal onClose={() => setShowExportModal(false)} />}
    </div>
  );
}
