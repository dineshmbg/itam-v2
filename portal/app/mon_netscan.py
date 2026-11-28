"""Network scanner probes (run ONLY by the collector, never by the portal process or the browser).

What one address is asked, and how honestly the answer is recorded:
  - ICMP echo through an unprivileged ICMP socket where the operating system allows it; otherwise "unsupported" (never "no reply").
  - TCP connect to a short, validated port list: accepted = open, refused = closed (the host IS there), timeout = filtered (inconclusive,
    NOT closed), anything else = unknown. No UDP, no banner grabbing, no logins, no payload: a connect and an immediate close.
  - Reverse DNS through the collector's own resolver: a name, or "not resolved" - never a guess.
  - MAC only from the collector's own neighbour (ARP) table AND only for an address on a network the collector is directly attached to.
    Across a router the table holds the gateway's MAC, so a routed address gets "not available (routed)", never the gateway's MAC.
  - VLAN and wired / wireless: there is no switch or wireless-controller integration, so they are always "unknown" with that reason.

Addresses reach this module only as ipaddress objects taken from an allowlisted range; nothing is ever passed to a shell."""
import concurrent.futures as cf
import ipaddress
import os
import socket
import struct
import time

# ---------------------------------------------------------------- ports
PRESETS = {
    "none": [],
    "common": [22, 23, 53, 80, 135, 139, 443, 445, 3389, 8080, 8443, 9100],
    "management": [22, 23, 80, 443, 161, 5985, 5986, 8443],     # 161 is listed by name only; TCP 161 is rarely open (SNMP is UDP)
}
MAX_PORTS = 32
# a tentative name from the port number alone - it does NOT prove what is listening
SERVICES = {21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns", 80: "http", 110: "pop3", 135: "msrpc", 139: "netbios-ssn", 143: "imap", 161: "snmp",
            389: "ldap", 443: "https", 445: "microsoft-ds", 515: "printer", 631: "ipp", 636: "ldaps", 1433: "ms-sql", 3306: "mysql", 3389: "rdp", 5432: "postgresql",
            5900: "vnc", 5985: "winrm-http", 5986: "winrm-https", 8080: "http-alt", 8443: "https-alt", 9100: "jetdirect"}

TCP_TIMEOUT_S = 1.0
ICMP_TIMEOUT_S = 1.0
ICMP_TRIES = 2
DNS_TIMEOUT_S = 2.0
PORT_WORKERS = 8             # parallel connects to ONE host at most
HOST_WORKERS = 8             # hosts probed at the same time at most


def clean_options(b):
    """What the user may ask for -> {"icmp", "dns", "arp", "preset", "tcp_ports"}. Raises ValueError with a plain message."""
    preset = str(b.get("preset") or "common")
    if preset not in PRESETS and preset != "custom":
        raise ValueError("Choose a port preset: none, common, management or custom.")
    if preset == "custom":
        raw = b.get("tcp_ports") or []
        if isinstance(raw, str):
            raw = [p for p in raw.replace(";", ",").replace(" ", ",").split(",") if p.strip()]
        try:
            ports = sorted({int(str(p).strip()) for p in raw})
        except ValueError:
            raise ValueError("Ports must be whole numbers, separated by commas.") from None
        if not ports:
            raise ValueError("List at least one port, or choose another preset.")
        if any(not 1 <= p <= 65535 for p in ports):
            raise ValueError("Ports must be between 1 and 65535.")
        if len(ports) > MAX_PORTS:
            raise ValueError(f"At most {MAX_PORTS} ports per scan. A full port scan is not offered.")
    else:
        ports = list(PRESETS[preset])
    flag = lambda k, d: b.get(k, d) not in (False, "false", "0", 0, "", None)      # noqa: E731
    icmp, dns, arp = flag("icmp", True), flag("dns", True), flag("arp", True)
    if not icmp and not ports:
        raise ValueError("Choose ICMP, at least one TCP port, or both; otherwise nothing would be asked.")
    return {"icmp": icmp, "dns": dns, "arp": arp, "preset": preset, "tcp_ports": ports}


def service(port):
    return SERVICES.get(int(port))


# ---------------------------------------------------------------- one TCP port
REFUSED = {111, 10061}                       # ECONNREFUSED on Linux / Windows
UNREACH = {101, 113, 10051, 10065}           # network / host unreachable


