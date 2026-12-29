import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Exact US fulfillment hub coordinates (used even when hubs come from /api/hubs)
const HUB_COORDS = {
  'US-LAX': [34.0522, -118.2437],
  'US-SEA': [47.6062, -122.3321],
  'US-DEN': [39.7392, -104.9903],
  'US-DAL': [32.7767, -96.7970],
  'US-CHI': [41.8781, -87.6298],
  'US-ATL': [33.7490, -84.3880],
  'US-NYC': [40.7128, -74.0060],
  'US-MIA': [25.7617, -80.1918],
};

function buildCurvedArc(start, end, steps = 28) {
  const [lat1, lon1] = start;
  const [lat2, lon2] = end;
  const midLat = (lat1 + lat2) / 2;
  const midLon = (lon1 + lon2) / 2;
  const dLat = lat2 - lat1;
  const dLon = lon2 - lon1;
  // Subtle perpendicular offset for readable overlapping routes
  const ctrlLat = midLat - dLon * 0.16;
  const ctrlLon = midLon + dLat * 0.16;

  const points = [];
  for (let i = 0; i <= steps; i += 1) {
    const t = i / steps;
    const inv = 1 - t;
    const lat = inv * inv * lat1 + 2 * inv * t * ctrlLat + t * t * lat2;
    const lon = inv * inv * lon1 + 2 * inv * t * ctrlLon + t * t * lon2;
    points.push([lat, lon]);
  }
  return points;
}

function computeProgressRatio(milestones = []) {
  if (!milestones.length) return 0.5;
  const doneCount = milestones.filter((m) => m.state === 'done').length;
  const activeCount = milestones.filter((m) => m.state === 'active').length;
  const raw = (doneCount + activeCount * 0.45) / milestones.length;
  // Keep vehicle pills clear of hub circle nodes at endpoints
  return Math.max(0.24, Math.min(0.78, raw));
}

function modeIconSvg(mode, color) {
  if (mode === 'Ocean') {
    return `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 21c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1 .6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1"/><path d="M19.38 20A11.6 11.6 0 0 0 21 14l-9-4-9 4c0 2.9.94 5.34 2.81 7.76"/><path d="M19 13V7a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v6"/><path d="M12 1v4"/></svg>`;
  }
  if (mode === 'Air') {
    return `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg>`;
  }
  return `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>`;
}

