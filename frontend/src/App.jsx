import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { SignIn, SignUp, SignedIn, SignedOut, RedirectToSignIn, AuthenticateWithRedirectCallback } from '@clerk/clerk-react';
import Layout from './components/Layout';
import Home from './pages/Home';
import LiveCases from './pages/LiveCases';
import CaseDashboard from './pages/CaseDashboard';
import DocumentTemplates from './pages/DocumentTemplates';
import Landing from './pages/Landing';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Public Routes */}
        <Route path="/" element={<Landing />} />
        <Route path="/sign-in/*" element={<div className="flex items-center justify-center min-h-screen bg-background"><SignIn routing="path" path="/sign-in" /></div>} />
        <Route path="/sign-up/*" element={<div className="flex items-center justify-center min-h-screen bg-background"><SignUp routing="path" path="/sign-up" /></div>} />
        <Route path="/sso-callback" element={<AuthenticateWithRedirectCallback />} />

        {/* Protected Routes */}
        <Route element={<Layout />}>
          <Route path="/app" element={<Home />} />
          <Route path="/cases" element={
            <>
              <SignedIn><LiveCases /></SignedIn>
              <SignedOut><RedirectToSignIn /></SignedOut>
            </>
          } />
          <Route path="case/:id" element={<CaseDashboard />} />
          <Route path="templates" element={<DocumentTemplates />} />
          <Route path="enforcement" element={<LiveCases />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