def tcp(addr, port, timeout=TCP_TIMEOUT_S, connect=None):
    """-> (state, rtt_ms). One connect, closed at once."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    t0 = time.monotonic()
    try:
        code = (connect or s.connect_ex)((str(addr), int(port)))
    except socket.timeout:
        return "filtered", None
    except OSError:
        return "unknown", None
    finally:
        s.close()
    rtt = round((time.monotonic() - t0) * 1000, 1)
    if code == 0:
        return "open", rtt
    if code in REFUSED:
        return "closed", rtt
    if code in (11, 110, 10035, 10060):     # EAGAIN / ETIMEDOUT / WSAEWOULDBLOCK / WSAETIMEDOUT: nothing came back
        return "filtered", None
    return "unknown", None


# ---------------------------------------------------------------- ICMP echo (unprivileged socket; no raw socket, no capability)
def _checksum(b):
    if len(b) % 2:
        b += b"\0"
    s = sum(struct.unpack(f"!{len(b) // 2}H", b))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    return ~s & 0xFFFF


def icmp(addr, timeout=ICMP_TIMEOUT_S, tries=ICMP_TRIES):
    """-> (result, rtt_ms): 'reply', 'no_reply' or 'unsupported' (this collector may not send ICMP without privileges)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except (OSError, AttributeError):
        return "unsupported", None
    try:
        s.settimeout(timeout)
        for seq in range(1, tries + 1):
            body = struct.pack("!BBHHH", 8, 0, 0, os.getpid() & 0xFFFF, seq) + b"itam-scan"
            pkt = body[:2] + struct.pack("!H", _checksum(body)) + body[4:]
            t0 = time.monotonic()
            try:
                s.sendto(pkt, (str(addr), 0))
                while True:
                    data, _ = s.recvfrom(1024)
                    if data and data[0] == 0:                      # echo reply (the kernel strips the IP header on these sockets)
                        return "reply", round((time.monotonic() - t0) * 1000, 1)
            except socket.timeout:
                continue
            except PermissionError:
                return "unsupported", None
            except OSError:
                return "no_reply", None
        return "no_reply", None
    finally:
        s.close()


# ---------------------------------------------------------------- reverse DNS
_dns_pool = cf.ThreadPoolExecutor(max_workers=4, thread_name_prefix="scan-dns")


def reverse_dns(addr, timeout=DNS_TIMEOUT_S, lookup=socket.gethostbyaddr):
    """-> (name or None, result): 'resolved', 'not_resolved' or 'timeout'."""
    f = _dns_pool.submit(lookup, str(addr))
    try:
        name = f.result(timeout=timeout)[0]
        return (name, "resolved") if name and name != str(addr) else (None, "not_resolved")
    except cf.TimeoutError:
        return None, "timeout"
    except (OSError, UnicodeError):
        return None, "not_resolved"


# ---------------------------------------------------------------- Layer 2: the collector's own neighbour table
def on_link_networks(route_text=None):
    """Networks the collector is directly attached to (Linux /proc/net/route rows with no gateway). [] where it cannot be read."""
    try:
        text = route_text if route_text is not None else open("/proc/net/route", encoding="ascii").read()
    except OSError:
        return []
    nets = []
    for line in text.splitlines()[1:]:
        f = line.split()
        if len(f) < 8 or f[2] != "00000000" or f[1] == "00000000":
            continue
        dest = ipaddress.IPv4Address(struct.pack("<I", int(f[1], 16)))
        mask = ipaddress.IPv4Address(struct.pack("<I", int(f[7], 16)))
        try:
            nets.append(ipaddress.ip_network(f"{dest}/{mask}", strict=False))
        except ValueError:
            continue
    return nets


def neighbour_table(arp_text=None):
    """{ip: mac} for COMPLETE entries of the collector's ARP table (Linux /proc/net/arp). None where it cannot be read."""
    try:
        text = arp_text if arp_text is not None else open("/proc/net/arp", encoding="ascii").read()
    except OSError:
        return None
    out = {}
    for line in text.splitlines()[1:]:
        f = line.split()
        if len(f) >= 4 and f[2] == "0x2" and f[3] != "00:00:00:00:00:00":
            out[f[0]] = f[3].upper()
    return out


def mac_for(addr, nets, table):
    """-> (mac or None, source or reason)."""
    a = ipaddress.ip_address(str(addr))
    if table is None:
        return None, "unavailable: this collector cannot read a neighbour table"
    if not any(a in n for n in nets):
        return None, "unavailable: routed (a MAC is only visible on the collector's own network)"
    m = table.get(str(a))
    return (m, "collector ARP table") if m else (None, "not in the collector's ARP table")


