import math
import os
import time
from datetime import UTC, datetime
from typing import Any

import httpx
import socketio
import uvicorn
from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

load_dotenv()

PORT = int(os.getenv('PORT', '4000'))
API_PREFIX = os.getenv('API_PREFIX', '/api/v1')
CORS_ORIGIN = os.getenv('CORS_ORIGIN', '*')
NOMINATIM_URL = os.getenv('NOMINATIM_URL', 'https://nominatim.openstreetmap.org')
NOMINATIM_USER_AGENT = os.getenv('NOMINATIM_USER_AGENT', 'iars-python-backend/1.0')

NODE_SEED = [
    ('KEM Hospital, Parel', 18.9984, 72.8417, 'hospital', 'open'),
    ('Sion Hospital', 19.0467, 72.8613, 'hospital', 'busy'),
    ('Nair Hospital', 18.9686, 72.8209, 'hospital', 'open'),
    ('Lilavati Hospital', 19.0516, 72.8295, 'hospital', 'open'),
    ('Cooper Hospital', 19.1136, 72.8364, 'hospital', 'open'),
    ('CSMT Station', 18.9402, 72.8356, 'station', None),
    ('Dadar Station', 19.0178, 72.8478, 'station', None),
    ('Bandra Station', 19.0544, 72.8406, 'station', None),
    ('Andheri Station', 19.1197, 72.8464, 'station', None),
    ('Kurla Station', 19.0728, 72.8793, 'station', None),
    ('Parel Ambulance Depot', 19.0057, 72.8426, 'station', None),
    ('Andheri Ambulance Depot', 19.1171, 72.8552, 'station', None),
    ('Juhu Circle', 19.1072, 72.8263, 'station', None),
    ('Mumbai Airport Terminal 1', 19.0896, 72.8656, 'station', None),
    ('BKC Jio World Drive', 19.0634, 72.866, 'station', None),
    ('Dharavi 90 Feet Road', 19.0435, 72.8587, 'station', None),
    ('Shivaji Park', 19.0272, 72.8352, 'station', None),
    ('Siddhivinayak Temple', 19.0169, 72.8302, 'station', None),
    ('Haji Ali Dargah', 18.9827, 72.8088, 'station', None),
    ('Byculla Zoo', 18.9762, 72.8331, 'station', None),
]

EDGE_SEED = [
    (1, 3, 3970, 397, 1),
    (1, 6, 6503, 650, 1),
    (1, 7, 2250, 225, 1),
    (1, 11, 817, 90, 1),
    (1, 17, 3275, 328, 1),
    (1, 18, 2386, 239, 1),
    (1, 19, 3875, 388, 1),
    (1, 20, 2629, 263, 1),
    (2, 4, 3386, 339, 1),
    (2, 7, 3513, 351, 1),
    (2, 8, 2338, 234, 1),
    (2, 10, 3464, 346, 1),
    (2, 14, 4792, 479, 1),
    (2, 15, 1922, 192, 1),
    (2, 16, 449, 90, 1),
    (2, 17, 3497, 350, 1),
    (3, 6, 3516, 352, 1),
    (3, 19, 2019, 202, 1),
    (3, 20, 1536, 154, 1),
    (4, 8, 1207, 121, 1),
    (4, 13, 6192, 619, 1),
    (4, 14, 5679, 568, 1),
    (4, 16, 3199, 320, 1),
    (4, 17, 2779, 278, 1),
    (5, 9, 1251, 125, 1),
    (5, 12, 2013, 201, 1),
    (5, 13, 1278, 128, 1),
    (5, 14, 4066, 407, 1),
    (6, 19, 5502, 550, 1),
    (6, 20, 4012, 401, 1),
    (7, 11, 1452, 145, 1),
    (7, 16, 3079, 308, 1),
    (7, 17, 1687, 169, 1),
    (7, 18, 1853, 185, 1),
    (8, 13, 6060, 606, 1),
    (8, 14, 4714, 471, 1),
    (8, 15, 2851, 285, 1),
    (8, 16, 2256, 226, 1),
    (8, 17, 3077, 308, 1),
    (9, 12, 969, 97, 1),
    (9, 13, 2528, 253, 1),
    (9, 14, 3908, 391, 1),
    (10, 14, 2358, 236, 1),
    (10, 15, 1745, 175, 1),
    (10, 16, 3912, 391, 1),
    (11, 17, 2514, 251, 1),
    (11, 18, 1803, 180, 1),
    (11, 20, 3429, 343, 1),
    (12, 13, 3230, 323, 1),
    (12, 14, 3247, 325, 1),
    (13, 14, 4570, 457, 1),
    (13, 15, 6413, 641, 1),
    (14, 15, 2914, 291, 1),
    (14, 16, 5177, 518, 1),
    (15, 16, 2342, 234, 1),
    (16, 17, 3064, 306, 1),
    (17, 18, 1260, 126, 1),
    (19, 20, 2655, 266, 1),
]

