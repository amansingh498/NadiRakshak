import React, { useState } from 'react';
import { QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, ExternalLink, RefreshCw, X } from 'lucide-react';
import { fetchJson, queryClient } from './api/client';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Navbar, NavTab } from './components/Navbar';
import { RiverHealthMap } from './components/RiverHealthMap';
import { CitizenReportForm } from './components/CitizenReportForm';
import { AuthorityDashboard } from './components/AuthorityDashboard';
import { ImpactMetricsView } from './components/ImpactMetricsView';
import { StandardsView } from './components/StandardsView';
import { TelegramAlertModal } from './components/TelegramAlertModal';
import { BatchUploadModal } from './components/BatchUploadModal';
import { TrackComplaintModal } from './components/TrackComplaintModal';
import { PRSTrendsView } from './components/PRSTrendsView';
import { AccessDeniedPage, LoginPage, RegisterPage } from './components/AuthPages';
import {
  AdminUsersAgenciesView,
  CitizenReportsView,
  SupervisorAssignmentView,
} from './components/RoleViews';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { River, Incident, Hotspot } from './types';

const AppContent: React.FC = () => {
  const { user, logout, authFetch } = useAuth();
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState<NavTab>('map');
  const [selectedRiverId, setSelectedRiverId] = useState<number>(1);
  const [isAlertsOpen, setIsAlertsOpen] = useState<boolean>(false);
  const [isBatchUploadOpen, setIsBatchUploadOpen] = useState<boolean>(false);
  const [isTrackOpen, setIsTrackOpen] = useState<boolean>(false);
  const [showServerBanner, setShowServerBanner] = useState<boolean>(true);

  const riversQ = useQuery<River[]>({
    queryKey: ['rivers'],
    queryFn: () => fetchJson<River[]>('/api/rivers?limit=50&offset=0'),
  });

  const hotspotsQ = useQuery<{ count: number; clusters: Hotspot[] }>({
    queryKey: ['hotspots'],
    queryFn: () => fetchJson<{ count: number; clusters: Hotspot[] }>('/api/hotspots?limit=50&offset=0'),
  });

  const incidentsQ = useQuery<Incident[]>({
    queryKey: ['incidents', user?.id, user?.role],
    queryFn: () => fetchJson<Incident[]>('/api/incidents?limit=50&offset=0', authFetch),
    enabled: Boolean(user && user.role !== 'data_contributor'),
  });

  const rivers = riversQ.data ?? [];
  const hotspots = hotspotsQ.data?.clusters ?? [];
  const incidents = incidentsQ.data ?? [];
  const currentRiver = rivers.find((r) => r.id === selectedRiverId) || rivers[0];
  const backendReady = !riversQ.isError && rivers.length > 0;
  const isRefreshing = riversQ.isFetching || hotspotsQ.isFetching || incidentsQ.isFetching;

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: ['rivers'] });
    qc.invalidateQueries({ queryKey: ['hotspots'] });
    qc.invalidateQueries({ queryKey: ['incidents'] });
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      {showServerBanner && (
        <div
          role="region"
          aria-label="Cloud backend server status"
          style={{
            background: backendReady
              ? 'linear-gradient(90deg, rgba(6, 78, 59, 0.95), rgba(15, 23, 42, 0.95))'
              : 'linear-gradient(90deg, rgba(124, 45, 18, 0.95), rgba(30, 27, 75, 0.95))',
            borderBottom: backendReady
              ? '1px solid rgba(16, 185, 129, 0.3)'
              : '1px solid rgba(249, 115, 22, 0.35)',
            padding: '8px 18px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '0.82rem',
            color: '#f8fafc',
            zIndex: 1100,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            {backendReady ? (
              <CheckCircle2 size={16} color="#34d399" style={{ flexShrink: 0 }} />
            ) : (
              <AlertCircle size={16} color="#fb923c" style={{ flexShrink: 0 }} />
            )}

            <span>
              {backendReady ? (
                <span>
                  <strong>Server Online &amp; Active:</strong> Real-time river telemetry, satellite
                  NDTI, and incident reporting are live.
                </span>
              ) : riversQ.isPending || riversQ.isFetching ? (
                <span>
                  <strong>Waking up backend server:</strong> The free cloud backend sleeps after
                  inactivity and may take up to a minute to restart.
                </span>
              ) : (
                <span>
                  <strong>Notice:</strong> The free cloud backend sleeps after inactivity. If data
                  is not loading, click to wake up the server.
                </span>
              )}
            </span>

            <a
              href="https://nadirakshak.onrender.com"
              target="_blank"
              rel="noopener noreferrer"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                padding: '3px 10px',
                borderRadius: '6px',
                background: 'rgba(255, 255, 255, 0.15)',
                border: '1px solid rgba(255, 255, 255, 0.25)',
                color: '#ffffff',
                textDecoration: 'none',
                fontWeight: 700,
                fontSize: '0.75rem',
                marginLeft: '6px',
              }}
            >
              <span>1. Open &amp; Wakeup Server</span>
              <ExternalLink size={12} />
            </a>

            <button
              type="button"
              onClick={refreshAll}
              disabled={isRefreshing}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                padding: '3px 10px',
                borderRadius: '6px',
                background: 'rgba(2, 132, 199, 0.35)',
                border: '1px solid rgba(56, 189, 248, 0.5)',
                color: '#e0f2fe',
                fontWeight: 700,
                fontSize: '0.75rem',
                cursor: isRefreshing ? 'wait' : 'pointer',
              }}
            >
              <RefreshCw size={12} className={isRefreshing ? 'spin' : ''} />
              <span>{isRefreshing ? 'Reconnecting...' : '2. Refresh App Data'}</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowServerBanner(false)}
            aria-label="Dismiss server status notice"
            title="Dismiss notice"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#cbd5e1',
              cursor: 'pointer',
              padding: '4px',
              display: 'flex',
              alignItems: 'center',
            }}
          >
            <X size={16} />
          </button>
        </div>
      )}

      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        activeRiver={currentRiver?.name || 'Yamuna (Delhi Stretch)'}
        user={user}
        onLogout={() => {
          logout();
          setActiveTab('map');
        }}
        onOpenAlerts={() => setIsAlertsOpen(true)}
        onOpenBatchUpload={() => setIsBatchUploadOpen(true)}
        onOpenTrack={() => setIsTrackOpen(true)}
      />

      <TelegramAlertModal
        isOpen={isAlertsOpen}
        onClose={() => setIsAlertsOpen(false)}
        activeRiver={currentRiver?.name || 'Yamuna (Delhi Stretch)'}
      />

      <BatchUploadModal
        isOpen={isBatchUploadOpen}
        onClose={() => setIsBatchUploadOpen(false)}
        rivers={rivers}
        onUploadSuccess={() => {
          refreshAll();
          setIsBatchUploadOpen(false);
        }}
      />

      <TrackComplaintModal isOpen={isTrackOpen} onClose={() => setIsTrackOpen(false)} />

      <main id="main-content" style={{ flex: 1 }}>
        {activeTab === 'map' && (
          <RiverHealthMap
            rivers={rivers}
            selectedRiverId={currentRiver?.id || selectedRiverId}
            onSelectRiver={(id) => setSelectedRiverId(id)}
            incidents={incidents}
            hotspots={hotspots}
          />
        )}

        {activeTab === 'prs' && <PRSTrendsView />}

        {activeTab === 'report' &&
          (user ? (
            user.role === 'citizen' ? (
              <CitizenReportForm
                rivers={rivers}
                selectedRiverId={currentRiver?.id || selectedRiverId}
                onReportSuccess={refreshAll}
              />
            ) : (
              <AccessDeniedPage statusCode={403} onGoHome={() => setActiveTab('map')} />
            )
          ) : (
            <AccessDeniedPage
              statusCode={401}
              onGoLogin={() => setActiveTab('login')}
              onGoHome={() => setActiveTab('map')}
            />
          ))}

        {activeTab === 'my-reports' &&
          (user?.role === 'citizen' ? (
            <CitizenReportsView />
          ) : (
            <AccessDeniedPage statusCode={403} onGoHome={() => setActiveTab('map')} />
          ))}

        {activeTab === 'authority' &&
          (user ? (
            ['officer', 'supervisor', 'admin'].includes(user.role) ? (
              <AuthorityDashboard incidents={incidents} onIncidentUpdated={refreshAll} />
            ) : (
              <AccessDeniedPage statusCode={403} onGoHome={() => setActiveTab('map')} />
            )
          ) : (
            <AccessDeniedPage
              statusCode={401}
              onGoLogin={() => setActiveTab('login')}
              onGoHome={() => setActiveTab('map')}
            />
          ))}

        {activeTab === 'supervisor' &&
          (user && ['supervisor', 'admin'].includes(user.role) ? (
            <SupervisorAssignmentView />
          ) : (
            <AccessDeniedPage statusCode={403} onGoHome={() => setActiveTab('map')} />
          ))}

        {activeTab === 'admin' &&
          (user?.role === 'admin' ? (
            <AdminUsersAgenciesView />
          ) : (
            <AccessDeniedPage statusCode={403} onGoHome={() => setActiveTab('map')} />
          ))}

        {activeTab === 'impact' && <ImpactMetricsView />}
        {activeTab === 'standards' && <StandardsView />}

        {activeTab === 'login' && (
          <LoginPage
            onSuccess={() => setActiveTab('map')}
            onSwitchMode={() => setActiveTab('register')}
          />
        )}

        {activeTab === 'register' && (
          <RegisterPage
            onSuccess={() => setActiveTab('login')}
            onSwitchMode={() => setActiveTab('login')}
          />
        )}
      </main>
    </div>
  );
};

export const App: React.FC = () => (
  <ErrorBoundary>
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </QueryClientProvider>
  </ErrorBoundary>
);

export default App;