# ---------------------------------------------------------------- one address
def classify(icmp_result, ports):
    """'reachable' if any probe got a valid answer (an ICMP reply, or a TCP accept OR refusal); 'no_response' if every probe that could run got
    silence; 'unknown' if nothing could run or every probe failed for local reasons."""
    states = [p["state"] for p in ports]
    if icmp_result == "reply" or any(s in ("open", "closed") for s in states):
        return "reachable"
    ran = (icmp_result in ("no_reply",)) or any(s == "filtered" for s in states)
    return "no_response" if ran else "unknown"


class RealProbe:
    """The real, low-impact probe. Built for the collector; used only for ranges an administrator allowed for ACTIVE probes."""
    simulated = False

    def __init__(self, options, tcp_fn=tcp, icmp_fn=icmp, dns_fn=reverse_dns, nets=None, table=None):
        self.o, self.tcp, self.icmp, self.dns = options, tcp_fn, icmp_fn, dns_fn
        self._nets, self._table = nets, table
        self._fixed = table is not None            # a table handed in (tests) is kept; the live one is re-read before every chunk

    def refresh_l2(self):
        if self.o.get("arp") and not self._fixed:
            self._nets = on_link_networks() if self._nets is None else self._nets
            self._table = neighbour_table()

    def probe(self, addr):
        o = self.o
        at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        ic, ic_rtt = self.icmp(addr) if o.get("icmp") else ("not_checked", None)
        ports = []
        if o.get("tcp_ports"):
            with cf.ThreadPoolExecutor(max_workers=min(PORT_WORKERS, len(o["tcp_ports"]))) as ex:
                for port, (st, rtt) in zip(o["tcp_ports"], ex.map(lambda p: self.tcp(addr, p), o["tcp_ports"])):
                    ports.append({"port": port, "proto": "tcp", "state": st, "rtt_ms": rtt})
        status = classify(ic, ports)
        name, dns_result = (self.dns(addr) if o.get("dns") and status == "reachable" else (None, "not_checked"))
        mac, mac_src = (None, "not_checked")
        if o.get("arp") and status == "reachable":
            mac, mac_src = mac_for(addr, self._nets or [], self._table)
        rtts = [r for r in [ic_rtt] + [p["rtt_ms"] for p in ports] if r is not None]
        return {"status": status, "rtt_ms": min(rtts) if rtts else None, "at": at,
                "icmp": {"result": ic, "rtt_ms": ic_rtt}, "ports": ports,
                "hostname": name, "hostname_source": "reverse DNS (collector resolver)" if name else dns_result,
                "mac": mac, "mac_source": mac_src}


class SimProbe:
    """The fictional demo network (192.0.2.0/24). Deterministic and obviously fictional; never used for a live range."""
    simulated = True
    HOSTS = {"192.0.2.2": ("demo-gw.example", "02:00:5E:00:00:02", [22, 443]), "192.0.2.11": ("demo-sw1.example", "02:00:5E:00:00:0B", [22, 23]),
             "192.0.2.12": ("demo-sw2.example", "02:00:5E:00:00:0C", [22]), "192.0.2.21": ("demo-srv1.example", "02:00:5E:00:00:15", [135, 445, 3389]),
             "192.0.2.50": (None, None, [9100])}

    def __init__(self, options):
        self.o = options

    def refresh_l2(self):
        pass

    def probe(self, addr):
        h = self.HOSTS.get(str(addr))
        o = self.o
        ports = [{"port": p, "proto": "tcp", "state": ("open" if h and p in h[2] else ("closed" if h else "filtered")), "rtt_ms": 1.0 if h else None} for p in o.get("tcp_ports", [])]
        ic = ("reply" if h else "no_reply") if o.get("icmp") else "not_checked"
        status = classify(ic, ports)
        reach = status == "reachable"
        return {"status": status, "rtt_ms": 1.0 if reach else None, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "icmp": {"result": ic, "rtt_ms": 1.0 if ic == "reply" else None},
                "ports": ports, "hostname": h[0] if reach and o.get("dns") and h[0] else None,
                "hostname_source": ("simulated DNS" if reach and h[0] else "not_resolved") if o.get("dns") and reach else "not_checked",
                "mac": h[1] if reach and o.get("arp") and h[1] else None, "mac_source": ("simulated ARP table" if reach and h[1] else "not in the collector's ARP table") if o.get("arp") and reach else "not_checked"}
