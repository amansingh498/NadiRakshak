import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '../contexts/AuthContext';
import { server } from '../test/mocks/server';
import { LoginPage, RegisterPage } from './AuthPages';
import { AuthorityDashboard } from './AuthorityDashboard';
import { BatchUploadModal } from './BatchUploadModal';
import { CitizenReportForm } from './CitizenReportForm';
import { ErrorBoundary } from './ErrorBoundary';
import { GhatSafetyAdvisory } from './GhatSafetyAdvisory';
import { ImpactMetricsView } from './ImpactMetricsView';
import { PRSTrendsView } from './PRSTrendsView';
import {
  AdminUsersAgenciesView,
  CitizenReportsView,
  SupervisorAssignmentView,
} from './RoleViews';
import { StandardsView } from './StandardsView';
import { TrackComplaintModal } from './TrackComplaintModal';

describe('Phase 5 Frontend Component & Form Tests', () => {
  it('RegisterPage shows pending-approval status for data_contributor', async () => {
    server.use(
      http.post('/api/auth/register', () =>
        HttpResponse.json(
          {
            user: {
              id: 2,
              email: 'lab@ngo.in',
              full_name: 'Lab One',
              role: 'data_contributor',
              is_active: true,
              is_approved: false,
              is_demo: false,
            },
          },
          { status: 201 }
        )
      )
    );

    const user = userEvent.setup();
    render(
      <AuthProvider>
        <RegisterPage onSuccess={vi.fn()} onSwitchMode={vi.fn()} />
      </AuthProvider>
    );

    await user.type(screen.getByLabelText(/Full Name/i), 'Lab One');
    await user.type(screen.getByLabelText(/Email/i), 'lab@ngo.in');
    await user.type(screen.getByLabelText(/Password/i), 'StrongPass123!');
    await user.selectOptions(screen.getByLabelText(/Account Type/i), 'data_contributor');
    await user.click(screen.getByRole('button', { name: /Register/i }));

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(/awaiting administrator approval/i);
    });
  });

  it('LoginPage displays error alert on 401 failure', async () => {
    server.use(
      http.post('/api/auth/login', () =>
        HttpResponse.json({ detail: 'Invalid email or password.' }, { status: 401 })
      )
    );
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <LoginPage onSuccess={vi.fn()} onSwitchMode={vi.fn()} />
      </AuthProvider>
    );
    await user.type(screen.getByLabelText(/Email/i), 'bad@test.in');
    await user.type(screen.getByLabelText(/Password/i), 'WrongPass123!');
    await user.click(screen.getByRole('button', { name: /Sign In/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Invalid email or password/i);
    });
  });

  it('PRSTrendsView loads summary and stretches', async () => {
    server.use(
      http.get('/api/prs/trends', () =>
        HttpResponse.json({
          total_stretches: 1,
          trend_counts: {
            delisted: 0,
            improved: 1,
            unchanged: 0,
            worse: 0,
            newly_identified: 0,
            unknown: 0,
          },
          source: 'CPCB 2025',
        })
      ),
      http.get('/api/prs/stretches', () =>
        HttpResponse.json({
          count: 1,
          stretches: [
            {
              id: 1,
              state: 'Delhi',
              river_name: 'YAMUNA',
              stretch_name: 'Wazirabad to Okhla',
              max_bod_mgl: 42.0,
              published_priority_class: 'I',
              computed_priority_class: 'I',
              trend_2018_2025: 'improved',
              parse_status: 'PARSED',
            },
          ],
        })
      )
    );

    render(<PRSTrendsView />);
    await waitFor(() => {
      expect(screen.getByText(/Wazirabad to Okhla/i)).toBeInTheDocument();
    });
  });

  it('GhatSafetyAdvisory renders informational disclaimer', async () => {
    server.use(
      http.get('/api/ghat-advisory', () =>
        HttpResponse.json({
          river_id: 1,
          standard_applied: 'CPCB Class B',
          disclaimer: 'Advisory',
          ghats: [
            {
              ghat_id: 1,
              ghat_name: 'Assi Ghat',
              district: 'Varanasi',
              latitude: 25.28,
              longitude: 83.0,
              health_score: 78,
              safety_status: 'SAFE FOR BATHING',
              badge: 'Safe',
              color: '#10b981',
              ritual_guidance: 'Suitable for Snan.',
              achamana_drinking_safe: false,
              skin_infection_risk: 'Low',
              do_mgl: 7.2,
              bod_mgl: 2.5,
              fecal_coliform: 300,
              updated_at: '2026-12-12T00:00:00',
            },
          ],
        })
      )
    );
    render(<GhatSafetyAdvisory riverId={1} riverName="Ganga" onSelectGhat={vi.fn()} />);
    await waitFor(() => {
      expect(screen.getByText(/Informational, not an official advisory/i)).toBeInTheDocument();
    });
  });

  it('TrackComplaintModal handles not-found error state', async () => {
    server.use(
      http.get('/api/incidents/track/:num', () =>
        HttpResponse.json({ detail: 'No report found' }, { status: 404 })
      )
    );
    const user = userEvent.setup();
    render(<TrackComplaintModal isOpen={true} onClose={vi.fn()} />);
    const input = screen.getByPlaceholderText(/R-2026/i);
    await user.clear(input);
    await user.type(input, 'R-2026-00000');
    await user.click(screen.getByRole('button', { name: /Track/i }));

    await waitFor(() => {
      expect(screen.getByText(/No report found/i)).toBeInTheDocument();
    });
  });

  it('CitizenReportForm submits report via MSW', async () => {
    server.use(
      http.post('/api/incidents', () =>
        HttpResponse.json(
          {
            success: true,
            tracking_number: 'R-2026-12345',
            incident: { id: 1, tracking_number: 'R-2026-12345' },
          },
          { status: 201 }
        )
      )
    );
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <CitizenReportForm
          rivers={[
            {
              id: 1,
              name: 'Yamuna',
              state: 'Delhi',
              length_km: 48,
            },
          ]}
          selectedRiverId={1}
          onReportSuccess={vi.fn()}
        />
      </AuthProvider>
    );
    const submitBtn = document.querySelector('form button[type="submit"]') as HTMLButtonElement;
    await user.click(submitBtn);
    await waitFor(() => {
      expect(screen.getByText(/R-2026-12345/i)).toBeInTheDocument();
    });
  });

  it('AuthorityDashboard renders incident queue and detail', async () => {
    server.use(
      http.get('/api/incidents/:id', () =>
        HttpResponse.json({
          incident: {
            id: 1,
            tracking_number: 'R-2026-1001',
            river_id: 1,
            latitude: 28.65,
            longitude: 77.25,
            location_name: 'ITO Ghat',
            pollution_type: 'sewage',
            description: 'Sewage overflow',
            image_url: null,
            evidence_score: 85,
            confidence: 'HIGH',
            severity: 'HIGH',
            status: 'REPORTED',
            reported_at: '2026-12-12T00:00:00',
            is_demo: true,
          },
          events: [],
          sla: { is_breached: false, elapsed_hours: 2, sla_limit_hours: 24, overdue_hours: 0 },
          impact_snapshot: null,
        })
      )
    );
    render(
      <AuthProvider>
        <AuthorityDashboard
          incidents={[
            {
              id: 1,
              tracking_number: 'R-2026-1001',
              river_id: 1,
              latitude: 28.65,
              longitude: 77.25,
              location_name: 'ITO Ghat',
              pollution_type: 'sewage',
              description: 'Sewage overflow',
              image_url: null,
              evidence_score: 85,
              confidence: 'HIGH',
              severity: 'HIGH',
              status: 'REPORTED',
              reported_at: '2026-12-12T00:00:00',
              is_demo: true,
            },
          ]}
          onIncidentUpdated={vi.fn()}
        />
      </AuthProvider>
    );
    await waitFor(() => {
      expect(screen.getAllByText(/ITO Ghat/i).length).toBeGreaterThan(0);
    });
  });

  it('ImpactMetricsView and StandardsView render API data', async () => {
    server.use(
      http.get('/api/impact/summary', () =>
        HttpResponse.json({
          monitored_km: 142.5,
          rivers_monitored: 2,
          measurements_ingested: 32,
          reports_submitted: 5,
          reports_resolved: 1,
          reports_active: 4,
          median_action_time_hours: 18.4,
          hotspots_detected: 2,
          estimated_untreated_discharge_stopped_kld: 150,
          estimated_downstream_pop_benefitted: 420000,
          disclaimer: 'Estimates only.',
        })
      ),
      http.get('/api/timeline', () =>
        HttpResponse.json({
          river_id: 1,
          trend: 'improving',
          monthly_series: [{ month: 'Mar 2026', score: 68, band: 'Good' }],
          key_interventions: [{ date: 'Feb 2026', title: 'Interceptor', impact: '+12' }],
        })
      ),
      http.get('/api/standards', () =>
        HttpResponse.json({
          version: 'cpcb_v1',
          source: 'CPCB Class B',
          parameters: {
            ph: { min: 6.5, max: 8.5, weight: 0.15, unit: 'pH', description: 'Acidity' },
            do_mgl: { min: 5.0, weight: 0.3, unit: 'mg/L', description: 'Dissolved Oxygen' },
            bod_mgl: { max: 3.0, weight: 0.3, unit: 'mg/L', description: 'BOD' },
            turbidity_ntu: { max: 10.0, weight: 0.1, unit: 'NTU', description: 'Turbidity' },
            fecal_coliform: { max_desirable: 500, max_permissible: 2500, weight: 0.15, unit: 'MPN/100mL', description: 'Coliform' },
          },
          health_bands: [{ band: 'Excellent', range: [80, 100], color: '#10b981', description: 'Clean' }],
        })
      )
    );
    render(
      <>
        <ImpactMetricsView />
        <StandardsView />
      </>
    );
    await waitFor(() => {
      expect(screen.getByText(/Estimates only/i)).toBeInTheDocument();
      expect(screen.getByText(/CPCB Designated Best-Use Water Quality Criteria/i)).toBeInTheDocument();
    });
  });

  it('BatchUploadModal ingests CSV via MSW', async () => {
    server.use(
      http.post('/api/measurements/batch', () =>
        HttpResponse.json({ success: true, count: 3, message: 'Ingested 3 rows' }, { status: 201 })
      )
    );
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <BatchUploadModal
          isOpen={true}
          onClose={vi.fn()}
          rivers={[{ id: 1, name: 'Yamuna', state: 'Delhi', length_km: 48 }]}
          onUploadSuccess={vi.fn()}
        />
      </AuthProvider>
    );
    await user.click(screen.getByRole('button', { name: /Ingest|Upload|Submit/i }));
    await waitFor(() => {
      expect(screen.getByText(/Ingested 3 rows/i)).toBeInTheDocument();
    });
  });

  it('RoleViews (CitizenReports, SupervisorAssignment, AdminUsersAgencies) and ErrorBoundary work', async () => {
    const { QueryClient, QueryClientProvider } = await import('@tanstack/react-query');
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    server.use(
      http.get('/api/incidents', () =>
        HttpResponse.json([
          {
            id: 1,
            tracking_number: 'R-2026-5555',
            river_id: 1,
            latitude: 28.65,
            longitude: 77.25,
            location_name: 'Yamuna Sector 1',
            pollution_type: 'industrial_outfall',
            description: 'Test',
            image_url: null,
            evidence_score: 80,
            confidence: 'HIGH',
            severity: 'CRITICAL',
            status: 'VERIFIED',
            reported_at: '2026-12-12T00:00:00',
            is_demo: false,
          },
        ])
      ),
      http.get('/api/admin/users', () =>
        HttpResponse.json([
          { id: 2, email: 'ngo@in', full_name: 'NGO Lab', role: 'data_contributor', is_active: true, is_approved: false },
        ])
      ),
      http.get('/api/admin/agencies', () =>
        HttpResponse.json([{ id: 1, name: 'Delhi PCC', code: 'SPCB', agency_type: 'SPCB' }])
      )
    );

    render(
      <ErrorBoundary>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <CitizenReportsView />
            <SupervisorAssignmentView />
            <AdminUsersAgenciesView />
          </AuthProvider>
        </QueryClientProvider>
      </ErrorBoundary>
    );

    await waitFor(() => {
      expect(screen.getAllByText(/R-2026-5555/i).length).toBeGreaterThan(0);
      expect(screen.getByText(/Approve Contributor/i)).toBeInTheDocument();
      expect(screen.getByText(/Delhi PCC/i)).toBeInTheDocument();
    });
  });
});
