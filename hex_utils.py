#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UTILITAIRES HEXAGONAUX (v1.0)
Primitives pour grille hexagonale flat-top odd-q.
Utilisé par : politique, voyages, rencontres, dynamique, quêtes, exports.

Fonctions :
  - distances, voisins, chemins (A*)
  - Voronoï hexagonal (frontières de royaumes)
  - Conversion hex↔carré (pour exports rétrocompatibles)
  - Barycentres, bounding boxes
"""
import math
import heapq
from collections import defaultdict

# ---------------------------------------------------------------------------
# 1) Topologie hexagonale flat-top odd-q
# ---------------------------------------------------------------------------
EDGE_OFFSETS = {
    0: [(0, -1), (1, -1), (1, 0), (0, 1), (-1, 0), (-1, -1)],
    1: [(0, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)],
}

DIRECTIONS = ["N", "NE", "SE", "S", "SW", "NW"]

def get_neighbors(x, y, w, h):
    """Retourne les 6 voisins valides dans la grille w×h."""
    offsets = EDGE_OFFSETS[x % 2]
    out = []
    for dx, dy in offsets:
        nx, ny = x + dx, y + dy
        if 0 <= nx < w and 0 <= ny < h:
            out.append((nx, ny))
    return out

def get_edge_index(x, y, nx, ny):
    """Retourne l'index de l'arête (0-5) entre (x,y) et (nx,ny), ou -1."""
    dx, dy = nx - x, ny - y
    for i, (ox, oy) in enumerate(EDGE_OFFSETS[x % 2]):
        if ox == dx and oy == dy:
            return i
    return -1

def get_opposite_edge(edge_idx):
    return (edge_idx + 3) % 6

# ---------------------------------------------------------------------------
# 2) Distances hexagonales
# ---------------------------------------------------------------------------
def hex_to_cube(x, y):
    """Conversion odd-q → cube coordinates."""
    q = x
    r = y - (x - (x & 1)) // 2
    s = -q - r
    return q, r, s

def cube_to_hex(q, r):
    """Conversion cube → odd-q."""
    x = q
    y = r + (q - (q & 1)) // 2
    return x, y

def hex_distance(x1, y1, x2, y2):
    """Distance hexagonale (nombre de sauts)."""
    q1, r1, s1 = hex_to_cube(x1, y1)
    q2, r2, s2 = hex_to_cube(x2, y2)
    return max(abs(q1 - q2), abs(r1 - r2), abs(s1 - s2))

def hex_distance_euclidean(x1, y1, x2, y2, cell_size=1.0):
    """Distance euclidienne approximative en pixels/unités."""
    cx1 = x1 * 1.5 * cell_size
    cy1 = y1 * math.sqrt(3) * cell_size + (math.sqrt(3) * cell_size / 2 if x1 % 2 else 0)
    cx2 = x2 * 1.5 * cell_size
    cy2 = y2 * math.sqrt(3) * cell_size + (math.sqrt(3) * cell_size / 2 if x2 % 2 else 0)
    return math.sqrt((cx1 - cx2) ** 2 + (cy1 - cy2) ** 2)

# ---------------------------------------------------------------------------
# 3) Pathfinding A* sur grille hex
# ---------------------------------------------------------------------------
def hex_pathfind(start, end, w, h, passable=None):
    """
    A* sur grille hexagonale.
    start, end : (x, y)
    passable : fonction (x, y) -> bool (par défaut : tout est passable)
    Retourne : liste de (x, y) ou None si pas de chemin.
    """
    if passable is None:
        passable = lambda x, y: True
    
    if not passable(*start) or not passable(*end):
        return None
    
    open_set = [(0, start)]
    came_from = {}
    g_score = {start: 0}
    
    while open_set:
        _, current = heapq.heappop(open_set)
        
        if current == end:
            # Reconstruire le chemin
            path = [current]
            while current in came_from:
                current = came_from[current]
                path.append(current)
            return list(reversed(path))
        
        for nx, ny in get_neighbors(current[0], current[1], w, h):
            if not passable(nx, ny):
                continue
            tentative_g = g_score[current] + 1
            neighbor = (nx, ny)
            if tentative_g < g_score.get(neighbor, float('inf')):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                f_score = tentative_g + hex_distance(nx, ny, end[0], end[1])
                heapq.heappush(open_set, (f_score, neighbor))
    
    return None

# ---------------------------------------------------------------------------
# 4) Voronoï hexagonal (frontières de royaumes)
# ---------------------------------------------------------------------------
def hex_voronoi(seeds, w, h, passable=None):
    """
    Calcule les régions de Voronoï sur grille hexagonale.
    seeds : liste de (x, y, region_id)
    Retourne : grille 2D de region_id (ou -1 si non attribué)
    """
    if passable is None:
        passable = lambda x, y: True
    
    grid = [[-1] * w for _ in range(h)]
    queue = []
    
    # Initialiser avec les seeds
    for x, y, rid in seeds:
        if 0 <= x < w and 0 <= y < h and passable(x, y):
            grid[y][x] = rid
            queue.append((x, y))
    
    # BFS multi-source
    head = 0
    while head < len(queue):
        x, y = queue[head]
        head += 1
        rid = grid[y][x]
        
        for nx, ny in get_neighbors(x, y, w, h):
            if grid[ny][nx] == -1 and passable(nx, ny):
                grid[ny][nx] = rid
                queue.append((nx, ny))
    
    return grid

def get_borders(voronoi_grid, w, h):
    """
    Retourne les arêtes frontières entre régions différentes.
    Format : liste de ((x1,y1), (x2,y2), edge_idx)
    """
    borders = []
    for y in range(h):
        for x in range(w):
            rid = voronoi_grid[y][x]
            if rid == -1:
                continue
            for edge_idx in range(6):
                offsets = EDGE_OFFSETS[x % 2]
                dx, dy = offsets[edge_idx]
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    nrid = voronoi_grid[ny][nx]
                    if nrid != rid and nrid != -1:
                        borders.append(((x, y), (nx, ny), edge_idx))
    return borders

# ---------------------------------------------------------------------------
# 5) Conversion hex↔carré (pour exports rétrocompatibles)
# ---------------------------------------------------------------------------
def hex_to_square_coords(x, y, cell_size=72):
    """Convertit coords hex odd-q en pixels (pour rendu carré)."""
    px = x * 1.5 * cell_size
    py = y * math.sqrt(3) * cell_size + (math.sqrt(3) * cell_size / 2 if x % 2 else 0)
    return px, py

def square_to_hex_coords(px, py, cell_size=72):
    """Convertit pixels en coords hex odd-q (approximation)."""
    x = round(px / (1.5 * cell_size))
    y = round((py - (math.sqrt(3) * cell_size / 2 if x % 2 else 0)) / (math.sqrt(3) * cell_size))
    return x, y

# ---------------------------------------------------------------------------
# 6) Barycentres et bounding boxes
# ---------------------------------------------------------------------------
def hex_center(x, y, cell_size=72, margin=12):
    """Centre pixel d'un hexagone."""
    cx = margin + cell_size // 2 + x * 1.5 * cell_size
    cy = margin + (math.sqrt(3) * cell_size) / 2 + y * math.sqrt(3) * cell_size
    if x % 2:
        cy += math.sqrt(3) * cell_size / 2
    return cx, cy

def hex_bounding_box(w, h, cell_size=72, margin=12):
    """Dimensions totales de la grille en pixels."""
    img_w = int(margin * 2 + cell_size // 2 * (1.5 * w + 0.5))
    img_h = int(margin * 2 + math.sqrt(3) * cell_size // 2 * (h + 0.5))
    return img_w, img_h
