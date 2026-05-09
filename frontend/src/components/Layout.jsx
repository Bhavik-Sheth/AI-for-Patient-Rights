import { useState, useEffect } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Steps } from 'intro.js-react';
import { UserButton, useAuth, useUser } from '@clerk/clerk-react';
import 'intro.js/introjs.css';
import { api, setTokenGetter } from '../api';

export default function Layout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const { user } = useUser();
  const [tourEnabled, setTourEnabled] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [profile, setProfile] = useState(null);

  // Initialize API token getter synchronously so children have it on mount
  if (isLoaded) {
    setTokenGetter(() => getToken());
  }

  // Fetch profile and check onboarding
  useEffect(() => {
    const fetchProfile = async () => {
      if (isSignedIn) {
        try {
          const data = await api.get('/users/me');
          setProfile(data);
          if (!data.onboarding_completed) {
            setTourEnabled(true);
          }
        } catch (error) {
          console.error("Failed to fetch profile:", error);
        }
      } else {
        // For anonymous users, check localStorage
        const hasSeenTour = localStorage.getItem('nyayaswasth_tour_seen');
        if (!hasSeenTour) {
          setTourEnabled(true);
        }
      }
    };
    fetchProfile();
  }, [isSignedIn]);

  const handleTourExit = async () => {
    setTourEnabled(false);
    if (isSignedIn) {
      try {
        await api.patch('/users/me', { onboarding_completed: true });
      } catch (error) {
        console.error("Failed to update onboarding status:", error);
      }
    } else {
      localStorage.setItem('nyayaswasth_tour_seen', 'true');
    }
  };

  const navItems = [
    { name: 'Home', path: '/app', icon: 'home', stepId: 'nav-home' },
    { name: 'My Cases', path: '/cases', icon: 'chat_bubble', stepId: 'nav-cases' },
    { name: 'Document Templates', path: '/templates', icon: 'menu_book', stepId: 'nav-templates' },
  ];

  const tourSteps = [
    {
      element: '.tour-step-brand',
      intro: 'Welcome to NyayaSwasth! This is your AI-powered legal assistant for patient rights.',
    },
    {
      element: '.tour-step-nav',
      intro: 'Navigate between your Dashboard, Active Cases, and Enforcement Tracker here.',
    },
    {
      element: '.tour-step-help',
      intro: 'Need a refresher? Click this help icon anytime to replay this tour.',
    },
    {
      element: '.tour-step-profile',
      intro: 'Access your profile, settings, and jurisdiction preferences here.',
    }
  ];

  return (
    <div className="bg-background text-on-background font-body-md min-h-screen flex flex-col">
      <Steps
        enabled={tourEnabled}
        steps={tourSteps}
        initialStep={0}
        onExit={handleTourExit}
        options={{
          showProgress: true,
          showBullets: false,
          exitOnOverlayClick: false,
          exitOnEsc: false,
        }}
      />
      <header className="w-full h-20 flex items-center px-gutter bg-surface shadow-[0px_4px_16px_#E3DED1] z-50 sticky top-0">
        <div className="flex items-center justify-between w-full max-w-screen-xl mx-auto">
          <div className="flex items-center gap-xl">
            <Link to="/app" className="tour-step-brand flex items-center gap-sm text-primary">
              <span className="material-symbols-outlined text-[32px]">balance</span>
              <h1 className="font-h2 text-h2 font-bold">NyayaSwasth</h1>
            </Link>
            <nav className="tour-step-nav hidden md:flex gap-sm">
              {navItems.map((item) => {
                const isActive = location.pathname === item.path || (item.path !== '/app' && location.pathname.startsWith(item.path));
                return (
                  <Link
                    key={item.name}
                    to={item.path}
                    className={`flex items-center gap-sm px-md py-sm rounded-xl transition-colors ${
                      isActive
                        ? 'bg-primary-container text-on-primary-container shadow-[inset_4px_4px_8px_#69380020]'
                        : 'text-on-surface-variant hover:bg-surface-container-low'
                    }`}
                  >
                    <span className="material-symbols-outlined" style={isActive ? { fontVariationSettings: "'FILL' 1" } : {}}>
                      {item.icon}
                    </span>
                    <span className="font-body-md font-bold">{item.name}</span>
                  </Link>
                );
              })}
            </nav>
          </div>
          <div className="flex items-center gap-md">
            <div className="relative">
              <button 
                className="w-10 h-10 rounded-full flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low transition-colors relative"
                onClick={() => setShowNotifications(!showNotifications)}
              >
                <span className="material-symbols-outlined" style={showNotifications ? { fontVariationSettings: "'FILL' 1" } : {}}>notifications</span>
                <span className="absolute top-0 right-0 w-3 h-3 bg-primary-container rounded-full border-2 border-surface"></span>
              </button>
              
              {showNotifications && (
                <div className="absolute top-12 right-0 w-[380px] bg-surface rounded-xl neo-outset z-50 overflow-hidden flex flex-col max-h-[480px] shadow-[16px_16px_32px_rgba(0,0,0,0.1),-16px_-16px_32px_rgba(255,255,255,0.8)] border border-outline-variant/30">
                  <div className="p-md flex justify-between items-center z-10 bg-surface">
                    <h3 className="font-h3 text-h3 text-on-surface">Notifications</h3>
                    <button className="font-label-caps text-label-caps text-primary hover:opacity-80 transition-opacity">Mark all read</button>
                  </div>
                  <div className="overflow-y-auto scrollbar-hide flex-1 pb-base">
                    <div className="mx-md mb-base p-sm rounded-lg bg-surface neo-outset-sm shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] border-l-4 border-primary-container flex gap-sm items-start cursor-pointer hover:bg-surface-container-low transition-colors">
                      <div className="w-10 h-10 rounded-full bg-surface-container-high flex items-center justify-center shrink-0">
                        <span className="material-symbols-outlined text-primary-container">warning</span>
                      </div>
                      <div className="flex-1">
                        <p className="font-bold text-on-surface mb-xs">Hearing Date Approaching</p>
                        <p className="font-body-md text-body-md text-on-surface-variant text-sm mb-xs">Your hearing for Case #204 is scheduled in 3 days. Please review documents.</p>
                        <p className="font-label-caps text-label-caps text-on-surface-variant opacity-70">2 HOURS AGO</p>
                      </div>
                    </div>
                    <div className="mx-md mb-base p-sm rounded-lg bg-surface neo-outset-sm shadow-[4px_4px_8px_#E3DED1,-4px_-4px_8px_#FFFFFF] border-l-4 border-primary-container flex gap-sm items-start cursor-pointer hover:bg-surface-container-low transition-colors">
                      <div className="w-10 h-10 rounded-full bg-secondary-fixed flex items-center justify-center shrink-0">
                        <span className="material-symbols-outlined text-secondary">description</span>
                      </div>
                      <div className="flex-1">
                        <p className="font-bold text-on-surface mb-xs">New Document Uploaded</p>
                        <p className="font-body-md text-body-md text-on-surface-variant text-sm mb-xs">The opposing counsel has uploaded 'Medical_Records_Final.pdf'.</p>
                        <p className="font-label-caps text-label-caps text-on-surface-variant opacity-70">5 HOURS AGO</p>
                      </div>
                    </div>
                    <div className="mx-md mb-base p-sm rounded-lg bg-surface flex gap-sm items-start cursor-pointer hover:bg-surface-container-low transition-colors opacity-80">
                      <div className="w-10 h-10 rounded-full bg-tertiary-fixed flex items-center justify-center shrink-0">
                        <span className="material-symbols-outlined text-tertiary">check_circle</span>
                      </div>
                      <div className="flex-1">
                        <p className="font-body-md text-body-md text-on-surface mb-xs">Affidavit Verified</p>
                        <p className="font-body-md text-body-md text-on-surface-variant text-sm mb-xs">Your submitted affidavit has been verified and filed successfully.</p>
                        <p className="font-label-caps text-label-caps text-on-surface-variant opacity-70">YESTERDAY</p>
                      </div>
                    </div>
                  </div>
                  <div className="p-sm bg-surface-container-low text-center border-t border-outline-variant/30">
                    <button className="font-body-md text-body-md text-primary hover:underline" onClick={() => setShowNotifications(false)}>View All Notifications</button>
                  </div>
                </div>
              )}
            </div>
            <button 
              className="tour-step-help w-10 h-10 rounded-full flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low transition-colors"
              onClick={() => setTourEnabled(true)}
            >
              <span className="material-symbols-outlined">help</span>
            </button>
            {isSignedIn ? (
              <div className="tour-step-profile flex items-center justify-center">
                <UserButton 
                  afterSignOutUrl="/app"
                  appearance={{
                    elements: {
                      userButtonAvatarBox: "w-10 h-10 border-2 border-primary-container shadow-[2px_2px_4px_#E3DED1,-2px_-2px_4px_#FFFFFF]"
                    }
                  }}
                />
              </div>
            ) : (
              <img
                alt="Patient profile avatar"
                className="tour-step-profile w-10 h-10 rounded-full object-cover border-2 border-primary-container shadow-[2px_2px_4px_#E3DED1,-2px_-2px_4px_#FFFFFF]"
                src="https://lh3.googleusercontent.com/aida-public/AB6AXuCRaZFqhWRXQL5NMqwDJHHG9di0Gfd0HHmbGBhFz2MudWEy5McN179NaIt1HQr-KNzHzbN2-eB83bwTwSCxZg1J4lEy9maPrCp4146bQSuUX8N4RQuYzgD8_0eQCPtpmFYJJV8o0iGpV1dUJTBNBXfRAPiyI_NomxprL55llkmQdqW_-OvLU1bEQW1gsr32BxfYb1c2U_hyJzbkkNAu_MIJvYvZa56HLMO_XI5zhkZ2Ki_CYQk2Tqho6XE80Q5jBTqkXVSDMFOKG-Qi"
              />
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 flex flex-col bg-background">
        <Outlet />
      </main>
    </div>
  );
}
