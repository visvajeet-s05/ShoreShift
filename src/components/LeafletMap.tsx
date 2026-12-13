import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';

export interface MapMarker {
  id: string;
  name: string;
  lat: number;
  lon: number;
  subtitle?: string;
  color?: string;
  radius?: number;
  confirmed?: boolean;
  selected?: boolean;
  payload?: any;
}

export interface MapPolylineFeature {
  id: string;
  coordinates: [number, number][]; // [lat, lon]
  color: string;
  weight?: number;
  dashArray?: string;
  label?: string;
  onClick?: () => void;
}

export interface MapGeoJsonLayer {
  id: string;
  data: any;
  color: string;
  fillOpacity?: number;
  weight?: number;
  dashArray?: string;
  label?: string;
  onFeatureClick?: (feature: any) => void;
}

interface LeafletMapProps {
  center?: [number, number];
  zoom?: number;
  heightClass?: string;
  markers?: MapMarker[];
  polylines?: MapPolylineFeature[];
  geoJsonLayers?: MapGeoJsonLayer[];
  drawPolygonCoords?: [number, number][]; // [lat, lon]
  onSelectMarker?: (id: string, payload?: any) => void;
  onMapClick?: (lat: number, lon: number) => void;
  basemap?: 'osm' | 'satellite';
  emptyOverlayTitle?: string;
  emptyOverlayText?: string;
}

const EMPTY_FEATURES: [] = [];

function tooltipText(label: string) {
  const content = document.createElement('span');
  content.textContent = label;
  return content;
}

export function LeafletMap({
  center = [10.8, 79.4],
  zoom = 7,
  heightClass = 'h-96',
  markers = EMPTY_FEATURES,
  polylines = EMPTY_FEATURES,
  geoJsonLayers = EMPTY_FEATURES,
  drawPolygonCoords = EMPTY_FEATURES,
  onSelectMarker,
  onMapClick,
  basemap = 'satellite',
  emptyOverlayTitle,
  emptyOverlayText,
}: LeafletMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const [cursorCoords, setCursorCoords] = useState<{ lat: number; lon: number } | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center,
      zoom,
      zoomControl: true,
    });
    L.control.scale({ imperial: false, position: 'bottomleft' }).addTo(map);
    const group = L.layerGroup().addTo(map);
    map.on('mousemove', (e: L.LeafletMouseEvent) => {
      setCursorCoords({ lat: Number(e.latlng.lat.toFixed(5)), lon: Number(e.latlng.lng.toFixed(5)) });
    });
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
      tileLayerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
    }
    const url =
      basemap === 'satellite'
        ? 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
        : 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
    const attribution =
      basemap === 'satellite'
        ? 'Tiles &copy; Esri World Imagery'
        : '&copy; OpenStreetMap contributors';

    tileLayerRef.current = L.tileLayer(url, { attribution, maxZoom: 19 }).addTo(map);
  }, [basemap]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const handler = (e: L.LeafletMouseEvent) => {
      if (onMapClick) {
        onMapClick(Number(e.latlng.lat.toFixed(5)), Number(e.latlng.lng.toFixed(5)));
      }
    };
    map.on('click', handler);
    return () => {
      map.off('click', handler);
    };
  }, [onMapClick]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.setView(center, zoom, { animate: false });
  }, [center[0], center[1], zoom]);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    for (const gj of geoJsonLayers) {
      try {
        L.geoJSON(gj.data, {
          style: {
            color: gj.color,
            weight: gj.weight ?? 2,
            dashArray: gj.dashArray,
            fillColor: gj.color,
            fillOpacity: gj.fillOpacity ?? 0.1,
          },
          onEachFeature: (feature, layer) => {
            if (gj.label) {
              layer.bindTooltip(tooltipText(gj.label), { sticky: true });
            }
            if (gj.onFeatureClick) {
              layer.on('click', () => gj.onFeatureClick!(feature));
            }
          },
        }).addTo(group);
      } catch {
        // Skip invalid GeoJSON geometry
      }
    }

    for (const line of polylines) {
      if (!line.coordinates || line.coordinates.length < 2) continue;
      const pl = L.polyline(line.coordinates, {
        color: line.color,
        weight: line.weight ?? 3,
        dashArray: line.dashArray,
        opacity: 0.92,
      });
      if (line.label) {
        pl.bindTooltip(tooltipText(line.label), { sticky: true });
      }
      if (line.onClick) {
        pl.on('click', line.onClick);
      }
      pl.addTo(group);
    }

    if (drawPolygonCoords.length >= 2) {
      if (drawPolygonCoords.length >= 3) {
        L.polygon(drawPolygonCoords, {
          color: '#f59e0b',
          weight: 2,
          dashArray: '5 4',
          fillColor: '#f59e0b',
          fillOpacity: 0.18,
        }).addTo(group);
      } else {
        L.polyline(drawPolygonCoords, { color: '#f59e0b', weight: 2, dashArray: '5 4' }).addTo(group);
      }
      drawPolygonCoords.forEach(([lat, lon], idx) => {
        L.circleMarker([lat, lon], {
          radius: 5,
          color: '#ffffff',
          weight: 1.5,
          fillColor: '#f59e0b',
          fillOpacity: 1,
        })
          .bindTooltip(`Vertex ${idx + 1}`)
          .addTo(group);
      });
    }

    for (const m of markers) {
      const marker = L.circleMarker([m.lat, m.lon], {
        radius: m.radius ?? (m.selected ? 9 : 6),
        color: m.selected ? '#0f172a' : '#ffffff',
        weight: m.selected ? 2.5 : 1.5,
        fillColor: m.color ?? (m.confirmed ? '#0d9488' : '#0284c7'),
        fillOpacity: 0.95,
      });
      const caption = document.createElement('div');
      const name = tooltipText(m.name);
      name.className = 'block text-xs font-medium';
      caption.append(name);
      if (m.subtitle) {
        const subtitle = tooltipText(m.subtitle);
        subtitle.className = 'block text-[11px] text-slate-500';
        caption.append(subtitle);
      }
      marker.bindTooltip(caption);
      if (onSelectMarker) {
        marker.on('click', () => onSelectMarker(m.id, m.payload));
      }
      marker.addTo(group);
    }
  }, [markers, polylines, geoJsonLayers, drawPolygonCoords, onSelectMarker]);

  return (
    <div className={`relative w-full ${heightClass} overflow-hidden rounded-[11px] border border-[var(--line)] bg-[#e8eef3]`}>
      <div ref={containerRef} className="h-full w-full" />
      {cursorCoords && (
        <div className="pointer-events-none absolute bottom-2 right-2 z-[400] rounded-md bg-[#0b1b2b]/88 px-2.5 py-1 font-mono text-[10.5px] tabular-nums text-slate-100 shadow-sm backdrop-blur-sm">
          {cursorCoords.lat.toFixed(5)}°N, {cursorCoords.lon.toFixed(5)}°E · WGS84
        </div>
      )}
      {emptyOverlayTitle && (
        <div className="pointer-events-none absolute bottom-8 left-3 right-3 z-[400] rounded-[10px] border border-[var(--line)] bg-white/95 px-3.5 py-2.5 text-xs shadow-sm backdrop-blur-sm sm:right-auto sm:max-w-sm">
          <p className="font-semibold text-[var(--ink)]">{emptyOverlayTitle}</p>
          {emptyOverlayText && <p className="mt-0.5 leading-relaxed text-[var(--muted)]">{emptyOverlayText}</p>}
        </div>
      )}
    </div>
  );
}
