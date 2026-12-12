import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { App } from '../App';
import { server } from '../test/mocks/server';

describe('Auth & Role-Aware Navigation', () => {
  it('hides Authority tab for anonymous users and shows it after officer login', async () => {
    server.use(
      http.post('/api/auth/login', () => {
        return HttpResponse.json({
          access_token: 'mock-jwt-token',
          token_type: 'bearer',
          user: {
            id: 10,
            email: 'officer@spcb.local',
            full_name: 'SPCB Officer',
            role: 'officer',
            agency_id: 1,
            is_active: true,
            is_approved: true,
            is_demo: false,
          },
        });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    expect(screen.queryByRole('button', { name: /Authority/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Sign In/i }));
    const inputs = document.querySelectorAll('input');
    await user.type(inputs[0], 'officer@spcb.local');
    await user.type(inputs[1], 'StrongPass123!');
    const submitBtn = document.querySelector('form button[type="submit"]') as HTMLButtonElement;
    await user.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Authority/i })).toBeInTheDocument();
    });
  });

  it('shows 401 screen when unauthenticated user clicks Report', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: /Report/i }));
    expect(screen.getByText(/401 — Authentication Required/i)).toBeInTheDocument();
  });

  it('signs in citizen via Google Identity Services callback when enabled', async () => {
    let capturedCallback: ((resp: { credential?: string }) => void) | null = null;
    window.google = {
      accounts: {
        id: {
          initialize: (cfg) => {
            capturedCallback = cfg.callback;
          },
          renderButton: (el) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.textContent = 'Continue with Google';
            btn.onclick = () => capturedCallback?.({ credential: 'mock-google-id-token-123456' });
            el.appendChild(btn);
          },
        },
      },
    };

    server.use(
      http.get('/api/auth/providers', () => {
        return HttpResponse.json({
          google_enabled: true,
          google_client_id: 'mock-client-id.apps.googleusercontent.com',
        });
      }),
      http.post('/api/auth/google', () => {
        return HttpResponse.json({
          pending_approval: false,
          access_token: 'mock-google-jwt',
          token_type: 'bearer',
          user: {
            id: 22,
            email: 'citizen@gmail.com',
            full_name: 'Google Citizen',
            role: 'citizen',
            auth_provider: 'google',
            is_active: true,
            is_approved: true,
            is_demo: false,
          },
        });
      })
    );

    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: /Sign In/i }));
    const googleBtn = await screen.findByRole('button', { name: /Continue with Google/i });
    await user.click(googleBtn);

    await waitFor(() => {
      expect(screen.getByText(/Google Citizen/i)).toBeInTheDocument();
    });

    delete window.google;
  });
});
