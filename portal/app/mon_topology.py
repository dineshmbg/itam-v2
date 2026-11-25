"""Topology map built ONLY from evidence the network reported about itself (LLDP/CDP neighbours, MAC tables, ARP) - nothing is guessed and nothing is sent.

Honesty rules:
  - a link is "confirmed" only when BOTH ends report each other; otherwise it is "one side only" (the other end may not run LLDP/CDP);
  - evidence that has not been refreshed for STALE_S is labelled "stale", never turned into "down" and never silently dropped;
  - a neighbour that matches no inventory asset is drawn as "not in the inventory" - that is a finding, not an error;
  - a MAC seen on a port that has a neighbour behind it is "via uplink", not "connected to this port": only access-port sightings are placed on a port.
Demo and live data are kept apart (the demo map shows only demo assets and the live map only real ones)."""
import datetime as dt

from . import db

STALE_S = 3600
MAX_ENDPOINTS = 500


def _stale(last_seen, now):
    return (now - last_seen).total_seconds() > STALE_S


def build(demo, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    assets = db.query("SELECT asset_id, hostname, asset_type, mgmt_addr FROM mon.asset WHERE is_demo = %s AND lifecycle = 'ACTIVE' ORDER BY hostname", [demo])
    ev = db.query("""SELECT e.asset_id, e.kind, e.local_if, e.remote, e.detail, e.last_seen FROM mon.evidence e JOIN mon.asset a USING (asset_id)
                     WHERE a.is_demo = %s AND a.lifecycle = 'ACTIVE'""", [demo])
    by_name = {a["hostname"].lower(): a for a in assets}
    by_addr = {a["mgmt_addr"]: a for a in assets if a["mgmt_addr"]}
    nodes = {a["asset_id"]: {"id": f"a{a['asset_id']}", "asset_id": a["asset_id"], "label": a["hostname"], "type": a["asset_type"], "addr": a["mgmt_addr"], "managed": True} for a in assets}
    ports_with_neighbour, raw = set(), []
    for e in ev:
        if e["kind"] not in ("lldp", "cdp") or not e["remote"]:
            continue
        other = by_name.get(e["remote"].lower().split(".")[0]) or by_name.get(e["remote"].lower())
        if other is None:        # a neighbour nobody has put in the inventory
            nid = "n:" + e["remote"].lower()
            nodes.setdefault(nid, {"id": nid, "asset_id": None, "label": e["remote"], "type": "UNKNOWN", "addr": None, "managed": False})
            b = nid
        else:
            b = other["asset_id"]
        raw.append((e["asset_id"], b, e["local_if"], e["detail"].get("port_id"), e["kind"], e["last_seen"]))
        ports_with_neighbour.add((e["asset_id"], e["local_if"]))
    links = {}
    for a, b, local_if, remote_if, kind, seen in raw:
        key = tuple(sorted((str(a), str(b))))
        L = links.setdefault(key, {"reports": {}, "kinds": set(), "last_seen": seen, "ports": []})
        L["reports"][a] = True
        L["kinds"].add(kind)
        L["last_seen"] = max(L["last_seen"], seen)
        L["ports"].append({"asset_id": a, "port": local_if, "remote_port": remote_if})
        L["ends"] = (a, b)
    out_links = []
    for L in links.values():
        a, b = L["ends"]
        both = isinstance(b, int) and a in L["reports"] and b in L["reports"]
        out_links.append({"from": nodes[a]["id"], "to": nodes[b]["id"], "via": sorted(L["kinds"]), "confirmed": both, "stale": _stale(L["last_seen"], now), "last_seen": L["last_seen"],
                          "ports": [{"on": nodes[p["asset_id"]]["label"], "port": p["port"], "remote_port": p["remote_port"]} for p in L["ports"]]})
    # endpoints: MAC -> IP via ARP, IP -> inventory via management address
    ip_of = {}
    for e in ev:
        if e["kind"] == "arp" and e["detail"].get("mac"):
            ip_of[e["detail"]["mac"]] = e["remote"]
    endpoints = []
    for e in ev:
        if e["kind"] != "mac":
            continue
        ip = ip_of.get(e["remote"])
        known = by_addr.get(ip) if ip else None
        endpoints.append({"switch": nodes[e["asset_id"]]["label"], "port": e["local_if"], "vlan": e["detail"].get("vlan"), "mac": e["remote"], "ip": ip,
                          "name": known["hostname"] if known else None, "in_inventory": bool(known),
                          "placement": "via uplink" if (e["asset_id"], e["local_if"]) in ports_with_neighbour else "access port", "stale": _stale(e["last_seen"], now)})
    endpoints.sort(key=lambda x: (x["switch"], x["port"] or "", x["mac"]))
    return {"nodes": sorted(nodes.values(), key=lambda n: (not n["managed"], n["label"])), "links": out_links, "endpoints": endpoints[:MAX_ENDPOINTS],
            "summary": {"nodes": len(nodes), "links": len(out_links), "confirmed": sum(1 for x in out_links if x["confirmed"]), "unmanaged_neighbours": sum(1 for n in nodes.values() if not n["managed"]),
                        "endpoints": len(endpoints), "endpoints_not_in_inventory": sum(1 for x in endpoints if not x["in_inventory"] and x["placement"] == "access port"), "stale_after_s": STALE_S}}
