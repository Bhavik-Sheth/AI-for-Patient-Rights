import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';

export default function LiveCases() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchCases = async () => {
      try {
        const data = await api.get('/cases');
        setCases(data.cases || []);
      } catch (error) {
        console.error("Failed to fetch cases:", error);
      } finally {
        setLoading(false);
      }
    };
    fetchCases();
  }, []);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <div className="flex-1 px-gutter py-xl max-w-[1200px] mx-auto w-full">
      {/* Header Section */}
      <div className="mb-xl flex flex-col md:flex-row justify-between items-start md:items-end gap-md">
        <div>
          <h1 className="font-h1 text-h1 text-on-background mb-sm">My Active Cases</h1>
          <p className="font-body-lg text-on-surface-variant max-w-2xl">
            Track the progress of your ongoing grievances and legal consultations.
          </p>
        </div>
      </div>

      {/* Bento Grid / Cards Layout */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-lg">
        {cases.length > 0 ? (
          cases.map((caseItem) => (
            <div key={caseItem.case_id} className="bg-surface rounded-xl p-lg shadow-[16px_16px_32px_#E3DED1,-16px_-16px_32px_#FFFFFF] flex flex-col h-full">
              <div className="flex justify-between items-start mb-md">
                <span className="font-label-caps text-on-secondary-container bg-[#e0e0ff] px-sm py-xs rounded-full">
                  {caseItem.grievance_type || 'Case'}
                </span>
                <span className="font-label-caps text-tertiary bg-surface-container-low px-sm py-xs rounded-full">
                  {caseItem.state_code || 'General'}
                </span>
              </div>
              <h3 className="font-h3 text-h3 text-on-surface mb-sm line-clamp-1">{caseItem.name}</h3>
              <p className="font-body-md text-on-surface-variant flex-1 mb-lg line-clamp-3">
                {caseItem.status === 'open' ? 'Active consultation in progress.' : 'Case investigation underway.'}
              </p>
              <div className="flex items-center justify-between mt-auto">
                <div className="flex items-center gap-xs text-on-surface-variant font-label-caps">
                  <span className="material-symbols-outlined text-[16px]">schedule</span>
                  {new Date(caseItem.last_activity).toLocaleDateString()}
                </div>
                <Link to={`/case/${caseItem.case_id}`} className="bg-primary-container text-on-primary-container px-md py-sm rounded-lg font-body-md font-bold shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF] active:shadow-[inset_4px_4px_8px_rgba(0,0,0,0.1),inset_-4px_-4px_8px_rgba(255,255,255,0.7)] transition-shadow">
                  View Case
                </Link>
              </div>
            </div>
          ))
        ) : (
          <div className="col-span-full py-xl text-center">
            <p className="text-on-surface-variant font-body-lg">No active cases found. Start a new query on the home page.</p>
            <Link to="/" className="mt-md inline-block text-primary hover:underline">Go to Home</Link>
          </div>
        )}
      </div>
    </div>
  );
}

