import ipaddress
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

TENCENT_ASNS = {
    "132203": "Tencent Cloud Global (Lobby, GVoice, Match)",
    "45090": "Tencent Core Infrastructure",
    "132591": "Tencent Cloud Computing",
    "133478": "Tencent Cloud Network",
    "139341": "Tencent Edge / ACE Acceleration",
    "137876": "Tencent Cloud Overseas Nodes",
}

PUBG_DOMAINS = [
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
]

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
            "User-Agent": "HashTik-PUBG-NetOps/3.0 (+https://github.com)",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def parse_valid_ipv4(cidr: str) -> ipaddress.IPv4Network | None:
    try:
        net = ipaddress.IPv4Network(cidr.strip(), strict=False)
        if net.is_global and 8 <= net.prefixlen <= 32:
            return net
    except ValueError:
        pass
    return None


def get_asn_prefixes(asn: str) -> list[ipaddress.IPv4Network]:
    ripe_url = f"https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS{asn}"
    try:
        data = json.loads(fetch_text(ripe_url))
        prefixes = data.get("data", {}).get("prefixes", [])
        nets = []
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
    grouped: dict[str, list[ipaddress.IPv4Network]] = {label: [] for label in AWS_TARGET_REGIONS.values()}
    try:
        data = json.loads(fetch_text(url))
        for item in data.get("prefixes", []):
            region = item.get("region")
            service = item.get("service")
            cidr = item.get("ip_prefix")
            if region in AWS_TARGET_REGIONS and service == "EC2" and cidr:
                net = parse_valid_ipv4(cidr)
                if net:
                    grouped[AWS_TARGET_REGIONS[region]].append(net)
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
    print(f"Total collapsed Tencent IPv4 prefixes: {len(collapsed_tencent)}")

    if len(collapsed_tencent) < 120:
        print("[ERROR] Insufficient Tencent prefixes fetched. Aborting build.", file=sys.stderr)
        sys.exit(1)

    aws_regions = get_aws_game_regions()
    gcp_regions = get_gcp_game_regions()
    raw_cloud_regions = {**aws_regions, **gcp_regions}

    # Remove any cloud CIDR already covered by Tencent core ranges to avoid overlap
    cloud_regions: dict[str, list[ipaddress.IPv4Network]] = {}
    for region_label, nets in raw_cloud_regions.items():
        filtered = [
            n for n in nets
            if not any(n.subnet_of(t) for t in collapsed_tencent)
        ]
        cloud_regions[region_label] = filtered

    total_cloud_cidrs = sum(len(v) for v in cloud_regions.values())
    print(f"Total official AWS+GCP match region prefixes: {total_cloud_cidrs}")

    if total_cloud_cidrs < 20:
        print("[ERROR] Insufficient AWS/GCP cloud prefixes fetched. Aborting build.", file=sys.stderr)
        sys.exit(1)

    yemen_tz = timezone(timedelta(hours=3))
    now_str = datetime.now(yemen_tz).strftime("%Y-%m-%d %H:%M:%S UTC+3")
    total_pubg_entries = len(collapsed_tencent) + len(PUBG_DOMAINS)

    # Pure executable MikroTik script lines (ZERO '#' comments anywhere)
    lines = [
        f':log info "HashTik-PUBG: Starting sync ({total_pubg_entries} PUBG + {total_cloud_cidrs} Cloud | Built {now_str})...";',
        '/ip firewall address-list remove [find list="PUBG-GAME-TMP" dynamic=no];',
        '/ip firewall address-list remove [find list="GAME-CLOUD-TMP" dynamic=no];',
    ]

    for domain in PUBG_DOMAINS:
        lines.append(
            f':do {{ /ip firewall address-list add list=PUBG-GAME-TMP address="{domain}" comment="HashTik-PUBG-TMP"; }} on-error={{}};'
        )

    lines.append(
        ':local rosVer [/system resource get version]; :if ([:tonum [:pick $rosVer 0 [:find $rosVer "."]]] >= 7) do={ :local subCmd [:parse "/ip firewall address-list set [find list=\\"PUBG-GAME-TMP\\" dynamic=no address~\\"[a-z]\\"] match-subdomain=yes;"]; $subCmd; };'
    )

    for net in collapsed_tencent:
        lines.append(
            f':do {{ /ip firewall address-list add list=PUBG-GAME-TMP address={net} comment="HashTik-PUBG-TMP"; }} on-error={{}};'
        )

    for region_label, nets in cloud_regions.items():
        for net in nets:
            lines.append(
                f':do {{ /ip firewall address-list add list=GAME-CLOUD-TMP address={net} comment="HashTik-CLOUD-TMP:{region_label}"; }} on-error={{}};'
            )

    lines.append(
        ':local newPubgCount [:len [/ip firewall address-list find list="PUBG-GAME-TMP" dynamic=no]]; :local newCloudCount [:len [/ip firewall address-list find list="GAME-CLOUD-TMP" dynamic=no]]; :if (($newPubgCount > 120) && ($newCloudCount > 20)) do={ /ip firewall address-list remove [find list="PUBG-GAME" dynamic=no comment~"^(HashTik-PUBG|PUBG-)"]; :foreach i in=[/ip firewall address-list find list="PUBG-GAME-TMP" dynamic=no] do={ :do { /ip firewall address-list set $i list="PUBG-GAME" comment="HashTik-PUBG"; } on-error={ /ip firewall address-list remove $i; }; }; /ip firewall address-list remove [find list="PUBG-GAME-TMP" dynamic=no]; /ip firewall address-list remove [find list="GAME-CLOUD-REGIONS" dynamic=no comment~"^(HashTik-CLOUD|AWS-|GCP-)"]; :foreach i in=[/ip firewall address-list find list="GAME-CLOUD-TMP" dynamic=no] do={ :local oldC [/ip firewall address-list get $i comment]; :local reg [:pick $oldC 18 [:len $oldC]]; :do { /ip firewall address-list set $i list="GAME-CLOUD-REGIONS" comment=("HashTik-CLOUD:" . $reg); } on-error={ /ip firewall address-list remove $i; }; }; /ip firewall address-list remove [find list="GAME-CLOUD-TMP" dynamic=no]; :log info ("HashTik-PUBG: Sync complete (" . $newPubgCount . " PUBG + " . $newCloudCount . " Cloud entries)."); } else={ /ip firewall address-list remove [find list="PUBG-GAME-TMP" dynamic=no]; /ip firewall address-list remove [find list="GAME-CLOUD-TMP" dynamic=no]; :log warning "HashTik-PUBG: Sync aborted (incomplete download), kept active lists intact."; };'
    )

    with open("pubg-mobile.rsc", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
