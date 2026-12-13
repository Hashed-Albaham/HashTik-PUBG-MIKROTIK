from __future__ import annotations

import ipaddress
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

# International Tencent ASNs only (excludes Mainland China domestic AS45090/AS132591/AS133478 bloat)
TENCENT_ASNS: dict[str, str] = {
    "132203": "Tencent Cloud Global (Lobby, GVoice, Match)",
    "139341": "Tencent Edge / ACE Anti-Cheat",
    "137876": "Tencent Cloud Overseas Nodes",
}

# Core gameplay, lobby, voice, anti-cheat, and store domains
PUBG_GAME_DOMAINS: list[str] = [
    "igamecj.com",
    "lobby.igamecj.com",
    "mgl.lobby.igamecj.com",
    "me.lobby.igamecj.com",
    "eu.lobby.igamecj.com",
    "na.lobby.igamecj.com",
    "sa.lobby.igamecj.com",
    "krjp.lobby.igamecj.com",
    "proximabeta.com",
    "ngame.proximabeta.com",
    "ngs.proximabeta.com",
    "gpubgm.com",
    "amsoveasea.com",
    "napubgm.broker.amsoveasea.com",
    "eupubgm.broker.amsoveasea.com",
    "mepubgm.broker.amsoveasea.com",
    "sapubgm.broker.amsoveasea.com",
    "gcloudcs.com",
    "gcloudsdk.com",
    "tencentgcloud.com",
    "gvoice.qq.com",
    "gamesafe.qq.com",
    "anticheatexpert.com",
    "mtp.anticheatexpert.com",
    "intlgame.com",
    "pubgmobile.com",
    "midasbuy.com",
]

# Heavy OTA updates, map downloads, and resource CDNs (isolated so updates don't drain game WAN)
PUBG_UPDATE_DOMAINS: list[str] = [
    "dl.igamecj.com",
    "cdn.igamecj.com",
    "down.igamecj.com",
    "dl.pubgmobile.com",
    "cdn.pubgmobile.com",
    "img.proximabeta.com",
    "cdn.proximabeta.com",
    "dlied1.qq.com",
    "dlied4.qq.com",
    "down.qq.com",
]

AWS_TARGET_REGIONS: dict[str, str] = {
    "me-south-1": "AWS-Bahrain",
    "me-central-1": "AWS-UAE",
    "eu-central-1": "AWS-Frankfurt",
}

AWS_TARGET_SERVICES: set[str] = {"EC2", "GLOBALACCELERATOR"}

GCP_TARGET_REGIONS: dict[str, str] = {
    "me-central1": "GCP-Doha",
    "me-central2": "GCP-Dammam",
    "europe-west3": "GCP-Frankfurt",
}


def fetch_text(url: str, timeout: int = 30, retries: int = 3) -> str:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "HashTik-PUBG-NetOps/4.0 (+https://github.com)",
                    "Accept": "application/json, text/plain, */*",
                },
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def parse_valid_ipv4(cidr: str) -> ipaddress.IPv4Network | None:
    try:
        net = ipaddress.IPv4Network(cidr.strip(), strict=False)
        if net.is_global and 8 <= net.prefixlen <= 32:
            return net
    except ValueError:
        pass
    return None


def normalize_domains(domains: list[str]) -> list[str]:
    cleaned = [d.strip().lower().rstrip(".") for d in domains if d.strip()]
    return list(dict.fromkeys(cleaned))


def get_asn_prefixes(asn: str) -> list[ipaddress.IPv4Network]:
    ripe_url = f"https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS{asn}"
    try:
        data = json.loads(fetch_text(ripe_url))
        prefixes = data.get("data", {}).get("prefixes", [])
        nets: list[ipaddress.IPv4Network] = []
        for item in prefixes:
            pfx = item.get("prefix", "")
            if pfx and ":" not in pfx:
                net = parse_valid_ipv4(pfx)
                if net:
                    nets.append(net)
        if nets:
            return list(ipaddress.collapse_addresses(nets))
    except Exception as e:
        print(f"[WARN] RIPEstat failed for AS{asn}: {e}", file=sys.stderr)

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
                net = parse_valid_ipv4(line)
                if net:
                    nets.append(net)
            if nets:
                return list(ipaddress.collapse_addresses(nets))
        except Exception as e:
            print(f"[WARN] Fallback failed {url}: {e}", file=sys.stderr)

    return []


