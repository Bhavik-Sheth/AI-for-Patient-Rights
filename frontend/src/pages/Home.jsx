import { useState, useRef, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import FileAttachmentModal from '../components/FileAttachmentModal';
import StateSelectionModal from '../components/StateSelectionModal';
import EmergencyRightsModal from '../components/EmergencyRightsModal';
import { api } from '../api';

export default function Home() {
  const navigate = useNavigate();
  const [queryText, setQueryText] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const recognitionRef = useRef(null);

  const [showFileModal, setShowFileModal] = useState(false);
  const [showStateModal, setShowStateModal] = useState(false);
  const [showEmergencyModal, setShowEmergencyModal] = useState(false);
  const [showRegPrompt, setShowRegPrompt] = useState(false);

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      recognitionRef.current = new SpeechRecognition();
      recognitionRef.current.continuous = true;
      recognitionRef.current.interimResults = true;
      
      recognitionRef.current.onresult = (event) => {
        let fullTranscript = '';
        for (let i = 0; i < event.results.length; ++i) {
          fullTranscript += event.results[i][0].transcript;
        }
        setQueryText(fullTranscript);
      };

      recognitionRef.current.onend = () => {
        setIsRecording(false);
      };
    }
  }, []);

  const handleVoiceInput = () => {
    if (!recognitionRef.current) {
      alert("Voice input not supported in this browser.");
      return;
    }
    if (isRecording) {
      recognitionRef.current.stop();
      setIsRecording(false);
    } else {
      recognitionRef.current.start();
      setIsRecording(true);
    }
  };

  const handleNewCase = async () => {
    try {
      const response = await api.post('/cases', { 
        name: "New Case", 
        state_code: "MH",
        session_id: crypto.randomUUID()
      });
      navigate(`/case/${response.case_id}`);
    } catch (error) {
      if (error.status === 403 && error.detail === 'case_cap_reached') {
        setShowRegPrompt(true);
      } else {
        console.error("Failed to create new case:", error);
        alert("Failed to create a new case. Please try again.");
      }
    }
  };

  const handleAnalyze = async () => {
    if (!queryText) return;
    try {
      const response = await api.post('/cases', { 
        name: queryText.substring(0, 30) + "...", 
        state_code: "MH",
        session_id: crypto.randomUUID()
      });
      localStorage.setItem(`initial_query_${response.case_id}`, queryText);
      navigate(`/case/${response.case_id}`);
    } catch (error) {
      if (error.status === 403 && error.detail === 'case_cap_reached') {
        setShowRegPrompt(true);
      } else {
        console.error("Failed to analyze query:", error);
        alert("Failed to start analysis. Please try again.");
      }
    }
  };

  return (
    <div className="p-xl max-w-screen-xl mx-auto w-full flex-1 flex flex-col gap-lg mt-md">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-md">
        <div>
          <h2 className="font-h1 text-h1 text-on-background mb-xs">How can we help today?</h2>
          <p className="font-body-lg text-on-surface-variant">Describe your situation or select an existing case to continue.</p>
        </div>
        
        <div className="flex items-center gap-sm bg-surface-container-high rounded-full px-md py-sm shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] shrink-0">
          <span className="material-symbols-outlined text-primary">location_on</span>
          <span className="font-body-md text-on-surface">Maharashtra (MH)</span>
          <button 
            className="ml-sm text-primary hover:opacity-80"
            onClick={() => setShowStateModal(true)}
          >
            <span className="material-symbols-outlined text-sm">edit</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-12 gap-lg mt-md">
        <div className="bg-surface rounded-2xl shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] p-lg flex flex-col col-span-12">
          <div className="flex gap-md mb-lg">
            <button 
              className="px-lg py-sm rounded-full bg-primary-container text-on-primary-container font-h3 text-h3 shadow-[inset_4px_4px_8px_#69380020]"
              onClick={handleNewCase}
            >
              New Case
            </button>
            <Link to="/cases" className="px-lg py-sm rounded-full bg-surface text-on-surface-variant font-h3 text-h3 shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 transition-opacity flex items-center justify-center">
              Existing Case
            </Link>
          </div>
          
          <div className="flex-1 flex flex-col relative">
            <label className="sr-only" htmlFor="query-input">Describe your legal issue</label>
            <textarea
              id="query-input"
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              className="w-full flex-1 min-h-[160px] bg-surface-container-low rounded-xl p-md font-body-lg text-on-background shadow-[inset_6px_6px_12px_#E3DED1,inset_-6px_-6px_12px_#FFFFFF] border-none focus:ring-0 focus:outline-none resize-none placeholder-on-surface-variant/50"
              placeholder="E.g., I was denied treatment at a local clinic because I didn't have my ID card..."
            ></textarea>
            
            <div className="absolute bottom-md right-md flex items-center gap-sm">
              <button 
                className={`w-12 h-12 rounded-full flex items-center justify-center shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 active:shadow-[inset_2px_2px_4px_#E3DED1] transition-all ${isRecording ? 'bg-error text-on-error animate-pulse' : 'bg-surface text-on-surface-variant'}`}
                onClick={handleVoiceInput}
              >
                <span className="material-symbols-outlined">mic</span>
              </button>
              <button 
                className="w-12 h-12 rounded-full bg-surface text-on-surface-variant shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] flex items-center justify-center hover:opacity-80 active:shadow-[inset_2px_2px_4px_#E3DED1]"
                onClick={() => setShowFileModal(true)}
              >
                <span className="material-symbols-outlined">attach_file</span>
              </button>
              <button 
                className="px-lg h-12 rounded-full bg-primary-container text-on-primary-container font-h3 text-h3 shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] flex items-center justify-center gap-xs hover:opacity-80 active:shadow-[inset_4px_4px_8px_#69380020] ml-sm"
                onClick={handleAnalyze}
              >
                Analyze
                <span className="material-symbols-outlined">arrow_forward</span>
              </button>
            </div>
          </div>
        </div>

        <div className="col-span-12 grid grid-cols-1 md:grid-cols-2 gap-lg mt-lg">
          <div className="bg-surface rounded-2xl shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] p-lg">
            <h3 className="font-h3 text-h3 text-on-background mb-md">Quick Actions</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
              <button 
                className="w-full text-left p-md rounded-xl bg-surface shadow-[inset_4px_4px_8px_#E3DED1,inset_-4px_-4px_8px_#FFFFFF] hover:bg-surface-container-low transition-colors flex items-center gap-md"
                onClick={() => setShowEmergencyModal(true)}
              >
                <div className="w-10 h-10 rounded-full bg-tertiary-container/20 text-tertiary flex items-center justify-center shrink-0">
                  <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>medical_services</span>
                </div>
                <div>
                  <div className="font-body-lg text-on-surface">Emergency Rights</div>
                  <div className="font-label-caps text-on-surface-variant">View immediate protections</div>
                </div>
              </button>
              
              <Link 
                to="/templates"
                className="w-full text-left p-md rounded-xl bg-surface shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] hover:opacity-80 transition-opacity flex items-center gap-md"
              >
                <div className="w-10 h-10 rounded-full bg-secondary-container/20 text-secondary flex items-center justify-center shrink-0">
                  <span className="material-symbols-outlined">description</span>
                </div>
                <div>
                  <div className="font-body-lg text-on-surface">Document Templates</div>
                  <div className="font-label-caps text-on-surface-variant">Draft formal complaints</div>
                </div>
              </Link>
            </div>
          </div>

          <div className="bg-surface rounded-2xl shadow-[10px_10px_20px_#E3DED1,-10px_-10px_20px_#FFFFFF] p-lg">
            <h3 className="font-h3 text-h3 text-on-background mb-md">Recent Insights</h3>
            <div className="relative pl-md border-l-2 border-surface-variant space-y-md">
              <div className="relative">
                <div className="absolute -left-[23px] top-1 w-3 h-3 rounded-full bg-primary-container border-2 border-surface"></div>
                <p className="font-body-md text-on-surface">Drafted Right to Information (RTI) request for hospital records.</p>
                <span className="font-label-caps text-on-surface-variant mt-xs block">Yesterday</span>
              </div>
              <div className="relative">
                <div className="absolute -left-[23px] top-1 w-3 h-3 rounded-full bg-surface-variant border-2 border-surface"></div>
                <p className="font-body-md text-on-surface-variant">Reviewed standard of care guidelines for rural clinics.</p>
                <span className="font-label-caps text-on-surface-variant mt-xs block">Oct 12, 2023</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {showFileModal && <FileAttachmentModal onClose={() => setShowFileModal(false)} />}
      {showStateModal && <StateSelectionModal onClose={() => setShowStateModal(false)} />}
      {showEmergencyModal && <EmergencyRightsModal onClose={() => setShowEmergencyModal(false)} />}
      
      {showRegPrompt && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-md bg-on-background/50 backdrop-blur-sm">
          <div className="bg-surface rounded-xl p-lg shadow-xl w-full max-w-[448px] border border-primary/20">
            <h3 className="font-h2 text-h2 text-primary mb-md">Anonymous Limit Reached</h3>
            <p className="font-body-md text-on-surface mb-lg">
              You've reached the limit for anonymous cases. Please sign up to continue tracking your cases and get more personalized legal assistance.
            </p>
            <div className="flex gap-md">
              <Link 
                to="/sign-up" 
                className="flex-1 bg-primary text-on-primary py-sm rounded-lg font-bold text-center shadow-lg hover:opacity-90 transition-opacity"
              >
                Sign Up Now
              </Link>
              <button 
                onClick={() => setShowRegPrompt(false)}
                className="flex-1 bg-surface-container-high text-on-surface py-sm rounded-lg font-bold shadow-md hover:bg-surface-container-highest transition-colors"
              >
                Maybe Later
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
