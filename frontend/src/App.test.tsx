import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from './App';

describe('App', () => {
  it('renders navigation and loads rivers via API', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getAllByText(/Yamuna \(Delhi Stretch\)/i).length).toBeGreaterThan(0);
    });
  });
});
