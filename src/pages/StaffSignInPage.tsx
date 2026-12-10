import React, { useState } from 'react';
import { AlertTriangle, ArrowLeft, LogOut, ShieldCheck } from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { useCareOps } from '../context/CareOpsContext';
import { RoutePath } from '../types/careops';

interface StaffSignInPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const StaffSignInPage: React.FC<StaffSignInPageProps> = ({ onNavigate }) => {
  const { isAuthenticated, currentUser, supabaseConfigured, signIn, signOut } = useCareOps();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setError('Enter your hospital staff email and password.');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      await signIn(email.trim(), password);
      onNavigate('/command-centre');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-light-background flex flex-col">
      <header className="bg-light-surface border-b border-light-outline-variant px-6 lg:px-10 h-16 flex items-center justify-between">
        <button
          type="button"
          onClick={() => onNavigate('/')}
          className="cursor-pointer"
        >
          <BrandMark />
        </button>
        <button
          type="button"
          onClick={() => onNavigate('/')}
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-light-on-surface-variant hover:text-light-primary cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Overview
        </button>
      </header>

      <main className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-lg bg-light-surface border border-light-outline-variant rounded-lg p-8 shadow-sm">
          <div className="flex items-center gap-2 text-[12px] font-semibold text-light-primary">
            <ShieldCheck className="w-4 h-4" />
            <span>Northstar Medical Centre · Supabase Auth</span>
          </div>
          <h1 className="mt-2 font-headline text-[24px] font-semibold text-light-on-surface">
            Hospital Operations Staff Sign In
          </h1>
          <p className="mt-1.5 text-[14px] text-light-on-surface-variant">
            Sign in with your Supabase staff account to access workflows, review pending approvals, and record signed audit entries.
          </p>

          {!supabaseConfigured && (
            <div className="mt-4 p-3.5 rounded-md border border-warning/40 bg-warning/10 text-[12px] text-light-on-surface flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-warning shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Supabase Auth is not configured</p>
                <p className="mt-0.5 text-light-on-surface-variant">
                  Configure <code className="font-mono">VITE_SUPABASE_URL</code> and{' '}
                  <code className="font-mono">VITE_SUPABASE_PUBLISHABLE_KEY</code> in{' '}
                  <code className="font-mono">.env.local</code> before signing in.
                </p>
              </div>
            </div>
          )}

          {isAuthenticated && currentUser ? (
            <div className="mt-6 space-y-4">
              <div className="p-4 rounded-md border border-light-outline-variant bg-light-background">
                <p className="text-[12px] text-light-on-surface-variant">Signed in as</p>
                <p className="text-[15px] font-semibold text-light-on-surface mt-0.5">
                  {currentUser.name}
                </p>
                <p className="text-[12px] text-light-on-surface-variant">
                  {currentUser.email} · {currentUser.role} ({currentUser.organizationName})
                </p>
              </div>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => onNavigate('/command-centre')}
                  className="flex-1 py-2.5 px-4 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[14px] font-medium cursor-pointer"
                >
                  Open Command Centre
                </button>
                <button
                  type="button"
                  onClick={() => signOut()}
                  className="inline-flex items-center gap-1.5 py-2.5 px-4 rounded-md border border-light-outline-variant hover:bg-light-surface-container text-[13px] font-medium text-light-on-surface cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                  Sign Out
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-5">
              <div>
                <label htmlFor="staff-email" className="block text-[13px] font-semibold text-light-on-surface mb-1.5">
                  Staff Email
                </label>
                <input
                  id="staff-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-md border border-light-outline-variant bg-light-surface text-[14px] text-light-on-surface focus:outline-none focus:border-light-primary"
                  placeholder="h.mercer@northstarmed.org"
                />
              </div>

              <div>
                <label htmlFor="staff-password" className="block text-[13px] font-semibold text-light-on-surface mb-1.5">
                  Password
                </label>
                <input
                  id="staff-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-md border border-light-outline-variant bg-light-surface text-[14px] text-light-on-surface focus:outline-none focus:border-light-primary"
                  placeholder="Enter your password"
                />
              </div>

              {error && <p className="text-[12px] text-light-error">{error}</p>}

              <button
                type="submit"
                disabled={submitting || !supabaseConfigured}
                className="w-full py-2.5 px-4 rounded-md bg-light-primary hover:bg-[#00494B] disabled:opacity-50 text-light-on-primary text-[14px] font-medium transition-colors cursor-pointer"
              >
                {submitting ? 'Signing In...' : 'Sign In to Command Centre'}
              </button>
            </form>
          )}
        </div>
      </main>
    </div>
  );
};
