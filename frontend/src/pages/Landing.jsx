import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useSignIn, useAuth } from '@clerk/clerk-react';

export default function Landing() {
  const { isLoaded, signIn, setActive } = useSignIn();
  const { isSignedIn, isLoaded: isAuthLoaded } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (isAuthLoaded && isSignedIn) {
      navigate('/app');
    }
  }, [isAuthLoaded, isSignedIn, navigate]);

  const handleSignIn = async (e) => {
    e.preventDefault();
    if (!isLoaded) return;
    
    setIsLoading(true);
    setError('');

    try {
      const result = await signIn.create({
        identifier: email,
        password,
      });

      if (result.status === 'complete') {
        await setActive({ session: result.createdSessionId });
        navigate('/app');
      } else {
        console.log("Sign-in needs further steps:", result);
        setError("Further verification required. Please use the main sign-in page.");
      }
    } catch (err) {
      setError(err.errors?.[0]?.longMessage || "Failed to sign in. Please check your credentials.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleSignIn = async () => {
    if (!isLoaded) return;
    try {
      await signIn.authenticateWithRedirect({
        strategy: 'oauth_google',
        redirectUrl: '/sso-callback',
        redirectUrlComplete: '/app',
      });
    } catch (err) {
      console.error(err);
      setError("Failed to initialize Google Sign In");
    }
  };

  return (
    <div className="bg-surface text-on-surface font-body-md min-h-screen flex flex-col w-full">
      {/* Top Navigation (Simplified for Landing) */}
      <header className="w-full h-20 flex items-center bg-surface shadow-[8px_8px_16px_#E3DED1,-8px_-8px_16px_#FFFFFF]">
        <div className="flex justify-between items-center px-gutter w-full max-w-screen-xl mx-auto">
          <div className="font-h3 text-h3 font-bold text-primary">
            NyayaSwasth
          </div>
          <div>
            <Link to="/sign-in" className="px-md py-sm rounded-lg text-primary font-body-md font-bold hover:opacity-80 transition-opacity">Login</Link>
          </div>
        </div>
      </header>

      {/* Main Content Canvas */}
      <main className="flex-grow flex flex-col items-center justify-center px-gutter py-xl">
        {/* Hero Section */}
        <section className="text-center max-w-[768px] mb-xl">
          <h1 className="font-h1 text-h1 text-on-surface mb-md">Empowering Patients, Ensuring Justice.</h1>
          <p className="font-body-lg text-body-lg text-on-surface-variant">Your AI-powered assistant for navigating medical negligence and patient rights in India.</p>
        </section>

        {/* Login / Getting Started Card */}
        <section className="w-full max-w-[448px] bg-surface neomorph-outset rounded-xl p-lg">
          <h2 className="font-h2 text-h2 text-on-surface mb-lg text-center">Welcome Back</h2>
          
          {error && (
            <div className="mb-md p-sm rounded-lg bg-error-container text-on-error-container font-body-md text-sm text-center border border-error/20">
              {error}
            </div>
          )}

          <form className="space-y-md flex flex-col" onSubmit={handleSignIn}>
            <div className="flex flex-col gap-xs">
              <label className="font-label-caps text-label-caps text-on-surface-variant uppercase ml-sm" htmlFor="email">Email Address</label>
              <div className="relative flex items-center">
                <span className="material-symbols-outlined absolute left-sm text-on-surface-variant z-10" style={{fontVariationSettings: "'FILL' 0"}}>mail</span>
                <input 
                  className="w-full pl-xl pr-sm py-sm bg-surface-container-low border-none rounded-lg neomorph-inset focus:ring-2 focus:ring-secondary text-on-secondary-fixed-variant outline-none" 
                  id="email" 
                  placeholder="you@example.com" 
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>
            
            <div className="flex flex-col gap-xs">
              <div className="flex justify-between items-center ml-sm mr-sm">
                <label className="font-label-caps text-label-caps text-on-surface-variant uppercase" htmlFor="password">Password</label>
                <Link to="#" className="font-label-caps text-label-caps text-secondary hover:underline">Forgot?</Link>
              </div>
              <div className="relative flex items-center">
                <span className="material-symbols-outlined absolute left-sm text-on-surface-variant z-10" style={{fontVariationSettings: "'FILL' 0"}}>lock</span>
                <input 
                  className="w-full pl-xl pr-sm py-sm bg-surface-container-low border-none rounded-lg neomorph-inset focus:ring-2 focus:ring-secondary text-on-secondary-fixed-variant outline-none" 
                  id="password" 
                  placeholder="••••••••" 
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
            </div>
            
            <button 
              className="w-full mt-sm py-sm bg-primary-container text-on-primary-container font-h3 text-h3 rounded-lg neomorph-outset neomorph-button transition-all duration-150 text-center block disabled:opacity-50" 
              type="submit"
              disabled={isLoading || !isLoaded}
            >
              {isLoading ? "Signing In..." : "Sign In"}
            </button>
            
            <div className="flex items-center gap-sm my-xs opacity-70 w-full px-sm">
              <div className="flex-1 h-px bg-on-surface-variant"></div>
              <span className="font-label-caps text-label-caps text-on-surface-variant">OR</span>
              <div className="flex-1 h-px bg-on-surface-variant"></div>
            </div>
            
            <button 
              onClick={handleGoogleSignIn}
              className="w-full py-sm bg-surface text-on-surface font-h3 text-h3 rounded-lg neomorph-outset neomorph-button transition-all duration-150 text-center flex items-center justify-center gap-sm disabled:opacity-50 border border-outline-variant/30"
              disabled={!isLoaded}
              type="button"
            >
              <svg viewBox="0 0 24 24" className="w-5 h-5">
                <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
                <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
                <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05" />
                <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
              </svg>
              Continue with Google
            </button>
          </form>
          <div className="mt-lg text-center font-body-md text-on-surface-variant">
            Don't have an account? <Link to="/sign-up" className="text-secondary font-bold hover:underline">Create an account</Link>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="w-full py-md text-center text-on-surface-variant font-label-caps text-label-caps opacity-80 mt-auto">
        <div className="flex justify-center gap-md">
          <Link to="#" className="hover:underline">Terms of Service</Link>
          <span>•</span>
          <Link to="#" className="hover:underline">Privacy Policy</Link>
        </div>
      </footer>
    </div>
  );
}
