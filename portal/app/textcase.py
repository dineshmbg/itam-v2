"""The portal's one text-case rule for reports and exports, mirroring the screen (frontend/src/js/core/case.js):
Proper Case, EXCEPT Asset (CI) and serial numbers, words containing a digit (models, host names such as ROOM-3), codes written with
underscores (location codes, statuses), abbreviations (CPU, SNMP, PM, AMC, ONGC ...), roman numerals, e-mail and web addresses.
Data stays in UPPER case in the database; this only changes what a report shows."""
import re

ABBR = set("""ITAM ONGC AMC PM RMA OEM CPF CI IP IPS CPU RAM ROM SNMP SNMPV2C VM VMS UPS SFP HR CIPL ID IDS IT OK TCP UDP ICMP DNS NTP TLS SSL
WINRM WMI HDD SSD NAS SAN LAN WAN WIFI MAC OS PC PCS USB VLAN LLDP CDP ARP KPI KPIS MTTA MTTR CSV PDF XLSX XLS GB MB TB KB HP HPE IBM LG NA N/A NOC SLA
BWA GGS CTF GCS EPS WTP DSA OCB ANK ISP MPLS AD LDAP NTLM SMTP API URL TV AC PO GST QA SR SRS UID PIN OTP CC BCC AV EOL EOS POE SN CEO GM DGM AGM CGM ED WRTY CCD
I II III IV V VI VII VIII IX X XI XII""".split())

# columns that are identifiers, never re-cased: Asset (CI), serial numbers, keys, e-mail, user names, addresses, host names, location codes
KEEP_EXACT = {"asset_key", "ci_no", "ci", "username", "user_name_id", "ip_address", "mgmt_ip", "mgmt_addr", "mac", "mac_address", "hostname", "host",
              "location_code", "metric_key", "partition_name", "ref_name", "credential_ref"}


def keep_column(key):
    k = str(key or "").lower()
    return k in KEEP_EXACT or "serial" in k or "email" in k or k.endswith("_key")


def _cap(p):
    return p.upper() if p.upper() in ABBR else p[:1].upper() + p[1:].lower()


def _word(w):
    if re.search(r"\d|_|@|://", w):
        return w
    m = re.match(r"^(\W*)(.*?)(\W*)$", w)
    pre, core, post = m.groups()
    if not core:
        return w
    if core.upper() in ABBR:
        return pre + core.upper() + post
    if re.search(r"[-/]", core) and re.split(r"[-/]", core)[0].upper() in ABBR:      # a code such as ANK-NAS-BACKUP or ANK-INF
        return w
    return pre + "".join(p if p in "-/.'" else _cap(p) for p in re.split(r"([-/.'])", core)) + post


def proper(s, force=False):
    """Proper Case by the rule above. Only text that is entirely upper case is changed, unless force=True (headings and labels)."""
    if not isinstance(s, str) or not s:
        return s
    if not force and not (s == s.upper() and s != s.lower()):
        return s
    return re.sub(r"\S+", lambda m: _word(m.group(0)), s)


def cell(key, v):
    """A report cell: identifiers as stored, everything else in Proper Case."""
    return v if keep_column(key) or not isinstance(v, str) else proper(v)
