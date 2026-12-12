import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { fetchJson } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { Incident } from '../types';

export const CitizenReportsView: React.FC = () => {
  const { authFetch } = useAuth();
  const { data, isLoading, error } = useQuery<Incident[]>({
    queryKey: ['incidents', 'citizen'],
    queryFn: () => fetchJson<Incident[]>('/api/incidents?limit=50&offset=0', authFetch),
  });

  if (isLoading) return <p style={{ padding: '24px', color: 'var(--text-secondary)' }}>Loading your reports...</p>;
  if (error) return <p role="alert" style={{ padding: '24px', color: '#f87171' }}>{(error as Error).message}</p>;

  return (
    <div style={{ maxWidth: '1200px', margin: '24px auto', padding: '0 24px' }}>
      <h2 style={{ marginBottom: '16px' }}>My Submitted Reports</h2>
      {!data || data.length === 0 ? (
        <div className="card-panel" style={{ color: 'var(--text-secondary)' }}>
          You have not submitted any pollution reports yet.
        </div>
      ) : (
        <div className="card-panel" style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.88rem' }}>
            <thead>
              <tr style={{ textAlign: 'left', borderBottom: '1px solid var(--border-strong)' }}>
                <th style={{ padding: '8px' }}>Tracking #</th>
                <th style={{ padding: '8px' }}>Location</th>
                <th style={{ padding: '8px' }}>Category</th>
                <th style={{ padding: '8px' }}>Severity</th>
                <th style={{ padding: '8px' }}>Status</th>
              </tr>
            </thead>
            <tbody>
              {data.map((inc) => (
                <tr key={inc.id} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                  <td style={{ padding: '8px', fontWeight: 600 }}>{inc.tracking_number}</td>
                  <td style={{ padding: '8px' }}>{inc.location_name}</td>
                  <td style={{ padding: '8px' }}>{inc.pollution_type}</td>
                  <td style={{ padding: '8px' }}>{inc.severity}</td>
                  <td style={{ padding: '8px' }}>{inc.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export const SupervisorAssignmentView: React.FC = () => {
  const { authFetch } = useAuth();
  const qc = useQueryClient();
  const [note, setNote] = useState('Supervisor action');

  const { data: incidents, isLoading } = useQuery<Incident[]>({
    queryKey: ['incidents', 'supervisor'],
    queryFn: () => fetchJson<Incident[]>('/api/incidents?limit=50&offset=0', authFetch),
  });

  const transitionMut = useMutation({
    mutationFn: ({ id, target_status }: { id: number; target_status: string }) =>
      fetchJson(`/api/incidents/${id}/transition`, authFetch, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_status, note }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['incidents'] });
    },
  });

  if (isLoading) return <p style={{ padding: '24px', color: 'var(--text-secondary)' }}>Loading agency queue...</p>;

  return (
    <div style={{ maxWidth: '1200px', margin: '24px auto', padding: '0 24px' }}>
      <h2 style={{ marginBottom: '12px' }}>Supervisor Assignment & Closure</h2>
      <div style={{ marginBottom: '16px', maxWidth: '420px' }}>
        <label style={{ display: 'block', fontSize: '0.85rem', marginBottom: '4px' }}>
          Action Note (required for closure/assignment)
          <input
            className="input-field"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            style={{ marginTop: '4px' }}
          />
        </label>
      </div>
      {!incidents || incidents.length === 0 ? (
        <div className="card-panel" style={{ color: 'var(--text-secondary)' }}>
          No incidents assigned to your agency.
        </div>
      ) : (
        <div className="card-panel" style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {incidents.map((inc) => (
            <div
              key={inc.id}
              className="card-subtle"
              style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}
            >
              <div>
                <strong>{inc.tracking_number}</strong> — {inc.location_name} ({inc.status})
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                {inc.status === 'VERIFIED' && (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => transitionMut.mutate({ id: inc.id, target_status: 'ASSIGNED' })}
                  >
                    Assign
                  </button>
                )}
                {inc.status !== 'RESOLVED' && (
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => transitionMut.mutate({ id: inc.id, target_status: 'RESOLVED' })}
                  >
                    Close / Resolve
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

interface AdminUserRow {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_approved: boolean;
}

interface AdminAgencyRow {
  id: number;
  name: string;
  code: string;
  agency_type: string;
}

export const AdminUsersAgenciesView: React.FC = () => {
  const { authFetch } = useAuth();
  const qc = useQueryClient();
  const [agName, setAgName] = useState('');
  const [agCode, setAgCode] = useState('');
  const [agType, setAgType] = useState<'ULB' | 'SPCB' | 'JAL_BOARD' | 'DGC'>('SPCB');

  const usersQ = useQuery<AdminUserRow[]>({
    queryKey: ['admin', 'users'],
    queryFn: () => fetchJson<AdminUserRow[]>('/api/admin/users?limit=100&offset=0', authFetch),
  });

  const agenciesQ = useQuery<AdminAgencyRow[]>({
    queryKey: ['admin', 'agencies'],
    queryFn: () => fetchJson<AdminAgencyRow[]>('/api/admin/agencies?limit=100&offset=0', authFetch),
  });

  const approveMut = useMutation({
    mutationFn: ({ id, is_approved }: { id: number; is_approved: boolean }) =>
      fetchJson(`/api/admin/users/${id}`, authFetch, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_approved }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin', 'users'] }),
  });

  const createAgencyMut = useMutation({
    mutationFn: () =>
      fetchJson('/api/admin/agencies', authFetch, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: agName, code: agCode, agency_type: agType }),
      }),
    onSuccess: () => {
      setAgName('');
      setAgCode('');
      qc.invalidateQueries({ queryKey: ['admin', 'agencies'] });
    },
  });

  return (
    <div style={{ maxWidth: '1200px', margin: '24px auto', padding: '0 24px', display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <h2>Admin: Users & Agencies</h2>

      <div className="card-panel">
        <h3 style={{ marginBottom: '12px' }}>Users & Contributor Approvals</h3>
        {usersQ.isLoading ? (
          <p style={{ color: 'var(--text-secondary)' }}>Loading users...</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {(usersQ.data || []).map((u) => (
              <div key={u.id} className="card-subtle" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                <div>
                  <strong>{u.full_name}</strong> ({u.email}) — <span>{u.role}</span>
                </div>
                {!u.is_approved && (
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => approveMut.mutate({ id: u.id, is_approved: true })}
                  >
                    Approve Contributor
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card-panel">
        <h3 style={{ marginBottom: '12px' }}>Agencies</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createAgencyMut.mutate();
          }}
          style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', marginBottom: '16px' }}
        >
          <input className="input-field" style={{ maxWidth: '220px' }} placeholder="Agency Name" required value={agName} onChange={(e) => setAgName(e.target.value)} />
          <input className="input-field" style={{ maxWidth: '140px' }} placeholder="Code" required value={agCode} onChange={(e) => setAgCode(e.target.value)} />
          <select aria-label="Agency Type" className="input-field" style={{ maxWidth: '150px' }} value={agType} onChange={(e) => setAgType(e.target.value as 'ULB' | 'SPCB' | 'JAL_BOARD' | 'DGC')}>
            <option value="SPCB">SPCB</option>
            <option value="ULB">ULB</option>
            <option value="JAL_BOARD">JAL_BOARD</option>
            <option value="DGC">DGC</option>
          </select>
          <button type="submit" className="btn-primary">Create Agency</button>
        </form>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {(agenciesQ.data || []).map((a) => (
            <div key={a.id} className="card-subtle">
              <strong>{a.code}</strong> — {a.name} ({a.agency_type})
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
