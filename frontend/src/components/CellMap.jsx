import React, { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import { MapContainer, TileLayer, Rectangle, Popup, GeoJSON, useMap, useMapEvents } from 'react-leaflet';

/**
 * One map style for every cell layer in the app (heat, hotspots, simulator, plan), matching the raster heatmaps:
 * each 100 m grid cell is a filled square, the municipal outline and 2017 wards are drawn in cyan, the background is
 * plain white (optional OpenStreetMap streets). Click any cell for its details.
 *
 * props:
 *   cells       [{ lat, lon, color, ...anything }]   (already clipped to the municipal area by the API)
 *   renderPopup (cell) => ReactNode                   optional
 *   legend      ReactNode                             optional, shown bottom-right
 *   height      css height (default 520px)
 */

// half a 100 m cell in degrees at Pune's latitude (~18.5 N)
const HALF_LAT = 0.00045;
const HALF_LON = 0.000475;
const OVERLAP = 1.12;
const WARD_URL = '/data/pune-admin-wards_2017.geojson';
let wardCache = null;

function useWards() {
  const [w, setW] = useState(wardCache);
  useEffect(() => {
    if (wardCache) return;
    fetch(WARD_URL).then((r) => (r.ok ? r.json() : null)).then((d) => { if (d) { wardCache = d; setW(d); } }).catch(() => {});
  }, []);
  return w;
}

/**
 * Fit the map to the wards, and keep it correct when the container changes size. Leaflet measures its box once at
 * start-up; inside a card that is still laying out, that size is wrong, so the view lands off-centre and cells are
 * clipped against the wrong bounds (an empty map). A ResizeObserver re-measures and re-fits until the user pans/zooms.
 */
function FitToWards({ wards }) {
  const map = useMap();
  const userMoved = useRef(false);
  useEffect(() => {
    if (!wards) return undefined;
    let bounds = null;
    try { bounds = L.geoJSON(wards).getBounds(); } catch { /* keep default view */ }
    const fit = () => {
      map.invalidateSize({ animate: false });
      if (bounds && bounds.isValid() && !userMoved.current) map.fitBounds(bounds, { padding: [10, 10], animate: false });
    };
    const markUser = () => { userMoved.current = true; };
    map.on('dragstart', markUser);
    map.getContainer().addEventListener('wheel', markUser, { passive: true });
    fit();
    const t = setTimeout(fit, 250);               // after the surrounding layout settles
    const ro = new ResizeObserver(() => fit());
    ro.observe(map.getContainer());
    return () => {
      clearTimeout(t); ro.disconnect(); map.off('dragstart', markUser);
      map.getContainer().removeEventListener('wheel', markUser);
    };
  }, [wards, map]);
  return null;
}

function ClickToInspect({ cells, onPick }) {
  useMapEvents({
    click(e) {
      const { lat, lng } = e.latlng;
      let best = null; let bd = Infinity;
      for (const c of cells) {
        const d = Math.abs(c.lat - lat) / HALF_LAT + Math.abs(c.lon - lng) / HALF_LON;
        if (d < bd) { bd = d; best = c; }
      }
      onPick(best && bd <= 3 ? best : null);
    }
  });
  return null;
}

export default function CellMap({ cells = [], renderPopup, legend, height = '520px', children }) {
  const wards = useWards();
  const [basemap, setBasemap] = useState('none');
  const [picked, setPicked] = useState(null);

  // Rectangles are cheap on the canvas renderer; memo so popups / basemap toggles do not re-create 25k layers.
  // Each square is drawn ~12 % larger than the cell so neighbours overlap: otherwise anti-aliased edges leave
  // white seams between cells (a visible grid).
  const squares = useMemo(() => cells.map((c, i) => (
    <Rectangle key={i} interactive={false}
      bounds={[[c.lat - HALF_LAT * OVERLAP, c.lon - HALF_LON * OVERLAP], [c.lat + HALF_LAT * OVERLAP, c.lon + HALF_LON * OVERLAP]]}
      pathOptions={{ fillColor: c.color, fillOpacity: 1, stroke: false }} />
  )), [cells]);

  return (
    // isolation: isolate keeps Leaflet's high z-index controls (zoom, toggles) inside this box, so they do not
    // float over the sticky page header when the page scrolls
    <div className="relative rounded-lg overflow-hidden border border-slate-800" style={{ height, background: '#ffffff', isolation: 'isolate', zIndex: 0 }}>
      <MapContainer center={[18.52, 73.86]} zoom={11} scrollWheelZoom preferCanvas zoomSnap={0.25}
        className="w-full h-full cellmap">
        {basemap === 'streets' && (
          <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" opacity={0.55} />
        )}
        {squares}
        {wards && (
          <>
            <GeoJSON data={wards} interactive={false} style={{ color: '#22d3ee', weight: 1.2, fillOpacity: 0, dashArray: '6 3 1 3' }} />
            <FitToWards wards={wards} />
          </>
        )}
        <ClickToInspect cells={cells} onPick={setPicked} />
        {picked && renderPopup && (
          <Popup position={[picked.lat, picked.lon]} eventHandlers={{ remove: () => setPicked(null) }}>
            {renderPopup(picked)}
          </Popup>
        )}
        {children}
      </MapContainer>
      <div className="absolute top-2 right-2 z-[400] flex gap-1 text-[10px]">
        {[['none', 'Plain'], ['streets', 'Streets']].map(([k, l]) => (
          <button key={k} onClick={() => setBasemap(k)}
            className={`px-2 py-1 rounded border ${basemap === k ? 'bg-slate-900 text-white border-slate-700' : 'bg-white/90 text-slate-700 border-slate-300'}`}>{l}</button>
        ))}
      </div>
      {legend && (
        <div className="absolute bottom-3 right-3 z-[400] bg-white/95 border border-slate-300 rounded-lg p-2 text-[10px] text-slate-700 shadow">
          {legend}
        </div>
      )}
      <div className="absolute bottom-3 left-3 z-[400] bg-white/90 border border-slate-300 rounded px-1.5 py-0.5 text-[9px] text-slate-600">
        100 m cells · PMC wards (2017) · click a cell
      </div>
    </div>
  );
}
