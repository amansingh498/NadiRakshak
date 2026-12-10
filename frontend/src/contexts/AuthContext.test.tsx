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
});