nodes = [
    {
        'id': i + 1,
        'label': label,
        'latitude': latitude,
        'longitude': longitude,
        'nodeType': node_type,
        'erStatus': er_status or 'open',
        'isActive': True,
    }
    for i, (label, latitude, longitude, node_type, er_status) in enumerate(NODE_SEED)
]

edges = [
    {
        'id': i + 1,
        'fromNodeId': from_node,
        'toNodeId': to_node,
        'distanceMeters': distance,
        'baseTravelTimeSeconds': eta,
        'isBidirectional': bool(bidi),
    }
    for i, (from_node, to_node, distance, eta, bidi) in enumerate(EDGE_SEED)
]

dispatches: list[dict[str, Any]] = []
route_history: list[dict[str, Any]] = []
next_dispatch_id = 1
next_history_id = 1

_fw_dist: dict[int, dict[int, float]] | None = None
_fw_next: dict[int, dict[int, int | None]] | None = None


class APIError(Exception):
    def __init__(self, status_code: int, message: str, code: str = 'BAD_REQUEST'):
        self.status_code = status_code
        self.message = message
        self.code = code
        super().__init__(message)


def now() -> str:
    return datetime.now(UTC).isoformat().replace('+00:00', 'Z')


def parse_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def graph_hash() -> str:
    return f"{len(nodes)}-{len(edges)}"


def traffic_window() -> str:
    h = datetime.now().hour
    if (8 <= h < 11) or (17 <= h < 21):
        return 'peak'
    if (11 <= h < 17) or (21 <= h < 23):
        return 'moderate'
    return 'off_peak'


def node_map() -> dict[int, dict[str, Any]]:
    return {n['id']: n for n in nodes}


def hospitals() -> list[dict[str, Any]]:
    return [n for n in nodes if n['nodeType'] == 'hospital' and n['isActive'] is not False]


def stations() -> list[dict[str, Any]]:
    return [n for n in nodes if n['nodeType'] == 'station' and n['isActive'] is not False]


def haversine(a: dict[str, float], b: dict[str, float]) -> float:
    def rad(x: float) -> float:
        return (x * math.pi) / 180.0

    dlat = rad(float(b['latitude']) - float(a['latitude']))
    dlon = rad(float(b['longitude']) - float(a['longitude']))
    p = (
        math.sin(dlat / 2) ** 2
        + math.cos(rad(float(a['latitude'])))
        * math.cos(rad(float(b['latitude'])))
        * math.sin(dlon / 2) ** 2
    )
    return 6371000.0 * 2.0 * math.asin(math.sqrt(p))


def build_adjacency() -> dict[int, list[dict[str, Any]]]:
    adj: dict[int, list[dict[str, Any]]] = {}
    for edge in edges:
        adj.setdefault(edge['fromNodeId'], []).append(
            {
                'to': edge['toNodeId'],
                'distance': edge['distanceMeters'],
                'eta': edge['baseTravelTimeSeconds'],
            }
        )
        if edge['isBidirectional']:
            adj.setdefault(edge['toNodeId'], []).append(
                {
                    'to': edge['fromNodeId'],
                    'distance': edge['distanceMeters'],
                    'eta': edge['baseTravelTimeSeconds'],
                }
            )
    return adj


