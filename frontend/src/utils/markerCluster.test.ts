import { describe, expect, it } from 'vitest';
import { clusterMarkers } from './markerCluster';

describe('clusterMarkers performance and grouping', () => {
  it('clusters 1,000 markers quickly and preserves total item count', () => {
    const points = Array.from({ length: 1000 }, (_, i) => ({
      id: i + 1,
      latitude: 28.5 + (i % 50) * 0.005,
      longitude: 77.1 + Math.floor(i / 50) * 0.005,
    }));

    const start = performance.now();
    const clusters = clusterMarkers(points, 0.05);
    const elapsedMs = performance.now() - start;

    expect(elapsedMs).toBeLessThan(50);
    expect(clusters.length).toBeLessThan(1000);
    const totalGrouped = clusters.reduce((acc, c) => acc + c.count, 0);
    expect(totalGrouped).toBe(1000);
  });
});
