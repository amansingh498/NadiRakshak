import React, { useState } from 'react';
import { QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query';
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
