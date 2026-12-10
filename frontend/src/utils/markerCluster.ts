export interface ClusterPoint {
  id: number;
  latitude: number;
  longitude: number;
}

export interface MarkerCluster<T extends ClusterPoint> {
  key: string;
  latitude: number;
  longitude: number;
  count: number;
  items: T[];
}

/**
 * Grid-based spatial clustering for map markers.
 * Groups nearby points into clusters in O(N) time so 1,000+ markers render smoothly.
 */
export function clusterMarkers<T extends ClusterPoint>(
  points: T[],
  cellSizeDeg: number = 0.05
): MarkerCluster<T>[] {
  if (points.length === 0) return [];
  const buckets = new Map<string, T[]>();

  for (const pt of points) {
    const gx = Math.floor(pt.latitude / cellSizeDeg);
    const gy = Math.floor(pt.longitude / cellSizeDeg);
    const key = `${gx}:${gy}`;
    const list = buckets.get(key);
    if (list) {
      list.push(pt);
    } else {
      buckets.set(key, [pt]);
    }
  }

  const clusters: MarkerCluster<T>[] = [];
  for (const [key, items] of buckets.entries()) {
    let latSum = 0;
    let lngSum = 0;
    for (const item of items) {
      latSum += item.latitude;
      lngSum += item.longitude;
    }
    clusters.push({
      key,
      latitude: latSum / items.length,
      longitude: lngSum / items.length,
      count: items.length,
      items,
    });
  }
  return clusters;
}