def build_segment_map() -> dict[str, dict[str, int]]:
    seg: dict[str, dict[str, int]] = {}
    for edge in edges:
        seg[f"{edge['fromNodeId']}:{edge['toNodeId']}"] = {
            'distance': edge['distanceMeters'],
            'eta': edge['baseTravelTimeSeconds'],
        }
        if edge['isBidirectional']:
            seg[f"{edge['toNodeId']}:{edge['fromNodeId']}"] = {
                'distance': edge['distanceMeters'],
                'eta': edge['baseTravelTimeSeconds'],
            }
    return seg


def base_route(source: int, destination: int, algorithm: str, execution_ms: float) -> dict[str, Any]:
    return {
        'algorithm': algorithm,
        'sourceNodeId': source,
        'destinationNodeId': destination,
        'path': [],
        'pathNodes': [],
        'pathCoordinates': [],
        'distance': None,
        'etaSeconds': None,
        'nodesVisited': 0,
        'reachable': False,
        'executionMs': round(execution_ms, 3),
        'trafficWindow': traffic_window(),
    }


def path_details(path: list[int], nmap: dict[int, dict[str, Any]], seg_map: dict[str, dict[str, int]]) -> dict[str, Any]:
    path_nodes = []
    for nid in path:
        node = nmap.get(nid)
        if node:
            path_nodes.append(
                {
                    'id': node['id'],
                    'label': node['label'],
                    'nodeType': node['nodeType'],
                    'latitude': node['latitude'],
                    'longitude': node['longitude'],
                }
            )

    path_coordinates = [[n['latitude'], n['longitude']] for n in path_nodes]
    distance = 0
    eta_seconds = 0

    for i in range(len(path) - 1):
        segment = seg_map.get(f"{path[i]}:{path[i + 1]}")
        if segment:
            distance += segment['distance']
            eta_seconds += segment['eta']

    return {
        'pathNodes': path_nodes,
        'pathCoordinates': path_coordinates,
        'distance': distance,
        'etaSeconds': eta_seconds,
    }


def reconstruct_path(prev: dict[int, int], source: int, destination: int) -> list[int]:
    path: list[int] = []
    cursor = destination
    while True:
        path.append(cursor)
        if cursor == source:
            break
        if cursor not in prev:
            return []
        cursor = prev[cursor]
    path.reverse()
    return path


def dijkstra(source_node_id: Any, destination_node_id: Any) -> dict[str, Any]:
    started = time.perf_counter()
    source = parse_int(source_node_id, -1)
    destination = parse_int(destination_node_id, -1)

    nmap = node_map()
    if source not in nmap or destination not in nmap:
        return base_route(source, destination, 'dijkstra', (time.perf_counter() - started) * 1000)

    adj = build_adjacency()
    seg_map = build_segment_map()

    dist: dict[int, float] = {source: 0.0}
    prev: dict[int, int] = {}
    visited: set[int] = set()
    queue: list[dict[str, float | int]] = [{'node': source, 'cost': 0.0}]

    while queue:
        queue.sort(key=lambda x: float(x['cost']))
        current = queue.pop(0)
        node = int(current['node'])
        if node in visited:
            continue

        visited.add(node)
        if node == destination:
            break

        for edge in adj.get(node, []):
            nxt = int(edge['to'])
            next_cost = float(current['cost']) + float(edge['distance'])
            if next_cost < dist.get(nxt, float('inf')):
                dist[nxt] = next_cost
                prev[nxt] = node
                queue.append({'node': nxt, 'cost': next_cost})

    path = reconstruct_path(prev, source, destination)
    if not path:
        out = base_route(source, destination, 'dijkstra', (time.perf_counter() - started) * 1000)
        out['nodesVisited'] = len(visited)
        return out

    details = path_details(path, nmap, seg_map)
    return {
        'algorithm': 'dijkstra',
        'sourceNodeId': source,
        'destinationNodeId': destination,
        'path': path,
        **details,
        'nodesVisited': len(visited),
        'reachable': True,
        'executionMs': round((time.perf_counter() - started) * 1000, 3),
        'trafficWindow': traffic_window(),
    }


