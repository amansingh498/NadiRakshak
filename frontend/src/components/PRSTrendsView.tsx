import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

interface PRSStretch {
  id: number;
  state: string;
  river_name: string;
  stretch_name: string;
  max_bod_mgl: number | null;
  published_priority_class: string | null;
  computed_priority_class: string | null;
  trend_2018_2025: string;
  parse_status: string;
}

interface PRSTrendsSummary {
  total_stretches: number;
  trend_counts: Record<string, number>;
  source: string;
}

export const PRSTrendsView: React.FC = () => {
  const { t } = useTranslation();
  const [summary, setSummary] = useState<PRSTrendsSummary | null>(null);
  const [stretches, setStretches] = useState<PRSStretch[]>([]);
  const [trendFilter, setTrendFilter] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    let active = true;
    const qs = trendFilter ? `?trend=${encodeURIComponent(trendFilter)}` : '';
    Promise.all([
      fetch('/api/prs/trends').then((r) => r.json()),
      fetch(`/api/prs/stretches${qs}`).then((r) => r.json()),
    ])
      .then(([sumData, listData]) => {
        if (!active) return;
        setSummary(sumData);
        setStretches(listData.stretches || []);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [trendFilter]);

  return (
    <div style={{ maxWidth: '1200px', margin: '24px auto', padding: '0 24px', color: '#f8fafc' }}>
      <h2 style={{ margin: '0 0 6px 0' }}>{t('prs.title')}</h2>
      <p style={{ margin: '0 0 18px 0', color: '#94a3b8', fontSize: '0.9rem' }}>
        {t('prs.subtitle')}
      </p>

      {summary && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
            gap: '12px',
            marginBottom: '20px',
          }}
        >
          {[
            { key: 'delisted', label: t('prs.delisted') },
            { key: 'improved', label: t('prs.improved') },
            { key: 'unchanged', label: t('prs.unchanged') },
            { key: 'worse', label: t('prs.worse') },
            { key: 'newly_identified', label: t('prs.newlyIdentified') },
          ].map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setTrendFilter(trendFilter === item.key ? '' : item.key)}
              style={{
                textAlign: 'left',
                padding: '12px 14px',
                borderRadius: '8px',
                border:
                  trendFilter === item.key ? '1px solid #0284c7' : '1px solid #1e293b',
                background: '#0f172a',
                color: '#f8fafc',
                cursor: 'pointer',
              }}
            >
              <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>{item.label}</div>
              <div style={{ fontSize: '1.35rem', fontWeight: 700, marginTop: '4px' }}>
                {summary.trend_counts[item.key] ?? 0}
              </div>
            </button>
          ))}
        </div>
      )}

      {loading ? (
        <p style={{ color: '#94a3b8' }}>{t('prs.loading')}</p>
      ) : stretches.length === 0 ? (
        <p style={{ color: '#94a3b8' }}>{t('prs.empty')}</p>
      ) : (
        <div style={{ overflowX: 'auto', border: '1px solid #1e293b', borderRadius: '8px' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem' }}>
            <thead>
              <tr style={{ background: '#0f172a', textAlign: 'left', color: '#cbd5e1' }}>
                <th style={{ padding: '10px 12px' }}>State</th>
                <th style={{ padding: '10px 12px' }}>River</th>
                <th style={{ padding: '10px 12px' }}>Stretch</th>
                <th style={{ padding: '10px 12px' }}>Max BOD (mg/L)</th>
                <th style={{ padding: '10px 12px' }}>Published Class</th>
                <th style={{ padding: '10px 12px' }}>2018-2025 Trend</th>
              </tr>
            </thead>
            <tbody>
              {stretches.slice(0, 100).map((s) => (
                <tr key={s.id} style={{ borderTop: '1px solid #1e293b' }}>
                  <td style={{ padding: '8px 12px' }}>{s.state}</td>
                  <td style={{ padding: '8px 12px', fontWeight: 600 }}>{s.river_name}</td>
                  <td style={{ padding: '8px 12px', color: '#cbd5e1' }}>{s.stretch_name}</td>
                  <td style={{ padding: '8px 12px' }}>
                    {s.max_bod_mgl !== null ? s.max_bod_mgl : s.parse_status}
                  </td>
                  <td style={{ padding: '8px 12px' }}>{s.published_priority_class || '-'}</td>
                  <td style={{ padding: '8px 12px' }}>{s.trend_2018_2025}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