export default function EuropeMap({
  hubs,
  shipments,
  weatherByHub = {},
  roadRoutes = {},
  darkMode,
  onSelectShipment,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const tileLayerRef = useRef(null);
  const overlayGroupRef = useRef(null);
  const [hoveredHub, setHoveredHub] = useState(null);
  const [hoveredShipment, setHoveredShipment] = useState(null);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [39.5, -96.5],
      zoom: 4,
      minZoom: 3,
      maxZoom: 10,
      zoomControl: true,
      scrollWheelZoom: true,
    });

    const overlays = L.layerGroup().addTo(map);
    mapRef.current = map;
    overlayGroupRef.current = overlays;

    return () => {
      map.remove();
      mapRef.current = null;
      tileLayerRef.current = null;
      overlayGroupRef.current = null;
    };
  }, []);

  // Switch Carto Positron (Light) <-> Dark Matter (Dark) tiles smoothly
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
    }

    const tileUrl = darkMode
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';

    const layer = L.tileLayer(tileUrl, {
      subdomains: 'abcd',
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap &copy; CARTO',
    });
    layer.addTo(map);
    tileLayerRef.current = layer;
  }, [darkMode]);

  // Render corridors, real OSRM highways, moving markers, and hubs
  useEffect(() => {
    const group = overlayGroupRef.current;
    if (!group) return;
    group.clearLayers();

    const hubCoordsById = {};
    hubs.forEach((h) => {
      const coords =
        h.lat != null && h.lon != null ? [h.lat, h.lon] : HUB_COORDS[h.id];
      if (coords) hubCoordsById[h.id] = coords;
    });

    shipments
      .filter((s) => s.status !== 'Delivered')
      .forEach((shp) => {
        const orig = hubCoordsById[shp.originId];
        const dest = hubCoordsById[shp.destId];
        if (!orig || !dest) return;

        const color =
          shp.status === 'Delayed'
            ? '#F43F5E'
            : shp.status === 'At Risk'
            ? '#F59E0B'
            : shp.status === 'Mitigated'
            ? '#6366F1'
            : '#10B981';

        const routeKey = `${shp.originId}->${shp.destId}`;
        const osrmRoute = shp.mode === 'Road' ? roadRoutes[routeKey] : null;
        const path =
          osrmRoute?.coords?.length >= 2
            ? osrmRoute.coords
            : buildCurvedArc(orig, dest);

        const ratio = computeProgressRatio(shp.milestones);
        const splitIdx = Math.max(1, Math.min(path.length - 1, Math.floor(path.length * ratio)));
        const completedPath = path.slice(0, splitIdx + 1);
        const remainingPath = path.slice(splitIdx);

        // Completed route leg (solid)
        const doneLine = L.polyline(completedPath, {
          color,
          weight: 3.25,
          opacity: 0.9,
        });
        doneLine.on('click', () => onSelectShipment(shp));
        doneLine.on('mouseover', () =>
          setHoveredShipment({ shp, osrmRoute, pct: Math.round(ratio * 100) })
        );
        doneLine.on('mouseout', () => setHoveredShipment(null));
        doneLine.addTo(group);

        // Remaining leg (dashed)
        if (remainingPath.length >= 2) {
          const remLine = L.polyline(remainingPath, {
            color,
            weight: 2,
            opacity: 0.55,
            dashArray: shp.mode === 'Ocean' ? '4 6' : '6 5',
          });
          remLine.on('click', () => onSelectShipment(shp));
          remLine.on('mouseover', () =>
            setHoveredShipment({ shp, osrmRoute, pct: Math.round(ratio * 100) })
          );
          remLine.on('mouseout', () => setHoveredShipment(null));
          remLine.addTo(group);
        }

        // Crisp self-centering transport pill positioned at live progress
        const pos = path[splitIdx];
        const pct = Math.round(ratio * 100);
        const pillBg = darkMode ? '#0F172A' : '#FFFFFF';
        const pillText = darkMode ? '#F1F5F9' : '#0F172A';
        const icon = L.divIcon({
          className: '',
          iconSize: [0, 0],
          iconAnchor: [0, 0],
          html: `<div style="transform:translate(-50%,-50%);display:inline-flex;align-items:center;gap:4px;background:${pillBg};color:${pillText};border:1.5px solid ${color};border-radius:9999px;padding:2px 7px;font-family:'JetBrains Mono',monospace;font-size:10px;font-weight:600;line-height:1.2;box-shadow:0 2px 6px rgba(15,23,42,0.18);cursor:pointer;white-space:nowrap;">${modeIconSvg(shp.mode, color)}<span>${shp.id}</span><span style="opacity:0.6;font-weight:500;">${pct}%</span></div>`,
        });

        const marker = L.marker(pos, { icon, zIndexOffset: 250 });
        marker.on('mouseover', () =>
          setHoveredShipment({ shp, osrmRoute, pct })
        );
        marker.on('mouseout', () => setHoveredShipment(null));
        marker.on('click', () => onSelectShipment(shp));
        marker.addTo(group);
      });

    // Draw US fulfillment hub nodes
    hubs.forEach((hub) => {
      const coords = hubCoordsById[hub.id];
      if (!coords) return;

      const fill =
        hub.status === 'congested'
          ? '#F43F5E'
          : hub.status === 'watch'
          ? '#F59E0B'
          : darkMode
          ? '#E2E8F0'
          : '#0F172A';

      if (hub.status !== 'normal') {
        L.circleMarker(coords, {
          radius: 10,
          color: fill,
          weight: 0,
          fillColor: fill,
          fillOpacity: 0.18,
          interactive: false,
        }).addTo(group);
      }

      const node = L.circleMarker(coords, {
        radius: 5,
        color: darkMode ? '#0F172A' : '#FFFFFF',
        weight: 2,
        fillColor: fill,
        fillOpacity: 1,
      });

      node.bindTooltip(hub.short, {
        permanent: true,
        direction: 'bottom',
        offset: [0, 6],
        className: 'meridian-hub-label',
      });

      node.on('mouseover', () => {
        setHoveredShipment(null);
        setHoveredHub(hub);
      });
      node.on('mouseout', () => setHoveredHub(null));
      node.addTo(group);
    });
  }, [hubs, shipments, roadRoutes, darkMode, onSelectShipment]);

  const hoveredWeather = hoveredHub ? weatherByHub[hoveredHub.id] : null;

  return (
    <div className="meridian-map relative flex-1 overflow-hidden rounded-lg border border-slate-100 bg-slate-100 dark:border-slate-800 dark:bg-slate-950">
      <div ref={containerRef} className="h-full min-h-[340px] w-full" />

      {/* Unified Meridian Hover Card (Hub OR Shipment) */}
      {(hoveredHub || hoveredShipment) && (
        <div className="pointer-events-none absolute bottom-3 left-3 z-30 max-w-xs rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-xs shadow-md backdrop-blur dark:border-slate-700 dark:bg-slate-900/95">
          {hoveredHub ? (
            <>
              <p className="font-semibold text-slate-900 dark:text-slate-100">
                {hoveredHub.name}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Avg Wait Time:{' '}
                <span className="font-mono font-medium text-slate-800 dark:text-slate-200">
                  {hoveredHub.dwellHrs}h
                </span>{' '}
                · Status:{' '}
                <span className="capitalize font-medium text-slate-800 dark:text-slate-200">
                  {hoveredHub.status}
                </span>
              </p>
              {hoveredWeather && (
                <p className="mt-0.5 text-[11px] text-indigo-700 dark:text-indigo-300">
                  Live Weather: {hoveredWeather.condition}, {hoveredWeather.tempC}°C · Wind{' '}
                  {hoveredWeather.windMs} m/s
                </p>
              )}
            </>
          ) : (
            <>
              <div className="flex items-center gap-2">
                <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                  {hoveredShipment.shp.id}
                </span>
                <span className="text-[11px] font-medium text-indigo-700 dark:text-indigo-300">
                  {hoveredShipment.shp.status} · {hoveredShipment.pct}%
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-300">
                {hoveredShipment.shp.origin} → {hoveredShipment.shp.destination} ({hoveredShipment.shp.mode})
              </p>
              {hoveredShipment.osrmRoute && (
                <p className="mt-0.5 font-mono text-[10px] text-slate-500 dark:text-slate-400">
                  OSRM Highway: {hoveredShipment.osrmRoute.distanceKm} km (~{hoveredShipment.osrmRoute.durationHrs}h)
                </p>
              )}
              <p className="mt-0.5 text-[10px] text-slate-400">Click pill to open transit timeline</p>
            </>
          )}
        </div>
      )}
    </div>
  );
}