def astar(source_node_id: Any, destination_node_id: Any) -> dict[str, Any]:
    started = time.perf_counter()
    source = parse_int(source_node_id, -1)
    destination = parse_int(destination_node_id, -1)

    nmap = node_map()
    if source not in nmap or destination not in nmap:
        return base_route(source, destination, 'astar', (time.perf_counter() - started) * 1000)

    adj = build_adjacency()
    seg_map = build_segment_map()

    def heuristic(node_id: int) -> float:
        return haversine(nmap[node_id], nmap[destination])

    open_set: list[dict[str, float | int]] = [{'node': source, 'f': heuristic(source)}]
    g_score: dict[int, float] = {source: 0.0}
    prev: dict[int, int] = {}
    closed: set[int] = set()

    while open_set:
        open_set.sort(key=lambda x: float(x['f']))
        current = open_set.pop(0)
        node = int(current['node'])

        if node in closed:
            continue
        if node == destination:
            break

        closed.add(node)

        for edge in adj.get(node, []):
            nxt = int(edge['to'])
            tentative_g = g_score.get(node, float('inf')) + float(edge['distance'])
            if tentative_g < g_score.get(nxt, float('inf')):
                prev[nxt] = node
                g_score[nxt] = tentative_g
                open_set.append({'node': nxt, 'f': tentative_g + heuristic(nxt)})

    path = reconstruct_path(prev, source, destination)
    if not path:
        out = base_route(source, destination, 'astar', (time.perf_counter() - started) * 1000)
        out['nodesVisited'] = len(closed)
        return out

    details = path_details(path, nmap, seg_map)
    return {
        'algorithm': 'astar',
        'sourceNodeId': source,
        'destinationNodeId': destination,
        'path': path,
        **details,
        'nodesVisited': len(closed) + 1,
        'reachable': True,
        'executionMs': round((time.perf_counter() - started) * 1000, 3),
        'trafficWindow': traffic_window(),
    }


def ensure_floyd() -> None:
    global _fw_dist, _fw_next
    if _fw_dist is not None and _fw_next is not None:
        return

    ids = sorted([n['id'] for n in nodes])
    inf = float('inf')

    dist: dict[int, dict[int, float]] = {i: {j: inf for j in ids} for i in ids}
    next_node: dict[int, dict[int, int | None]] = {i: {j: None for j in ids} for i in ids}

    for i in ids:
        dist[i][i] = 0.0
        next_node[i][i] = i

    for edge in edges:
        a = edge['fromNodeId']
        b = edge['toNodeId']
        w = float(edge['distanceMeters'])
        if w < dist[a][b]:
            dist[a][b] = w
            next_node[a][b] = b
        if edge['isBidirectional'] and w < dist[b][a]:
            dist[b][a] = w
            next_node[b][a] = a

    for k in ids:
        for i in ids:
            dik = dist[i][k]
            if math.isinf(dik):
                continue
            for j in ids:
                alt = dik + dist[k][j]
                if alt < dist[i][j]:
                    dist[i][j] = alt
                    next_node[i][j] = next_node[i][k]

    _fw_dist = dist
    _fw_next = next_node


def rebuild_fw_path(source: int, destination: int) -> list[int]:
    ensure_floyd()
    assert _fw_next is not None
    if _fw_next[source][destination] is None:
        return []

    path = [source]
    current = source
    guard = 0
    while current != destination and guard < 5000:
        nxt = _fw_next[current][destination]
        if nxt is None:
            return []
        current = nxt
        path.append(current)
        guard += 1

    return path if current == destination else []


