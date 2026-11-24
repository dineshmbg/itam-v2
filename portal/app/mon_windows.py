"""Windows Server adapter: ONE fixed, read-only PowerShell script that prints a JSON document, and a strict parser for that document.

The script is a constant (plus a validated list of service names) - nothing a person types is ever pasted into a command. It only reads
(Get-CimInstance / Test-Path); a test refuses any changing verb. Nothing here connects anywhere: how the script reaches a host is the transport's job
(mon_transport.py). Status today: parsed and tested on SYNTHETIC documents only - not yet validated against a real host.
"""
import datetime as dt
import json
import math
import re

SERVICE_RE = re.compile(r"^[A-Za-z0-9_.$-]{1,64}$")
MAX_SERVICES = 25
MAX_DISKS = 30

SCRIPT = r"""
$ErrorActionPreference = 'Stop'
function Try-Metric([scriptblock]$Block) {
  try { & $Block } catch {
    if ($_.Exception.Message -match 'denied|unauthori[sz]ed') { @{ error = 'denied' } } else { @{ error = 'unsupported' } }
  }
}
$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$wanted = @($ServiceNames)
$doc = [ordered]@{
  schema = 1
  collected_at = (Get-Date).ToUniversalTime().ToString('o')
  os = @{ caption = $os.Caption; version = $os.Version; last_boot = $os.LastBootUpTime.ToUniversalTime().ToString('o') }
  cpu = Try-Metric { @{ load_pct = [double](Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average; logical = [int]$cs.NumberOfLogicalProcessors } }
  memory = Try-Metric { @{ total_bytes = [double]$os.TotalVisibleMemorySize * 1024; free_bytes = [double]$os.FreePhysicalMemory * 1024 } }
  disks = Try-Metric { @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object { @{ mount = $_.DeviceID; size_bytes = [double]$_.Size; free_bytes = [double]$_.FreeSpace } }) }
  disk_latency_ms = Try-Metric { [double]((Get-CimInstance Win32_PerfFormattedData_PerfDisk_PhysicalDisk -Filter "Name='_Total'").AvgDisksecPerTransfer) * 1000 }
  services = Try-Metric { @(Get-CimInstance Win32_Service | Where-Object { $wanted -contains $_.Name } | ForEach-Object { @{ name = $_.Name; state = $_.State } }) }
  pending_reboot = Try-Metric { [bool]((Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending') -or (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired')) }
}
$doc | ConvertTo-Json -Depth 6 -Compress
"""
CHANGING_VERB = re.compile(r"\b(Set|New|Remove|Stop|Start|Restart|Invoke|Enable|Disable|Add|Clear|Rename|Move|Copy|Out|Import|Export|Register|Unregister|Install|Uninstall|Update|Write)-[A-Za-z]+")


class ParseError(ValueError):
    pass


def script_for(options):
    """The script with the chosen service names filled in. Names are checked against a strict pattern, so nothing can break out of the quotes."""
    names = (options or {}).get("services") or []
    if not isinstance(names, list) or len(names) > MAX_SERVICES or not all(isinstance(n, str) and SERVICE_RE.fullmatch(n) for n in names):
        raise ParseError("Service names may only contain letters, digits and . _ $ - (at most %d of them)." % MAX_SERVICES)
    return "$ServiceNames = @(" + ",".join("'" + n + "'" for n in names) + ")\n" + SCRIPT


def os_support(caption):
    """Not a lifecycle database. Flags only what is certain; everything else says it has not been assessed."""
    c = (caption or "").lower()
    if "2012" in c:
        return "Past standard support - check extended-security-update cover with Microsoft"
    return "Not assessed - check Microsoft's lifecycle page"


