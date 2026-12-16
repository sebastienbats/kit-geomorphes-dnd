// web/src/api.ts
// Helpers fetch + rotEdges (miroir JS des rotations Python du kit géomorphes)
// CORRECTIF v1.1 : rotEdges ne mute JAMAIS le tableau d'entrée (clonage profond)
//                  pour éviter la corruption du catalogue lors des clics sur tuiles r1/r2/r3

/**
 * GET JSON avec vérification HTTP.
 * Lève une erreur si la réponse n'est pas 2xx.
 */
export const j = (p: string) =>
  fetch(p).then((r) => {
    if (!r.ok) throw new Error(p);
    return r.json();
  });

/**
 * POST JSON avec body optionnel.
 */
export const post = (p: string, b?: any) =>
  fetch(p, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(b || {}),
  }).then((r) => r.json());

/**
 * Helper pour construire les URLs d'images (pas de transformation).
 */
export const img = (p: string) => p;

/**
 * Rotation horaire k×90° d'un tuple d'arêtes (H, D, B, G).
 *
 * Règle Python (generateur_geomorphes.py) :
 *   (H, D, B, G) → (G, H, D, B)   [1 rotation de 90°]
 *
 * Chaque arête est un tuple [terrain, traversée] où traversée peut être null.
 *
 * CORRECTIF v1.1 :
 *   - Clonage profond du tableau d'entrée (ne mute JAMAIS le catalogue)
 *   - Gestion des k négatifs via ((k % 4) + 4) % 4
 *   - Retourne toujours un NOUVEAU tableau
 *
 * Exemples :
 *   rotEdges([h,d,b,g], 0) → [h,d,b,g]
 *   rotEdges([h,d,b,g], 1) → [g,h,d,b]
 *   rotEdges([h,d,b,g], 2) → [b,g,h,d]
 *   rotEdges([h,d,b,g], 3) → [d,b,g,h]
 *   rotEdges([h,d,b,g], 4) → [h,d,b,g]  (cycle complet)
 *   rotEdges([h,d,b,g], -1) → [d,b,g,h] (rotation anti-horaire = 3 horaires)
 */
export function rotEdges(e: any[], k: number): any[] {
  // 1. Clonage profond : chaque arête [terrain, traversée] est dupliquée
  //    pour éviter toute mutation du catalogue original
  let cur: any[] = e.map((a) => (Array.isArray(a) ? [...a] : a));

  // 2. Normalisation de k (gère les valeurs négatives et > 3)
  const n = ((k % 4) + 4) % 4;

  // 3. Application de n rotations (H,D,B,G) → (G,H,D,B)
  for (let i = 0; i < n; i++) {
    const [H, D, B, G] = cur;
    cur = [G, H, D, B];
  }

  return cur;
}

/**
 * Utilitaire : formate une arête [terrain, traversée] en chaîne lisible.
 * Exemples :
 *   formatEdge(["PL", "r"]) → "PL:r"
 *   formatEdge(["DN", null]) → "DN"
 *   formatEdge(["EA", "v"]) → "EA:v"
 */
export function formatEdge(edge: any): string {
  if (!Array.isArray(edge) || edge.length < 1) return "?";
  const [terr, trav] = edge;
  return `${terr ?? "?"}${trav ? ":" + trav : ""}`;
}

/**
 * Utilitaire : formate les 4 arêtes d'une tuile en chaîne "H | D | B | G".
 */
export function formatEdges(edges: any[]): string {
  if (!Array.isArray(edges) || edges.length !== 4) return "—";
  return edges.map(formatEdge).join(" | ");
}