def get_aws_game_regions() -> dict[str, list[ipaddress.IPv4Network]]:
    url = "https://ip-ranges.amazonaws.com/ip-ranges.json"
    grouped: dict[str, list[ipaddress.IPv4Network]] = {
        label: [] for label in AWS_TARGET_REGIONS.values()
    }
    try:
        data = json.loads(fetch_text(url))
        for item in data.get("prefixes", []):
            region = item.get("region")
            service = item.get("service")
            cidr = item.get("ip_prefix")
            if region in AWS_TARGET_REGIONS and service in AWS_TARGET_SERVICES and cidr:
                net = parse_valid_ipv4(cidr)
                if net:
                    grouped[AWS_TARGET_REGIONS[region]].append(net)
        return {k: list(ipaddress.collapse_addresses(v)) for k, v in grouped.items()}
    except Exception as e:
        print(f"[WARN] Failed to fetch official AWS ip-ranges.json: {e}", file=sys.stderr)
        return {}


def get_gcp_game_regions() -> dict[str, list[ipaddress.IPv4Network]]:
    url = "https://www.gstatic.com/ipranges/cloud.json"
    grouped: dict[str, list[ipaddress.IPv4Network]] = {
        label: [] for label in GCP_TARGET_REGIONS.values()
    }
    try:
        data = json.loads(fetch_text(url))
        for item in data.get("prefixes", []):
            scope = item.get("scope")
            cidr = item.get("ipv4Prefix")
            if scope in GCP_TARGET_REGIONS and cidr:
                net = parse_valid_ipv4(cidr)
                if net:
                    grouped[GCP_TARGET_REGIONS[scope]].append(net)
        return {k: list(ipaddress.collapse_addresses(v)) for k, v in grouped.items()}
    except Exception as e:
        print(f"[WARN] Failed to fetch official GCP cloud.json: {e}", file=sys.stderr)
        return {}