def floyd_warshall(source_node_id: Any, destination_node_id: Any) -> dict[str, Any]:
    started = time.perf_counter()
    source = parse_int(source_node_id, -1)
    destination = parse_int(destination_node_id, -1)

    nmap = node_map()
    if source not in nmap or destination not in nmap:
        return base_route(source, destination, 'floyd-warshall', (time.perf_counter() - started) * 1000)

    ensure_floyd()
    assert _fw_dist is not None

    path = rebuild_fw_path(source, destination)
    if not path:
        return base_route(source, destination, 'floyd-warshall', (time.perf_counter() - started) * 1000)

    seg_map = build_segment_map()
    details = path_details(path, nmap, seg_map)

    return {
        'algorithm': 'floyd-warshall',
        'sourceNodeId': source,
        'destinationNodeId': destination,
        'path': path,
        **details,
        'distance': int(_fw_dist[source][destination]),
        'etaSeconds': details['etaSeconds'],
        'nodesVisited': len(path),
        'reachable': True,
        'executionMs': round((time.perf_counter() - started) * 1000, 3),
        'trafficWindow': traffic_window(),
        'cacheHit': True,
    }


def run_route(algorithm: str, source_node_id: Any, destination_node_id: Any, save_history: bool = True) -> dict[str, Any]:
    key = str(algorithm or 'astar').lower()
    if key == 'dijkstra':
        route = dijkstra(source_node_id, destination_node_id)
    elif key == 'floyd-warshall':
        route = floyd_warshall(source_node_id, destination_node_id)
    else:
        route = astar(source_node_id, destination_node_id)

    if save_history:
        route['routeHistoryId'] = record_history(route)
    return route


def record_history(route: dict[str, Any]) -> int:
    global next_history_id
    row = {
        'id': next_history_id,
        'algorithm': route['algorithm'],
        'sourceNodeId': route['sourceNodeId'],
        'destinationNodeId': route['destinationNodeId'],
        'distance': route['distance'],
        'etaSeconds': route['etaSeconds'],
        'executionMs': route['executionMs'],
        'nodesVisited': route['nodesVisited'],
        'payload': route,
        'createdAt': now(),
    }
    route_history.append(row)
    next_history_id += 1
    return row['id']


