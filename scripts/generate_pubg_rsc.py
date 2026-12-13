import ipaddress
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

# 1. All Tencent / Proxima Beta / Level Infinite ASNs
TENCENT_ASNS = {
    "132203": "Tencent Cloud Global (Lobby, GVoice, Match)",
    "45090": "Tencent Core Infrastructure",
    "132591": "Tencent Cloud Computing",
    "133478": "Tencent Cloud Network",
    "139341": "Tencent Edge / ACE Acceleration",
    "137876": "Tencent Cloud Overseas Nodes",
}

# 2. Core PUBG Mobile, Broker, GCloud & Anti-Cheat Domains
PUBG_DOMAINS = [
    "igamecj.com",
    "lobby.igamecj.com",
    "mgl.lobby.igamecj.com",
    "proximabeta.com",
    "ngame.proximabeta.com",
    "ngs.proximabeta.com",
    "gpubgm.com",
    "amsoveasea.com",
    "napubgm.broker.amsoveasea.com",
    "eupubgm.broker.amsoveasea.com",
    "mepubgm.broker.amsoveasea.com",
    "gcloudcs.com",
    "gcloudsdk.com",
    "tencentgcloud.com",
    "anticheatexpert.com",
    "intlgame.com",
    "pubgmobile.com",
]

# 3. Target Match Server Cloud Regions (Middle East & Europe)
AWS_TARGET_REGIONS = {
    "me-south-1": "AWS-Bahrain",
    "me-central-1": "AWS-UAE",
    "eu-central-1": "AWS-Frankfurt",
}

GCP_TARGET_REGIONS = {
    "me-central1": "GCP-Doha",
    "me-central2": "GCP-Dammam",
    "europe-west3": "GCP-Frankfurt",
}


def fetch_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "HashTik-PUBG-NetOps/2.1 (+https://github.com)",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def get_asn_prefixes(asn: str) -> list[ipaddress.IPv4Network]:
    # Primary: Official RIPEstat BGP Routing Data
    ripe_url = f"https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS{asn}"
    try:
        data = json.loads(fetch_text(ripe_url))
        prefixes = data.get("data", {}).get("prefixes", [])
        nets = []
        for item in prefixes:
            pfx = item.get("prefix", "")
            if pfx and ":" not in pfx:
                try:
                    nets.append(ipaddress.IPv4Network(pfx, strict=False))
                except ValueError:
                    continue
        if nets:
            return list(ipaddress.collapse_addresses(nets))
    except Exception as e:
        print(f"[WARN] RIPEstat failed for AS{asn}: {e}", file=sys.stderr)

    # Fallbacks: ipverse & ipinfo
    fallback_urls = [
        f"https://raw.githubusercontent.com/ipverse/asn-ip/master/as/{asn}/ipv4-aggregated.txt",
        f"https://asn.ipinfo.app/api/text/list/AS{asn}",
    ]
    for url in fallback_urls:
        try:
            raw = fetch_text(url)
            nets = []
            for line in raw.splitlines():
                line = line.strip()
                if not line or line.startswith("#") or ":" in line:
                    continue
                try:
                    nets.append(ipaddress.IPv4Network(line, strict=False))
                except ValueError:
                    continue
            if nets:
                return list(ipaddress.collapse_addresses(nets))
        except Exception as e:
            print(f"[WARN] Fallback failed {url}: {e}", file=sys.stderr)

    return []


def get_aws_game_regions() -> dict[str, list[ipaddress.IPv4Network]]:
    url = "https://ip-ranges.amazonaws.com/ip-ranges.json"
    grouped: dict[str, list[ipaddress.IPv4Network]] = {label: [] for label in AWS_TARGET_REGIONS.values()}
    try:
        data = json.loads(fetch_text(url))
        for item in data.get("prefixes", []):
            region = item.get("region")
            service = item.get("service")
            cidr = item.get("ip_prefix")
            # Strictly EC2 compute instances (excludes S3, CloudFront, Route53 downloads)
            if region in AWS_TARGET_REGIONS and service == "EC2" and cidr:
                try:
                    grouped[AWS_TARGET_REGIONS[region]].append(ipaddress.IPv4Network(cidr, strict=False))
                except ValueError:
                    continue
        return {k: list(ipaddress.collapse_addresses(v)) for k, v in grouped.items()}
    except Exception as e:
        print(f"[WARN] Failed to fetch official AWS ip-ranges.json: {e}", file=sys.stderr)
        return {}


def get_gcp_game_regions() -> dict[str, list[ipaddress.IPv4Network]]:
    url = "https://www.gstatic.com/ipranges/cloud.json"
    grouped: dict[str, list[ipaddress.IPv4Network]] = {label: [] for label in GCP_TARGET_REGIONS.values()}
    try:
        data = json.loads(fetch_text(url))
        for item in data.get("prefixes", []):
            scope = item.get("scope")
            cidr = item.get("ipv4Prefix")
            if scope in GCP_TARGET_REGIONS and cidr:
                try:
                    grouped[GCP_TARGET_REGIONS[scope]].append(ipaddress.IPv4Network(cidr, strict=False))
                except ValueError:
                    continue
        return {k: list(ipaddress.collapse_addresses(v)) for k, v in grouped.items()}
    except Exception as e:
        print(f"[WARN] Failed to fetch official GCP cloud.json: {e}", file=sys.stderr)
        return {}


