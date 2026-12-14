"""Pobiera węzły MeshCore z analizatora i zapisuje te z województwa łódzkiego do nodes.json.

Uruchamiany automatycznie przez GitHub Actions. Nie wymaga dodatkowych bibliotek.
"""
import json
import sys
import urllib.request
from datetime import datetime, timezone

API = "https://analyzer.marwoj.net/api/nodes?limit=500&offset={offset}&lastHeard=30d"
ROLES = {"repeater": "R", "room": "S", "companion": "C"}


def fetch_all():
    nodes, offset = [], 0
    for _ in range(60):  # zabezpieczenie: najwyżej 30 000 węzłów
        req = urllib.request.Request(
            API.format(offset=offset),
            headers={"User-Agent": "meshcore-lodz-site/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        batch = page.get("nodes") or []
        nodes += batch
        if not page.get("has_more") or not batch:
            break
        offset += 500
    return nodes


def inside(lon, lat, poly):
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def clean(name):
    return " ".join((name or "").replace("�", "").split())


def main():
    with open("lodzkie.json", encoding="utf-8") as f:
        poly = json.load(f)
    try:
        raw = fetch_all()
    except Exception as e:  # nie nadpisuj danych, jeśli analizator nie odpowiada
        print(f"Błąd pobierania danych: {e}", file=sys.stderr)
        sys.exit(1)
    if not raw:
        print("Analizator zwrócił pustą listę, pomijam aktualizację.", file=sys.stderr)
        sys.exit(1)

    out = []
    for n in raw:
        role = ROLES.get(n.get("role"))
        lat, lon = n.get("lat"), n.get("lon")
        if not role or not lat or not lon or not inside(lon, lat, poly):
            continue
        out.append([
            clean(n.get("name")),
            role,
            round(lat, 5),
            round(lon, 5),
            n.get("last_seen") or n.get("last_heard"),
            (n.get("first_seen") or "")[:10],
            None if role == "C" else n.get("relay_count_24h"),
            n.get("hash_size"),
            (n.get("public_key") or "")[:8],
        ])
    out.sort(key=lambda x: x[4] or "", reverse=True)

    data = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "nodes": out}
    with open("nodes.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Zapisano {len(out)} węzłów z {len(raw)} pobranych.")


if __name__ == "__main__":
    main()
