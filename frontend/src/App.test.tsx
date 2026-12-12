import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { App } from './App';

describe('App', () => {
  it('renders navigation, server wakeup banner, and loads rivers via API', async () => {
    const user = userEvent.setup();
    render(<App />);
    await waitFor(() => {
      expect(screen.getAllByText(/Yamuna \(Delhi Stretch\)/i).length).toBeGreaterThan(0);
    });
    expect(screen.getByText(/Server Online & Active/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Dismiss server status notice/i }));
    expect(screen.queryByText(/Server Online & Active/i)).not.toBeInTheDocument();
  });
});
