import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { StaffSignInPage } from '../pages/StaffSignInPage';

const mockUseCareOps = vi.fn();
vi.mock('../context/CareOpsContext', () => ({
  useCareOps: () => mockUseCareOps(),
}));

describe('StaffSignInPage Supabase Auth flow', () => {
  it('shows unconfigured notice when Supabase env vars are missing', () => {
    mockUseCareOps.mockReturnValue({
      isAuthenticated: false,
      currentUser: null,
      supabaseConfigured: false,
      signIn: vi.fn(),
      signOut: vi.fn(),
    });

    render(<StaffSignInPage onNavigate={vi.fn()} />);
    expect(screen.getByText(/Supabase Auth is not configured/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign In to Command Centre/i })).toBeDisabled();
  });

  it('submits email and password to Supabase Auth and navigates on success', async () => {
    const signIn = vi.fn().mockResolvedValue(undefined);
    const onNavigate = vi.fn();
    mockUseCareOps.mockReturnValue({
      isAuthenticated: false,
      currentUser: null,
      supabaseConfigured: true,
      signIn,
      signOut: vi.fn(),
    });

    render(<StaffSignInPage onNavigate={onNavigate} />);
    fireEvent.change(screen.getByLabelText(/Staff Email/i), {
      target: { value: 'h.mercer@northstarmed.org' },
    });
    fireEvent.change(screen.getByLabelText(/Password/i), {
      target: { value: 'StrongPassword123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In to Command Centre/i }));

    await waitFor(() => {
      expect(signIn).toHaveBeenCalledWith('h.mercer@northstarmed.org', 'StrongPassword123!');
      expect(onNavigate).toHaveBeenCalledWith('/command-centre');
    });
  });

  it('supports sign out when already authenticated', async () => {
    const signOut = vi.fn().mockResolvedValue(undefined);
    mockUseCareOps.mockReturnValue({
      isAuthenticated: true,
      currentUser: {
        id: 'u1',
        name: 'Dr. Hannah Mercer',
        role: 'admin',
        department: 'Executive Administration',
        initials: 'HM',
        email: 'h.mercer@northstarmed.org',
        organizationId: 'org1',
        organizationName: 'Northstar Medical Centre',
        permissions: ['org:read'],
      },
      supabaseConfigured: true,
      signIn: vi.fn(),
      signOut,
    });

    render(<StaffSignInPage onNavigate={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: /Sign Out/i }));
    await waitFor(() => {
      expect(signOut).toHaveBeenCalledTimes(1);
    });
  });
});
