"""Hyper-V adapter: ONE fixed read-only PowerShell script (Get-VMHost, Get-VM, Get-VMSnapshot, Get-VMReplication) that prints JSON, and a strict parser.

Same rules as mon_windows.py: the script is a constant, a test refuses any changing verb, nothing here connects anywhere, and it is validated on
SYNTHETIC documents only - never yet against a real Hyper-V host. A VM's name is part of the series name, so it is checked against a strict pattern.
"""
import re

from .mon_windows import CHANGING_VERB, ParseError, _err, _num, _when  # noqa: F401 - CHANGING_VERB is re-exported for the read-only test

VM_NAME = re.compile(r"^[A-Za-z0-9 _.()-]{1,64}$")
MAX_VMS = 200
REPLICATION = {"Normal": 1.0, "Warning": 0.5, "Critical": 0.0}

SCRIPT = r"""
$ErrorActionPreference = 'Stop'
function Try-Metric([scriptblock]$Block) {
  try { & $Block } catch {
    if ($_.Exception.Message -match 'denied|unauthori[sz]ed') { @{ error = 'denied' } } else { @{ error = 'unsupported' } }
  }
}
$doc = [ordered]@{
  schema = 1
  collected_at = (Get-Date).ToUniversalTime().ToString('o')
  host = Try-Metric { $h = Get-VMHost; @{ logical_processors = [int]$h.LogicalProcessorCount; memory_total_bytes = [double]$h.MemoryCapacity } }
  vms = Try-Metric { @(Get-VM | ForEach-Object {
    $vm = $_
    @{ name = $vm.Name; state = [string]$vm.State; cpu_assigned = [int]$vm.ProcessorCount; cpu_used_pct = [double]$vm.CPUUsage
       memory_assigned_bytes = [double]$vm.MemoryAssigned; memory_demand_bytes = [double]$vm.MemoryDemand
       oldest_checkpoint = (Get-VMSnapshot -VM $vm | Sort-Object CreationTime | Select-Object -First 1 | ForEach-Object { $_.CreationTime.ToUniversalTime().ToString('o') })
       replication = (Get-VMReplication -VMName $vm.Name -ErrorAction SilentlyContinue | ForEach-Object { [string]$_.Health }) } }) }
}
$doc | ConvertTo-Json -Depth 6 -Compress
"""


def script_for(options):
    return SCRIPT


def parse(doc, now):
    """-> (facts, samples), the same shape as mon_windows.parse. A VM without checkpoints or replication simply has no such sample (absent, not zero)."""
    import json
    if isinstance(doc, (str, bytes)):
        try:
            doc = json.loads(doc)
        except ValueError:
            raise ParseError("The host did not return valid JSON") from None
    if not isinstance(doc, dict) or doc.get("schema") != 1:
        raise ParseError("Unexpected document layout")
    facts, out = {}, []
    host = doc.get("host")
    if isinstance(host, dict) and "error" not in host:
        facts["hv_logical_processors"] = str(int(_num(host.get("logical_processors"), "logical processors")))
        facts["hv_memory_total_bytes"] = str(int(_num(host.get("memory_total_bytes"), "host memory")))
    vms = doc.get("vms")
    if _err(vms) or "vms" not in doc:
        out.append(("vm_state", "", None, "state", _err(vms) or "unsupported"))
        return facts, out
    if not isinstance(vms, list) or len(vms) > MAX_VMS:
        raise ParseError("Unexpected VM list")
    facts["hv_vm_count"] = str(len(vms))
    for v in vms:
        name = str(v.get("name") or "")
        if not VM_NAME.fullmatch(name):
            raise ParseError("Unexpected VM name")
        state = str(v.get("state") or "")[:20]
        facts[f"vm_state@{name}"] = state
        running = state == "Running"
        out.append(("vm_state", name, 1.0 if running else 0.0, "state", "ok"))
        if running:
            out.append(("vm_cpu_used_pct", name, _num(v.get("cpu_used_pct"), "VM CPU"), "%", "ok"))
            assigned = _num(v.get("memory_assigned_bytes"), "VM memory assigned")
            if assigned > 0:
                out.append(("vm_memory_used_pct", name, _num(v.get("memory_demand_bytes"), "VM memory demand") / assigned * 100, "%", "ok"))
        if v.get("oldest_checkpoint"):
            out.append(("checkpoint_age", name, max(0.0, (now - _when(v["oldest_checkpoint"], "checkpoint time")).total_seconds() / 86400), "days", "ok"))
        rep = v.get("replication")
        if rep:
            if rep not in REPLICATION:
                raise ParseError("Unexpected replication health")
            out.append(("replication_health", name, REPLICATION[rep], "state", "ok"))
    return facts, out