def choose_best(results: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    ranked = []
    for algorithm, route in results.items():
        if route.get('reachable') and isinstance(route.get('distance'), (int, float)):
            ranked.append({'algorithm': algorithm, **route})
    ranked.sort(key=lambda r: (r['distance'], r['executionMs']))
    return ranked[0] if ranked else None


def nearest_reachable_hospital(latitude: Any, longitude: Any, source_node_id: Any, algorithm: str = 'astar') -> dict[str, Any]:
    lat = float(latitude)
    lon = float(longitude)
    source = parse_int(source_node_id, 0)

    hs = hospitals()
    if source <= 0:
        point = {'latitude': lat, 'longitude': lon}
        best = sorted(hs, key=lambda h: haversine(point, h))[0] if hs else None
        return {'hospital': best, 'route': None, 'fallback': True}

    ranked = []
    for h in hs:
        route = run_route(algorithm, source, h['id'], save_history=False)
        if route.get('reachable'):
            ranked.append({'hospital': h, 'route': route})

    ranked.sort(key=lambda x: x['route']['distance'])
    if not ranked:
        return {'hospital': None, 'route': None, 'fallback': True}

    return {'hospital': ranked[0]['hospital'], 'route': ranked[0]['route'], 'fallback': False}


sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
api = FastAPI(title='IARS Python Backend')

api.add_middleware(
    CORSMiddleware,
    allow_origins=['*'] if CORS_ORIGIN == '*' else [CORS_ORIGIN],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


@api.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return JSONResponse(status_code=exc.status_code, content={'error': {'message': exc.message, 'code': exc.code}})


@api.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    message = exc.detail if isinstance(exc.detail, str) else 'Not found'
    code = 'NOT_FOUND' if exc.status_code == 404 else 'HTTP_ERROR'
    return JSONResponse(status_code=exc.status_code, content={'error': {'message': message, 'code': code}})


@api.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    print('[backend-error]', exc)
    return JSONResponse(status_code=500, content={'error': {'message': 'Unexpected error', 'code': 'INTERNAL_ERROR'}})


@sio.on('ambulance:position')
async def ambulance_position(sid: str, payload: Any):
    await sio.emit('ambulance:position', payload)


router = APIRouter(prefix=API_PREFIX)


@router.get('/health')
async def health():
    return {
        'ok': True,
        'service': 'iars-python-backend',
        'timestamp': now(),
        'graphHash': graph_hash(),
        'nodes': len(nodes),
        'edges': len(edges),
    }


@router.get('/graph/snapshot')
async def graph_snapshot():
    return {'nodes': nodes, 'edges': edges, 'hash': graph_hash(), 'lastUpdated': now()}


@router.get('/graph/hospitals')
async def graph_hospitals():
    return hospitals()


@router.get('/graph/stations')
async def graph_stations():
    return stations()


@router.post('/hospitals/nearest')
async def hospitals_nearest(payload: dict[str, Any]):
    lat = payload.get('latitude')
    lon = payload.get('longitude')
    if lat is None or lon is None:
        raise APIError(400, 'latitude and longitude are required', 'INVALID_PAYLOAD')
    return nearest_reachable_hospital(lat, lon, payload.get('sourceNodeId'), str(payload.get('algorithm') or 'astar'))


@router.post('/route/dijkstra')
async def route_dijkstra(payload: dict[str, Any]):
    return run_route('dijkstra', payload.get('sourceNodeId'), payload.get('destinationNodeId'), save_history=True)


@router.post('/route/astar')
async def route_astar(payload: dict[str, Any]):
    return run_route('astar', payload.get('sourceNodeId'), payload.get('destinationNodeId'), save_history=True)


@router.post('/route/floyd-warshall')
async def route_floyd(payload: dict[str, Any]):
    return run_route('floyd-warshall', payload.get('sourceNodeId'), payload.get('destinationNodeId'), save_history=True)


@router.post('/route/compare')
async def route_compare(payload: dict[str, Any]):
    source = payload.get('sourceNodeId')
    destination = payload.get('destinationNodeId')

    results = {
        'dijkstra': run_route('dijkstra', source, destination, save_history=False),
        'astar': run_route('astar', source, destination, save_history=False),
        'floyd-warshall': run_route('floyd-warshall', source, destination, save_history=False),
    }

    chosen = choose_best(results)
    if chosen:
        record_history(chosen)

    response = {
        'sourceNodeId': parse_int(source, 0),
        'destinationNodeId': parse_int(destination, 0),
        'results': results,
        'chosen': (
            {
                'algorithm': chosen['algorithm'],
                'distance': chosen['distance'],
                'etaSeconds': chosen['etaSeconds'],
                'executionMs': chosen['executionMs'],
                'nodesVisited': chosen['nodesVisited'],
                'reachable': True,
                'pathSummary': {'nodeCount': len(chosen['path']), 'preview': chosen['path'][:6]},
            }
            if chosen
            else None
        ),
    }

    await sio.emit('route:compare_result', response)
    return response


@router.post('/dispatch')
async def dispatch_create(payload: dict[str, Any]):
    global next_dispatch_id

    source = parse_int(payload.get('sourceNodeId'), 0)
    if source <= 0:
        raise APIError(400, 'sourceNodeId is required', 'INVALID_PAYLOAD')

    source_node = next((n for n in nodes if n['id'] == source), None)
    if not source_node:
        raise APIError(404, 'Source node not found', 'SOURCE_NODE_NOT_FOUND')

    destination = parse_int(payload.get('destinationNodeId'), 0)
    auto_selected = False

    if destination <= 0:
        nearest = nearest_reachable_hospital(source_node['latitude'], source_node['longitude'], source)
        destination = parse_int(nearest.get('hospital', {}).get('id') if nearest.get('hospital') else 0, 0)
        auto_selected = True

    if destination <= 0:
        raise APIError(409, 'No reachable hospital found', 'NO_REACHABLE_HOSPITAL')

    algorithm = str(payload.get('algorithm') or 'astar')
    route = run_route(algorithm, source, destination, save_history=True)

    if not route.get('reachable'):
        raise APIError(409, 'No reachable route found', 'NO_REACHABLE_ROUTE')

    item = {
        'id': next_dispatch_id,
        'patientName': str(payload.get('patientName') or 'Unknown Patient'),
        'sourceNodeId': source,
        'destinationNodeId': destination,
        'priority': str(payload.get('priority') or 'high'),
        'status': 'created',
        'ambulanceUnitId': None,
        'routeHistoryId': route.get('routeHistoryId'),
        'metadata': {
            **(payload.get('metadata') or {}),
            'autoSelectedHospital': auto_selected,
            'algorithm': algorithm,
            'routeExecutionMs': route.get('executionMs'),
            'routeNodesVisited': route.get('nodesVisited'),
        },
        'createdBy': None,
        'createdAt': now(),
        'updatedAt': now(),
    }

    next_dispatch_id += 1
    dispatches.append(item)
    await sio.emit('dispatch:created', item)
    return JSONResponse(status_code=201, content=item)


@router.get('/dispatch')
async def dispatch_list(status: str | None = None, limit: int = 50, offset: int = 0):
    safe_limit = max(1, int(limit))
    safe_offset = max(0, int(offset))

    rows = [d for d in dispatches if not status or d['status'] == status]
    rows.sort(key=lambda x: x['createdAt'], reverse=True)
    return rows[safe_offset : safe_offset + safe_limit]


@router.get('/dispatch/history')
async def dispatch_history(limit: int = 100, offset: int = 0):
    safe_limit = max(1, int(limit))
    safe_offset = max(0, int(offset))
    rows = sorted(route_history, key=lambda x: x['createdAt'], reverse=True)
    return rows[safe_offset : safe_offset + safe_limit]


@router.get('/dispatch/{dispatch_id}')
async def dispatch_detail(dispatch_id: int):
    item = next((d for d in dispatches if d['id'] == dispatch_id), None)
    if not item:
        raise APIError(404, 'Dispatch not found', 'DISPATCH_NOT_FOUND')
    return item


@router.patch('/dispatch/{dispatch_id}/status')
async def dispatch_status(dispatch_id: int, payload: dict[str, Any]):
    item = next((d for d in dispatches if d['id'] == dispatch_id), None)
    if not item:
        raise APIError(404, 'Dispatch not found', 'DISPATCH_NOT_FOUND')

    status = str(payload.get('status') or '').strip()
    if not status:
        raise APIError(400, 'status is required', 'INVALID_PAYLOAD')

    item['status'] = status
    item['updatedAt'] = now()

    await sio.emit('dispatch:status_updated', {'id': item['id'], 'status': item['status'], 'updatedAt': item['updatedAt']})
    return item


@router.get('/geocode/forward')
async def geocode_forward(q: str = ''):
    query = q.strip()
    if len(query) < 2:
        raise APIError(400, 'Query too short', 'INVALID_QUERY')

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f'{NOMINATIM_URL}/search',
                params={'q': query, 'format': 'jsonv2', 'limit': 10},
                headers={'User-Agent': NOMINATIM_USER_AGENT},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception:
        raise APIError(502, 'Geocode service unavailable', 'UPSTREAM_ERROR')


@router.get('/geocode/reverse')
async def geocode_reverse(lat: float | None = None, lon: float | None = None):
    if lat is None or lon is None:
        raise APIError(400, 'lat and lon are required', 'INVALID_QUERY')

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f'{NOMINATIM_URL}/reverse',
                params={'lat': lat, 'lon': lon, 'format': 'jsonv2'},
                headers={'User-Agent': NOMINATIM_USER_AGENT},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception:
        raise APIError(502, 'Geocode service unavailable', 'UPSTREAM_ERROR')


api.include_router(router)
app = socketio.ASGIApp(sio, api)


if __name__ == '__main__':
    print(f'IARS Python backend running on http://localhost:{PORT}')
    print(f'API base: http://localhost:{PORT}{API_PREFIX}')
    uvicorn.run(app, host='0.0.0.0', port=PORT, log_level='info')