def _num(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ParseError(f"{what} is not a number")
    return float(v)


def _when(s, what):
    try:
        d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        raise ParseError(f"{what} is not a time") from None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _err(block):
    """A metric the host could not give: {"error": "denied" | "unsupported"} -> quality, never a zero."""
    if isinstance(block, dict) and "error" in block:
        return "denied" if block["error"] == "denied" else "unsupported"
    return None


def parse(doc, now):
    """JSON text or dict -> (facts, samples). facts: {key: text}. samples: [(metric, instance, value or None, unit, quality)].
    A metric the host refused or does not have is kept with quality denied/unsupported and NO value, so it can never read as 0 or healthy."""
    if isinstance(doc, (str, bytes)):
        try:
            doc = json.loads(doc)
        except ValueError:
            raise ParseError("The host did not return valid JSON") from None
    if not isinstance(doc, dict) or doc.get("schema") != 1 or not isinstance(doc.get("os"), dict):
        raise ParseError("Unexpected document layout")
    os_, facts, out = doc["os"], {}, []
    facts["os_name"] = str(os_.get("caption") or "")[:120]
    facts["os_version"] = str(os_.get("version") or "")[:40]
    facts["os_support"] = os_support(facts["os_name"])
    boot = _when(os_.get("last_boot"), "last boot")
    out.append(("uptime", "", max(0.0, (now - boot).total_seconds()), "seconds", "ok"))
    # difference between the host's clock and the collector's, INCLUDING network delay - a coarse check, not an NTP measurement
    out.append(("time_offset", "", (now - _when(doc.get("collected_at"), "collected_at")).total_seconds() * 1000, "ms", "ok"))

    def single(key, metric, unit, pick):
        b = doc.get(key)
        q = _err(b) if key in doc else "unsupported"
        if q:
            out.append((metric, "", None, unit, q))
        else:
            out.append((metric, "", pick(b), unit, "ok"))
    single("cpu", "cpu_utilisation", "%", lambda b: _num(b.get("load_pct"), "cpu load"))
    if isinstance(doc.get("cpu"), dict) and "logical" in doc["cpu"]:
        facts["cpu_logical"] = str(int(_num(doc["cpu"]["logical"], "logical CPUs")))
    single("memory", "memory_used", "bytes", lambda b: _num(b.get("total_bytes"), "memory total") - _num(b.get("free_bytes"), "memory free"))
    if isinstance(doc.get("memory"), dict) and "total_bytes" in doc["memory"]:
        facts["memory_total_bytes"] = str(int(_num(doc["memory"]["total_bytes"], "memory total")))
    single("disk_latency_ms", "disk_latency", "ms", lambda b: _num(b, "disk latency"))
    single("pending_reboot", "pending_reboot", "bool", lambda b: 1.0 if b is True else 0.0 if b is False else (_ for _ in ()).throw(ParseError("pending_reboot is not true/false")))
    disks = doc.get("disks")
    if _err(disks) or "disks" not in doc:
        out.append(("disk_free", "", None, "bytes", _err(disks) or "unsupported"))
    else:
        if not isinstance(disks, list) or len(disks) > MAX_DISKS:
            raise ParseError("Unexpected disk list")
        for d in disks:
            m = str(d.get("mount") or "")
            if not re.fullmatch(r"[A-Za-z]:|[A-Za-z0-9_./\\-]{1,40}", m):
                raise ParseError("Unexpected volume name")
            out.append(("disk_free", m, _num(d.get("free_bytes"), "disk free"), "bytes", "ok"))
            facts[f"disk_size_bytes@{m}"] = str(int(_num(d.get("size_bytes"), "disk size")))
    svc = doc.get("services")
    if _err(svc) or "services" not in doc:
        out.append(("service_state", "", None, "state", _err(svc) or "unsupported"))
    else:
        if not isinstance(svc, list) or len(svc) > MAX_SERVICES:
            raise ParseError("Unexpected service list")
        for s in svc:
            name = str(s.get("name") or "")
            if not SERVICE_RE.fullmatch(name):
                raise ParseError("Unexpected service name")
            out.append(("service_state", name, 1.0 if s.get("state") == "Running" else 0.0, "state", "ok"))
    return facts, out
