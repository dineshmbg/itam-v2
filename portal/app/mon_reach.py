"""Reachability adapter ("icmp_tcp"): can the collector get an answer from an asset - an ICMP echo and/or a TCP connect to chosen ports.
Nothing here opens a socket; how the question reaches the host is the transport's job (mon_transport: a simulator for demo assets, and a real
reader that is NOT implemented until it is validated on a named host).

Honesty rules (the same as the scanner): silence is "no response", never "down" - a firewall can drop echoes. A refused TCP connect ("closed") PROVES the host
is there. A check that was not asked for is absent, never zero.
Document:  {"schema":1, "collected_at": iso, "icmp": {"state":"responded"|"no_response", "rtt_ms":n} | {"error":"unsupported"},
            "tcp": [{"port":5986, "state":"open"|"closed"|"no_response", "rtt_ms":n}]}"""
import json

MAX_PORTS = 10
TCP_STATES = ("open", "closed", "no_response")


class ParseError(Exception):
    pass


def clean_options(b):
    """What the user may set: {"icmp": bool, "tcp_ports": [1..65535, at most 10]}. Raises ValueError with a plain message."""
    raw = b.get("tcp_ports") or []
    if isinstance(raw, str):
        raw = [p for p in raw.replace(";", ",").replace(" ", ",").split(",") if p]
    try:
        ports = sorted({int(p) for p in raw})
    except (TypeError, ValueError):
        raise ValueError("TCP ports must be whole numbers, e.g. 22, 443.") from None
    if any(p < 1 or p > 65535 for p in ports):
        raise ValueError("TCP ports must be between 1 and 65535.")
    if len(ports) > MAX_PORTS:
        raise ValueError(f"At most {MAX_PORTS} TCP ports per asset.")
    icmp = b.get("icmp", True) not in (False, "false", "0", 0, "")
    if not icmp and not ports:
        raise ValueError("Choose ICMP, at least one TCP port, or both.")
    return {"icmp": icmp, "tcp_ports": ports}


def script_for(options):
    """The 'script' handed to the transport: just the normalised checks to make (no code is ever sent anywhere)."""
    o = options or {}
    return json.dumps({"icmp": o.get("icmp", True), "tcp_ports": clean_options({"icmp": o.get("icmp", True), "tcp_ports": o.get("tcp_ports", [])})["tcp_ports"]})


def _rtt(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or v > 600000:
        raise ParseError("Unexpected round-trip time")
    return float(v)


def parse(doc, now):
    """-> (facts, samples). samples: (metric, instance, value|None, unit, quality). reachability: 1 = something answered, 0 = nothing answered (NOT 'down')."""
    if isinstance(doc, (str, bytes)):
        try:
            doc = json.loads(doc)
        except ValueError:
            raise ParseError("The reply was not valid JSON") from None
    if not isinstance(doc, dict) or doc.get("schema") != 1:
        raise ParseError("Unexpected document layout")
    facts, out, answered, asked, rtts = {}, [], False, False, []
    icmp = doc.get("icmp")
    if isinstance(icmp, dict) and icmp.get("state") in ("responded", "no_response"):
        asked = True
        facts["icmp"] = icmp["state"]
        if icmp["state"] == "responded":
            answered = True
            rtts.append(_rtt(icmp.get("rtt_ms")))
    elif icmp is not None and not (isinstance(icmp, dict) and icmp.get("error")):
        raise ParseError("Unexpected ICMP result")
    tcp = doc.get("tcp") or []
    if not isinstance(tcp, list) or len(tcp) > MAX_PORTS:
        raise ParseError("Unexpected TCP list")
    for p in tcp:
        port, st = p.get("port") if isinstance(p, dict) else None, p.get("state") if isinstance(p, dict) else None
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535 or st not in TCP_STATES:
            raise ParseError("Unexpected TCP result")
        asked = True
        facts[f"tcp_{port}"] = st
        out.append(("tcp_port", str(port), 1.0 if st == "open" else 0.0, "state", "ok"))
        if st != "no_response":
            answered = True       # even a refusal came from the host itself
            rtts.append(_rtt(p.get("rtt_ms")))
    if not asked:
        out.append(("reachability", "", None, "state", "unsupported"))
    else:
        out.append(("reachability", "", 1.0 if answered else 0.0, "state", "ok"))
        if rtts:
            out.append(("reach_rtt", "", min(rtts), "ms", "ok"))
    return facts, out
