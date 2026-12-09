import React, { useState } from 'react';
import { ArrowLeft, Check, ShieldCheck } from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { useCareOps } from '../context/CareOpsContext';
import { STAFF_PROFILES } from '../data/initialData';
import { RoutePath } from '../types/careops';

interface StaffSignInPageProps {
  onNavigate: (route: RoutePath) => void;
}

export const StaffSignInPage: React.FC<StaffSignInPageProps> = ({ onNavigate }) => {
  const { currentUser, signInAsStaff } = useCareOps();
  const [selectedStaffId, setSelectedStaffId] = useState(currentUser.id);
  const [passcode, setPasscode] = useState('NMC-2026-SSO');
  const [error, setError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!passcode.trim()) {
      setError('Enter your hospital SSO verification code to continue.');
      return;
    }
    setError('');
    signInAsStaff(selectedStaffId);
    onNavigate('/command-centre');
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
            <span>Northstar Medical Centre · Single Sign-On</span>
          </div>
          <h1 className="mt-2 font-headline text-[24px] font-semibold text-light-on-surface">
            Hospital Operations Staff Sign In
          </h1>
          <p className="mt-1.5 text-[14px] text-light-on-surface-variant">
            Select your operational role to authorize workflows, inspect AI proposals, and record signed audit entries.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-5">
            <div>
              <label className="block text-[13px] font-semibold text-light-on-surface mb-2">
                Authorized Staff Profile
              </label>
              <div className="space-y-2">
                {STAFF_PROFILES.map((staff) => {
                  const isSelected = staff.id === selectedStaffId;
                  return (
                    <button
                      key={staff.id}
                      type="button"
                      onClick={() => setSelectedStaffId(staff.id)}
                      className={`w-full text-left px-4 py-3 rounded-md border transition-colors flex items-center justify-between gap-3 cursor-pointer ${
                        isSelected
                          ? 'bg-light-primary-container/60 border-light-primary text-light-on-surface'
                          : 'bg-light-background border-light-outline-variant hover:bg-light-surface-container'
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span className="w-9 h-9 rounded-md bg-sidebar text-on-sidebar text-[12px] font-semibold flex items-center justify-center shrink-0">
                          {staff.initials}
                        </span>
                        <div className="min-w-0">
                          <p className="text-[14px] font-semibold text-light-on-surface truncate">
                            {staff.name}
                          </p>
                          <p className="text-[12px] text-light-on-surface-variant truncate">
                            {staff.role} · {staff.department}
                          </p>
                        </div>
                      </div>
                      {isSelected && <Check className="w-4 h-4 text-light-primary shrink-0" />}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label htmlFor="sso-code" className="block text-[13px] font-semibold text-light-on-surface mb-1.5">
                Hospital Directory Token
              </label>
              <input
                id="sso-code"
                type="password"
                value={passcode}
                onChange={(e) => setPasscode(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-md border border-light-outline-variant bg-light-surface text-[14px] font-mono text-light-on-surface focus:outline-none focus:border-light-primary"
                placeholder="Enter SSO token"
              />
              {error && <p className="mt-1.5 text-[12px] text-light-error">{error}</p>}
            </div>

            <button
              type="submit"
              className="w-full py-2.5 px-4 rounded-md bg-light-primary hover:bg-[#00494B] text-light-on-primary text-[14px] font-medium transition-colors cursor-pointer"
            >
              Sign In to Command Centre
            </button>
          </form>
        </div>
      </main>
    </div>
  );
};
