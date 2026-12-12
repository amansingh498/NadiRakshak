import { http, HttpResponse } from 'msw';

export const handlers = [
  http.get('/api/auth/providers', () => {
    return HttpResponse.json({
      google_enabled: false,
      google_client_id: null,
    });
  }),
  http.post('/api/auth/refresh', () => {
    return HttpResponse.json({ detail: 'Missing refresh token.' }, { status: 401 });
  }),
  http.post('/api/auth/logout', () => {
    return HttpResponse.json({ success: true });
  }),
  http.get('/api/rivers', () => {
    return HttpResponse.json([
      {
        id: 1,
        name: 'Yamuna (Delhi Stretch)',
        state: 'Delhi / NCR',
        length_km: 48.0,
        geometry_geojson: {
          type: 'LineString',
          coordinates: [
            [77.2285, 28.7112],
            [77.3105, 28.5441],
          ],
        },
      },
    ]);
  }),
  http.get('/api/incidents', () => {
    return HttpResponse.json([]);
  }),
  http.get('/api/hotspots', () => {
    return HttpResponse.json({ count: 0, clusters: [] });
  }),
  http.get('/api/rivers/:riverId/health', () => {
    return HttpResponse.json({
      river: { id: 1, name: 'Yamuna (Delhi Stretch)', state: 'Delhi / NCR', length_km: 48.0 },
      overall_health: {
        score: 65.0,
        band: 'Good',
        band_color: '#3b82f6',
        stations_count: 0,
        measurements_count: 0,
        disclaimer: 'Platform estimate.',
      },
      stations: [],
      measurements: [],
    });
  }),
  http.get('/api/ghat-advisory', () => {
    return HttpResponse.json({
      river_id: 1,
      standard_applied: 'CPCB Class B',
      disclaimer: 'Advisory',
      ghats: [],
    });
  }),
  http.get('/api/satellite/gap-filling', () => {
    return HttpResponse.json({
      river_id: 1,
      river_name: 'Yamuna (Delhi Stretch)',
      source: 'Sentinel-2',
      methodology: 'NDTI',
      resolution: '10m',
      is_gap_filling: true,
      segments: [],
    });
  }),
  http.get('/api/drains', () => {
    return HttpResponse.json([]);
  }),
];
