import { useCallback, useEffect, useMemo, useState } from 'react';
import { Navigate, NavLink, Route, Routes } from 'react-router-dom';
import axios from 'axios';
import { io } from 'socket.io-client';
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';
const SOCKET_URL = import.meta.env.VITE_SOCKET_URL || window.location.origin;

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000
});

const endpointByAlgorithm = {
  dijkstra: '/route/dijkstra',
  astar: '/route/astar',
  'floyd-warshall': '/route/floyd-warshall'
};

const priorities = ['critical', 'high', 'medium', 'low'];

function parseError(error, fallback) {
  return error?.response?.data?.error?.message || error?.message || fallback;
}

function formatDistance(value) {
  if (!Number.isFinite(Number(value))) return 'N/A';
  return `${(Number(value) / 1000).toFixed(2)} km`;
}

function formatEta(value) {
  if (!Number.isFinite(Number(value))) return 'N/A';
  const minutes = Math.round(Number(value) / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return `${hours}h ${rest}m`;
}

function formatExecution(value) {
  if (!Number.isFinite(Number(value))) return 'N/A';
  return `${Number(value).toFixed(2)} ms`;
}

function mapPathToLatLng(path, nodeIndex) {
  if (!Array.isArray(path)) return [];
  return path
    .map((id) => nodeIndex.get(Number(id)))
    .filter(Boolean)
    .map((node) => [Number(node.latitude), Number(node.longitude)]);
}

function Header({ activeCount }) {
  return (
    <header className="app-header">
      <div className="brand">IARS Mumbai - Single File Build</div>
      <nav className="nav">
        <NavLink to="/" end>
          Dispatch Console
        </NavLink>
        <NavLink to="/history">Route History</NavLink>
        <NavLink to="/admin">Admin Graph</NavLink>
      </nav>
      <div className="meta">Active Dispatches: {activeCount}</div>
    </header>
  );
}

function ErrorBanner({ message }) {
  if (!message) return null;
  return <div className="error-banner">{message}</div>;
}

function DispatchMap({
  center,
  stations,
  hospitals,
  incidentPin,
  selectedHospitalId,
  routeLatLng,
  onSelectStation
}) {
  return (
    <div className="map-shell">
      <MapContainer center={center} zoom={12} className="map-canvas" scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {stations.map((station) => (
          <CircleMarker
            key={station.id}
            center={[Number(station.latitude), Number(station.longitude)]}
            radius={7}
            pathOptions={{ color: '#2e7d32', fillColor: '#43a047', fillOpacity: 0.95, weight: 1 }}
            eventHandlers={{ click: () => onSelectStation(station) }}
          >
            <Popup>
              <strong>{station.label}</strong>
              <br />
              Station #{station.id}
            </Popup>
          </CircleMarker>
        ))}

        {hospitals.map((hospital) => {
          const selected = Number(selectedHospitalId) === Number(hospital.id);
          return (
            <CircleMarker
              key={hospital.id}
              center={[Number(hospital.latitude), Number(hospital.longitude)]}
              radius={selected ? 10 : 8}
              pathOptions={{
                color: selected ? '#bf360c' : '#c62828',
                fillColor: selected ? '#ff7043' : '#ef5350',
                fillOpacity: 0.95,
                weight: selected ? 2 : 1
              }}
            >
              <Popup>
                <strong>{hospital.label}</strong>
                <br />
                ER: {hospital.erStatus || 'unknown'}
              </Popup>
            </CircleMarker>
          );
        })}

        {incidentPin && (
          <CircleMarker
            center={[Number(incidentPin.latitude), Number(incidentPin.longitude)]}
            radius={9}
            pathOptions={{ color: '#6a1b9a', fillColor: '#8e24aa', fillOpacity: 0.95, weight: 2 }}
          >
            <Popup>Selected Incident</Popup>
          </CircleMarker>
        )}

        {Array.isArray(routeLatLng) && routeLatLng.length > 1 && (
          <Polyline positions={routeLatLng} pathOptions={{ color: '#005ecf', weight: 5 }} />
        )}
      </MapContainer>

      <div className="legend">
        <span>
          <i className="dot station" /> Stations
        </span>
        <span>
          <i className="dot hospital" /> Hospitals
        </span>
        <span>
          <i className="dot incident" /> Incident
        </span>
        <span>
          <i className="dot route" /> Route
        </span>
      </div>
    </div>
  );
}

function CompareTable({ compareResult }) {
  if (!compareResult?.results) return null;

  const entries = Object.entries(compareResult.results);
  if (entries.length === 0) return null;

  return (
    <section className="compare-card">
      <h3>Algorithm Comparison</h3>
      <table>
        <thead>
          <tr>
            <th>Algorithm</th>
            <th>Distance</th>
            <th>ETA</th>
            <th>Execution</th>
            <th>Reachable</th>
          </tr>
        </thead>
        <tbody>
          {entries.map(([name, route]) => (
            <tr key={name} className={compareResult?.chosen?.algorithm === name ? 'chosen-row' : ''}>
              <td>{name}</td>
              <td>{formatDistance(route?.distance)}</td>
              <td>{formatEta(route?.etaSeconds)}</td>
              <td>{formatExecution(route?.executionMs)}</td>
              <td>{route?.reachable ? 'Yes' : 'No'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        Chosen: <strong>{compareResult?.chosen?.algorithm || 'N/A'}</strong>
      </p>
    </section>
  );
}

function RouteSummary({ algorithm, routeResult, compareResult, destinationHospital }) {
  const resolved = algorithm === 'compare' ? compareResult?.results?.[compareResult?.chosen?.algorithm] : routeResult;

  return (
    <section className="panel-section">
      <h3>Route Summary</h3>
      {!resolved && <p className="hint">No route calculated yet.</p>}
      {resolved && (
        <div className="result-grid">
          <span>Algorithm</span>
          <b>{algorithm === 'compare' ? compareResult?.chosen?.algorithm || 'N/A' : algorithm}</b>

          <span>Distance</span>
          <b>{formatDistance(resolved.distance)}</b>

          <span>ETA</span>
          <b>{formatEta(resolved.etaSeconds)}</b>

          <span>Execution</span>
          <b>{formatExecution(resolved.executionMs)}</b>

          <span>Nodes Visited</span>
          <b>{resolved.nodesVisited ?? 'N/A'}</b>

          <span>Hospital</span>
          <b>{destinationHospital?.label || 'N/A'}</b>
        </div>
      )}
    </section>
  );
}

function ActiveDispatchBar({ items }) {
  return (
    <section className="active-strip">
      {items.length === 0 && <span>No active dispatches</span>}
      {items.map((item) => (
        <span key={item.id} className="pill">
          #{item.id} {item.patientName} ({item.priority})
        </span>
      ))}
    </section>
  );
}

function DispatchConsole({ graph, graphLoading, graphError, loadActiveDispatches, activeDispatches, pushError }) {
  const [algorithm, setAlgorithm] = useState('astar');
  const [hospitalMode, setHospitalMode] = useState('auto');
  const [search, setSearch] = useState('');
  const [sourceNodeId, setSourceNodeId] = useState(null);
  const [incidentPin, setIncidentPin] = useState(null);
  const [selectedHospitalId, setSelectedHospitalId] = useState('');

  const [patientName, setPatientName] = useState('');
  const [priority, setPriority] = useState('high');

  const [routeResult, setRouteResult] = useState(null);
  const [compareResult, setCompareResult] = useState(null);
  const [destinationNodeId, setDestinationNodeId] = useState(null);
  const [destinationHospital, setDestinationHospital] = useState(null);
  const [routeLatLng, setRouteLatLng] = useState([]);

  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');

  const nodeIndex = useMemo(() => {
    return new Map((graph.nodes || []).map((node) => [Number(node.id), node]));
  }, [graph.nodes]);

  const selectIncident = useCallback((station) => {
    if (!station) return;

    setSourceNodeId(Number(station.id));
    setIncidentPin({ latitude: Number(station.latitude), longitude: Number(station.longitude) });
    setError('');
  }, []);

  function pickStationFromSearch() {
    const q = search.trim().toLowerCase();
    if (!q) return;

    const stations = graph.stations || [];
    const match =
      stations.find((station) => station.label?.toLowerCase().startsWith(q)) ||
      stations.find((station) => station.label?.toLowerCase().includes(q));

    if (!match) {
      setError('No matching designated location. Choose from green station points.');
      return;
    }

    selectIncident(match);
  }

  function mapRouteCoords(routePayload, fallbackPath = []) {
    if (Array.isArray(routePayload?.pathCoordinates) && routePayload.pathCoordinates.length > 0) {
      return routePayload.pathCoordinates.map((point) => [Number(point[0]), Number(point[1])]);
    }
    return mapPathToLatLng(fallbackPath, nodeIndex);
  }

  async function calculateRoute() {
    if (!sourceNodeId || !incidentPin) {
      setError('Pick an incident location first.');
      return;
    }

    setWorking(true);
    setError('');

    try {
      let nextDestinationId = hospitalMode === 'manual' ? Number(selectedHospitalId) || null : null;
      let nextHospital = null;

      if (hospitalMode === 'manual') {
        if (!nextDestinationId) {
          throw new Error('Choose a hospital when manual mode is enabled.');
        }
        nextHospital = (graph.hospitals || []).find((hospital) => Number(hospital.id) === Number(nextDestinationId)) || null;
      } else {
        const { data: nearest } = await api.post('/hospitals/nearest', {
          latitude: incidentPin.latitude,
          longitude: incidentPin.longitude,
          sourceNodeId,
          algorithm: algorithm === 'compare' ? 'astar' : algorithm,
          candidateLimit: 5
        });

        nextHospital = nearest?.hospital || null;
        nextDestinationId = Number(nextHospital?.id) || null;

        if (!nextDestinationId) {
          throw new Error('No reachable hospital found from this incident point.');
        }

        setSelectedHospitalId(String(nextDestinationId));
      }

      if (algorithm === 'compare') {
        const { data } = await api.post('/route/compare', {
          sourceNodeId,
          destinationNodeId: nextDestinationId
        });

        const chosenAlgo = data?.chosen?.algorithm;
        const chosenRoute = chosenAlgo ? data?.results?.[chosenAlgo] : null;

        if (!chosenRoute?.reachable || !Array.isArray(chosenRoute.path) || chosenRoute.path.length === 0) {
          throw new Error('No reachable route found for the selected incident location.');
        }

        setCompareResult(data);
        setRouteResult(null);
        setRouteLatLng(mapRouteCoords(chosenRoute, chosenRoute.path));
      } else {
        const endpoint = endpointByAlgorithm[algorithm] || endpointByAlgorithm.astar;
        const { data } = await api.post(endpoint, {
          sourceNodeId,
          destinationNodeId: nextDestinationId
        });

        if (!data?.reachable || !Array.isArray(data.path) || data.path.length === 0) {
          throw new Error('No reachable route found for the selected incident location.');
        }

        setRouteResult(data);
        setCompareResult(null);
        setRouteLatLng(mapRouteCoords(data, data.path));
      }

      setDestinationHospital(nextHospital);
      setDestinationNodeId(nextDestinationId);
    } catch (err) {
      setError(parseError(err, 'Route calculation failed.'));
    } finally {
      setWorking(false);
    }
  }

  async function createDispatch() {
    if (!patientName.trim()) {
      setError('Patient name is required before dispatch creation.');
      return;
    }

    if (!sourceNodeId || !destinationNodeId) {
      setError('Calculate route before creating dispatch.');
      return;
    }

    setWorking(true);
    setError('');

    try {
      const finalAlgorithm =
        algorithm === 'compare' ? compareResult?.chosen?.algorithm || 'astar' : algorithm;

      await api.post('/dispatch', {
        patientName: patientName.trim(),
        sourceNodeId,
        destinationNodeId: hospitalMode === 'manual' ? destinationNodeId : null,
        autoSelectHospital: hospitalMode !== 'manual',
        priority,
        algorithm: finalAlgorithm,
        candidateLimit: 5,
        metadata: {
          mode: hospitalMode,
          incident: incidentPin
        }
      });

      await loadActiveDispatches();
      setPatientName('');
    } catch (err) {
      const message = parseError(err, 'Dispatch creation failed.');
      setError(message);
      pushError(message);
    } finally {
      setWorking(false);
    }
  }

  function clearAll() {
    setSearch('');
    setSourceNodeId(null);
    setIncidentPin(null);
    setSelectedHospitalId('');
    setRouteResult(null);
    setCompareResult(null);
    setDestinationNodeId(null);
    setDestinationHospital(null);
    setRouteLatLng([]);
    setError('');
    setHospitalMode('auto');
  }

  return (
    <main className="page">
      <ErrorBanner message={error || graphError} />

      <section className="dispatch-layout">
        <DispatchMap
          center={[19.076, 72.8777]}
          stations={graph.stations || []}
          hospitals={graph.hospitals || []}
          incidentPin={incidentPin}
          selectedHospitalId={selectedHospitalId}
          routeLatLng={routeLatLng}
          onSelectStation={selectIncident}
        />

        <aside className="panel">
          <section className="panel-section">
            <h3>Incident Location</h3>
            <div className="row">
              <input
                placeholder="Search by station name"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
              <button type="button" className="secondary" onClick={pickStationFromSearch}>
                Find
              </button>
            </div>

            <select
              value={sourceNodeId || ''}
              onChange={(event) => {
                const id = Number(event.target.value);
                const station = (graph.stations || []).find((item) => Number(item.id) === id);
                selectIncident(station);
              }}
            >
              <option value="">Choose designated station</option>
              {(graph.stations || []).map((station) => (
                <option key={station.id} value={station.id}>
                  {station.label}
                </option>
              ))}
            </select>

            <p className="hint">
              {incidentPin
                ? `Selected: ${incidentPin.latitude.toFixed(5)}, ${incidentPin.longitude.toFixed(5)}`
                : 'Select from map or dropdown.'}
            </p>
          </section>

          <section className="panel-section">
            <h3>Hospital Selection</h3>
            <label className="radio">
              <input
                type="radio"
                name="hospital-mode"
                checked={hospitalMode === 'auto'}
                onChange={() => setHospitalMode('auto')}
              />
              Auto nearest reachable
            </label>
            <label className="radio">
              <input
                type="radio"
                name="hospital-mode"
                checked={hospitalMode === 'manual'}
                onChange={() => setHospitalMode('manual')}
              />
              Manual hospital pick
            </label>

            <select
              value={selectedHospitalId}
              onChange={(event) => setSelectedHospitalId(event.target.value)}
              disabled={hospitalMode !== 'manual'}
            >
              <option value="">Choose hospital</option>
              {(graph.hospitals || []).map((hospital) => (
                <option key={hospital.id} value={hospital.id}>
                  {hospital.label}
                </option>
              ))}
            </select>

            <p className="hint">Auto-selected hospital: {destinationHospital?.label || 'N/A'}</p>
          </section>

          <section className="panel-section">
            <h3>Algorithm</h3>
            <select value={algorithm} onChange={(event) => setAlgorithm(event.target.value)}>
              <option value="dijkstra">Dijkstra</option>
              <option value="astar">A*</option>
              <option value="floyd-warshall">Floyd-Warshall</option>
              <option value="compare">Compare All</option>
            </select>
          </section>

          <section className="panel-section">
            <h3>Dispatch Details</h3>
            <input
              value={patientName}
              onChange={(event) => setPatientName(event.target.value)}
              placeholder="Patient name"
            />

            <select value={priority} onChange={(event) => setPriority(event.target.value)}>
              {priorities.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </section>

          <div className="button-grid">
            <button type="button" onClick={calculateRoute} disabled={working || graphLoading}>
              {working ? 'Working...' : 'Calculate Route'}
            </button>
            <button type="button" className="secondary" onClick={createDispatch} disabled={working}>
              Create Dispatch
            </button>
            <button type="button" className="secondary" onClick={clearAll}>
              Clear
            </button>
          </div>

          <RouteSummary
            algorithm={algorithm}
            routeResult={routeResult}
            compareResult={compareResult}
            destinationHospital={destinationHospital}
          />
        </aside>
      </section>

      <CompareTable compareResult={compareResult} />
      <ActiveDispatchBar items={activeDispatches} />
    </main>
  );
}

function HistoryPage({ pushError }) {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get('/dispatch/history', { params: { limit: 200, offset: 0 } });
      setRows(Array.isArray(data) ? data : []);
    } catch (error) {
      pushError(parseError(error, 'Failed to load route history.'));
      setRows([]);
    } finally {
      setLoading(false);
    }
  }, [pushError]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <main className="page compact">
      <div className="inline-head">
        <h2>Dispatch Route History</h2>
        <button type="button" className="secondary" onClick={load}>
          Refresh
        </button>
      </div>

      {loading && <p>Loading history...</p>}

      {!loading && (
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Algorithm</th>
              <th>Distance</th>
              <th>ETA</th>
              <th>Execution</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{row.id}</td>
                <td>{row.algorithm}</td>
                <td>{formatDistance(row.distance)}</td>
                <td>{formatEta(row.etaSeconds)}</td>
                <td>{formatExecution(row.executionMs)}</td>
                <td>{new Date(row.createdAt).toLocaleString('en-IN')}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6}>No records yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      )}
    </main>
  );
}

function AdminGraphPage({ graph, graphLoading, reloadGraph }) {
  return (
    <main className="page compact">
      <div className="inline-head">
        <h2>Graph Overview</h2>
        <button type="button" className="secondary" onClick={reloadGraph}>
          Refresh
        </button>
      </div>

      {graphLoading && <p>Loading graph...</p>}

      <div className="admin-grid">
        <article>
          <h3>Nodes</h3>
          <p>{graph.nodes.length}</p>
        </article>
        <article>
          <h3>Edges</h3>
          <p>{graph.edges.length}</p>
        </article>
        <article>
          <h3>Hospitals</h3>
          <p>{graph.hospitals.length}</p>
        </article>
        <article>
          <h3>Stations</h3>
          <p>{graph.stations.length}</p>
        </article>
      </div>

      <p>
        Last updated: {graph.lastUpdated ? new Date(graph.lastUpdated).toLocaleString('en-IN') : 'never'}
      </p>
      <p>Graph edits are available through backend admin endpoints (`/api/v1/graph/*`).</p>
    </main>
  );
}

export default function App() {
  const [graph, setGraph] = useState({
    nodes: [],
    edges: [],
    hospitals: [],
    stations: [],
    hash: null,
    lastUpdated: null
  });

  const [graphLoading, setGraphLoading] = useState(true);
  const [graphError, setGraphError] = useState('');
  const [activeDispatches, setActiveDispatches] = useState([]);

  const pushError = useCallback((message) => {
    setGraphError(message || 'Unexpected error');
  }, []);

  const loadGraph = useCallback(async () => {
    setGraphLoading(true);
    setGraphError('');
    try {
      const [snapshotRes, hospitalsRes, stationsRes] = await Promise.all([
        api.get('/graph/snapshot'),
        api.get('/graph/hospitals'),
        api.get('/graph/stations')
      ]);

      const snapshot = snapshotRes.data || {};
      setGraph({
        nodes: Array.isArray(snapshot.nodes) ? snapshot.nodes : [],
        edges: Array.isArray(snapshot.edges) ? snapshot.edges : [],
        hospitals: Array.isArray(hospitalsRes.data) ? hospitalsRes.data : [],
        stations: Array.isArray(stationsRes.data) ? stationsRes.data : [],
        hash: snapshot.hash || null,
        lastUpdated: snapshot.lastUpdated || null
      });
    } catch (error) {
      setGraphError(parseError(error, 'Failed to load graph data.'));
    } finally {
      setGraphLoading(false);
    }
  }, []);

  const loadActiveDispatches = useCallback(async () => {
    try {
      const { data } = await api.get('/dispatch', {
        params: { status: 'created', limit: 200, offset: 0 }
      });
      setActiveDispatches(Array.isArray(data) ? data : []);
    } catch (error) {
      setGraphError(parseError(error, 'Failed to load active dispatches.'));
      setActiveDispatches([]);
    }
  }, []);

  useEffect(() => {
    loadGraph();
    loadActiveDispatches();
  }, [loadGraph, loadActiveDispatches]);

  useEffect(() => {
    const socket = io(SOCKET_URL, {
      transports: ['websocket', 'polling']
    });

    const onDispatchCreated = (payload) => {
      setActiveDispatches((current) => {
        const next = [payload, ...current.filter((item) => item.id !== payload.id)];
        return next.slice(0, 200);
      });
    };

    const onDispatchStatusUpdated = (payload) => {
      setActiveDispatches((current) => current.filter((item) => item.id !== payload.id));
    };

    const onGraphUpdated = () => {
      loadGraph();
    };

    socket.on('dispatch:created', onDispatchCreated);
    socket.on('dispatch:status_updated', onDispatchStatusUpdated);
    socket.on('graph:updated', onGraphUpdated);

    return () => {
      socket.off('dispatch:created', onDispatchCreated);
      socket.off('dispatch:status_updated', onDispatchStatusUpdated);
      socket.off('graph:updated', onGraphUpdated);
      socket.disconnect();
    };
  }, [loadGraph]);

  return (
    <div className="app-root">
      <Header activeCount={activeDispatches.length} />
      <ErrorBanner message={graphError} />

      <Routes>
        <Route
          path="/"
          element={
            <DispatchConsole
              graph={graph}
              graphLoading={graphLoading}
              graphError={graphError}
              loadActiveDispatches={loadActiveDispatches}
              activeDispatches={activeDispatches}
              pushError={pushError}
            />
          }
        />
        <Route path="/history" element={<HistoryPage pushError={pushError} />} />
        <Route
          path="/admin"
          element={<AdminGraphPage graph={graph} graphLoading={graphLoading} reloadGraph={loadGraph} />}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}