def main() -> None:
    all_tencent_nets: list[ipaddress.IPv4Network] = []
    asn_report: list[str] = []

    for asn, desc in TENCENT_ASNS.items():
        nets = get_asn_prefixes(asn)
        print(f"AS{asn} ({desc}): {len(nets)} prefixes")
        asn_report.append(f"# - AS{asn}: {len(nets)} prefixes ({desc})")
        all_tencent_nets.extend(nets)

    collapsed_tencent = list(ipaddress.collapse_addresses(all_tencent_nets))
    print(f"Total collapsed Tencent IPv4 prefixes: {len(collapsed_tencent)}")

    # Integrity guard: abort if BGP fetch failed to avoid corrupting live routers
    if len(collapsed_tencent) < 120:
        print("[ERROR] Insufficient Tencent prefixes fetched. Aborting build.", file=sys.stderr)
        sys.exit(1)

    aws_regions = get_aws_game_regions()
    gcp_regions = get_gcp_game_regions()
    cloud_regions = {**aws_regions, **gcp_regions}

    total_cloud_cidrs = sum(len(v) for v in cloud_regions.values())
    print(f"Total official AWS+GCP match region prefixes: {total_cloud_cidrs}")

    if total_cloud_cidrs < 20:
        print("[ERROR] Insufficient AWS/GCP cloud prefixes fetched. Aborting build.", file=sys.stderr)
        sys.exit(1)

    yemen_tz = timezone(timedelta(hours=3))
    now_str = datetime.now(yemen_tz).strftime("%Y-%m-%d %H:%M:%S UTC+3")

    lines = [
        "# ============================================================================",
        "# HashTik - PUBG Mobile Complete Address-List for MikroTik (RouterOS v6 & v7)",
        f"# Last Updated : {now_str}",
        f"# Core Ranges  : {len(collapsed_tencent)} collapsed Tencent IPv4 CIDRs + {len(PUBG_DOMAINS)} Domains",
        f"# Match Clouds : {total_cloud_cidrs} official AWS (EC2) & GCP regional CIDRs",
        *asn_report,
        "# ============================================================================",
        "",
        ':log info "HashTik-PUBG: Starting atomic address-list sync...";',
        "",
        "# 1. PUBG Mobile Core, Broker, GCloud & Anti-Cheat Domains",
    ]

    for domain in PUBG_DOMAINS:
        lines.append(
            f':do {{ /ip firewall address-list add list=PUBG-GAME address="{domain}" comment="HashTik-PUBG-NEW"; }} on-error={{}};'
        )

    lines.extend(
        [
            "",
            "# Enable wildcard subdomain matching automatically on RouterOS v7+ (safe on v6)",
            ':if ([:tonum [:pick [/system resource get version] 0 1]] >= 7) do={ :local subCmd [:parse "/ip firewall address-list set [find comment=\\"HashTik-PUBG-NEW\\" address~\\"[a-z]\\"] match-subdomain=yes;"]; $subCmd; };',
            "",
            "# 2. Tencent Core ASNs (Lobby, Login, GVoice Mic, Matchmaking)",
        ]
    )

    for net in collapsed_tencent:
        lines.append(
            f':do {{ /ip firewall address-list add list=PUBG-GAME address={net} comment="HashTik-PUBG-NEW"; }} on-error={{}};'
        )

    lines.append("")
    lines.append("# 3. Official AWS & GCP Match Server Regions (Middle East & Europe)")
    for region_label, nets in cloud_regions.items():
        for net in nets:
            lines.append(
                f':do {{ /ip firewall address-list add list=GAME-CLOUD-REGIONS address={net} comment="HashTik-CLOUD-NEW:{region_label}"; }} on-error={{}};'
            )

    lines.extend(
        [
            "",
            "# 4. Atomic Swap (Zero downtime; preserves dynamically harvested match IPs)",
            ':local newPubgCount [:len [/ip firewall address-list find comment="HashTik-PUBG-NEW"]];',
            ':local newCloudCount [:len [/ip firewall address-list find comment~"^HashTik-CLOUD-NEW:"]];',
            ':if (($newPubgCount > 120) && ($newCloudCount > 20)) do={ /ip firewall address-list remove [find comment="HashTik-PUBG"]; /ip firewall address-list set [find comment="HashTik-PUBG-NEW"] comment="HashTik-PUBG"; /ip firewall address-list remove [find comment~"^HashTik-CLOUD:"]; :foreach i in=[/ip firewall address-list find comment~"^HashTik-CLOUD-NEW:"] do={ :local oldC [/ip firewall address-list get $i comment]; :local reg [:pick $oldC 18 [:len $oldC]]; /ip firewall address-list set $i comment=("HashTik-CLOUD:" . $reg); }; :log info ("HashTik-PUBG: Sync complete (" . $newPubgCount . " PUBG + " . $newCloudCount . " Cloud entries)."); } else={ /ip firewall address-list remove [find comment="HashTik-PUBG-NEW"]; /ip firewall address-list remove [find comment~"^HashTik-CLOUD-NEW:"]; :log warning "HashTik-PUBG: Sync aborted (incomplete download), kept active lists intact."; };',
            "",
        ]
    )

    with open("pubg-mobile.rsc", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