def main() -> None:
    all_tencent_nets: list[ipaddress.IPv4Network] = []

    for asn, desc in TENCENT_ASNS.items():
        nets = get_asn_prefixes(asn)
        print(f"AS{asn} ({desc}): {len(nets)} prefixes")
        all_tencent_nets.extend(nets)

    collapsed_tencent = list(ipaddress.collapse_addresses(all_tencent_nets))
    print(f"Total collapsed international Tencent IPv4 prefixes: {len(collapsed_tencent)}")

    if len(collapsed_tencent) < 50:
        print("[ERROR] Insufficient Tencent prefixes fetched. Aborting build.", file=sys.stderr)
        sys.exit(1)

    aws_regions = get_aws_game_regions()
    gcp_regions = get_gcp_game_regions()
    raw_cloud_regions = {**aws_regions, **gcp_regions}

    # Deduplicate across cloud regions and skip any CIDR already inside Tencent ranges
    seen_cloud_nets: list[ipaddress.IPv4Network] = []
    cloud_regions: dict[str, list[ipaddress.IPv4Network]] = {}

    for region_label, nets in raw_cloud_regions.items():
        filtered: list[ipaddress.IPv4Network] = []
        for net in nets:
            if any(net.subnet_of(t) for t in collapsed_tencent):
                continue
            if any(net.subnet_of(s) for s in seen_cloud_nets):
                continue
            filtered.append(net)
            seen_cloud_nets.append(net)
        cloud_regions[region_label] = filtered

    total_cloud_cidrs = sum(len(v) for v in cloud_regions.values())
    print(f"Total official AWS+GCP match region prefixes: {total_cloud_cidrs}")

    if total_cloud_cidrs < 20:
        print("[ERROR] Insufficient AWS/GCP cloud prefixes fetched. Aborting build.", file=sys.stderr)
        sys.exit(1)

    game_domains = normalize_domains(PUBG_GAME_DOMAINS)
    update_domains = normalize_domains(PUBG_UPDATE_DOMAINS)

    yemen_tz = timezone(timedelta(hours=3))
    now_str = datetime.now(yemen_tz).strftime("%Y-%m-%d %H:%M:%S UTC+3")
    total_pubg_entries = len(collapsed_tencent) + len(game_domains)

    # Pure executable MikroTik script: delete previous lists with the exact same name first, then add new entries
    lines: list[str] = [
        f':log info "HashTik-PUBG: Syncing address-lists ({total_pubg_entries} PUBG-GAME + {total_cloud_cidrs} GAME-CLOUD-REGIONS + {len(update_domains)} PUBG-UPDATE | Built {now_str})...";',
        ':do { /ip firewall address-list remove [find list="PUBG-GAME" dynamic=no]; } on-error={};',
        ':do { /ip firewall address-list remove [find list="GAME-CLOUD-REGIONS" dynamic=no]; } on-error={};',
        ':do { /ip firewall address-list remove [find list="PUBG-UPDATE" dynamic=no]; } on-error={};',
        ':do { /ip firewall address-list remove [find list="PUBG-GAME-TMP" dynamic=no]; } on-error={};',
        ':do { /ip firewall address-list remove [find list="GAME-CLOUD-TMP" dynamic=no]; } on-error={};',
    ]

    # 1. Add PUBG-GAME domains + IPv4 prefixes
    for domain in game_domains:
        lines.append(
            f':do {{ /ip firewall address-list add list="PUBG-GAME" address="{domain}" comment="HashTik-PUBG"; }} on-error={{}};'
        )

    for net in collapsed_tencent:
        lines.append(
            f':do {{ /ip firewall address-list add list="PUBG-GAME" address={net} comment="HashTik-PUBG"; }} on-error={{}};'
        )

    # 2. Add GAME-CLOUD-REGIONS prefixes (AWS ME/EU + GCP ME/EU)
    for region_label, nets in cloud_regions.items():
        for net in nets:
            lines.append(
                f':do {{ /ip firewall address-list add list="GAME-CLOUD-REGIONS" address={net} comment="HashTik-CLOUD:{region_label}"; }} on-error={{}};'
            )

    # 3. Add PUBG-UPDATE domains (OTA patches & map CDNs)
    for domain in update_domains:
        lines.append(
            f':do {{ /ip firewall address-list add list="PUBG-UPDATE" address="{domain}" comment="HashTik-PUBG-UPDATE"; }} on-error={{}};'
        )

    # 4. Enable match-subdomain=yes automatically on RouterOS v7+ (safe no-op on v6)
    lines.append(
        ':local rosVer [/system resource get version]; :if ([:tonum [:pick $rosVer 0 [:find $rosVer "."]]] >= 7) do={ :do { [:parse "/ip firewall address-list set [find list=\\"PUBG-GAME\\" dynamic=no address~\\"\\\\.[a-zA-Z]{2,}\\\\\$\\"] match-subdomain=yes;"]; } on-error={}; :do { [:parse "/ip firewall address-list set [find list=\\"PUBG-UPDATE\\" dynamic=no address~\\"\\\\.[a-zA-Z]{2,}\\\\\$\\"] match-subdomain=yes;"]; } on-error={}; };'
    )

    lines.append(
        ':log info ("HashTik-PUBG: Sync complete (" . [:len [/ip firewall address-list find list="PUBG-GAME" dynamic=no]] . " PUBG-GAME, " . [:len [/ip firewall address-list find list="GAME-CLOUD-REGIONS" dynamic=no]] . " GAME-CLOUD-REGIONS, " . [:len [/ip firewall address-list find list="PUBG-UPDATE" dynamic=no]] . " PUBG-UPDATE).");'
    )

    # Guarantee zero '#' comments exist in the generated .rsc file
    if any("#" in line for line in lines):
        raise ValueError("Generated RSC output contains a forbidden '#' character.")

    with open("pubg-mobile.rsc", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
