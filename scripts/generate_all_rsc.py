import ipaddress
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

SERVICES = {
    "facebook": {
        "file": "rsc/facebook.rsc",
        "list": "APP-FACEBOOK",
        "asns": {},
        "domains": [
            "facebook.com",
            "www.facebook.com",
            "m.facebook.com",
            "web.facebook.com",
            "graph.facebook.com",
            "b-graph.facebook.com",
            "mqtt-mini.facebook.com",
            "edge-mqtt.facebook.com",
            "edge-chat.facebook.com",
            "star.c10r.facebook.com",
            "fb.com",
            "fb.me",
            "fb.watch",
            "facebook.net",
            "connect.facebook.net",
            "fbcdn.net",
            "static.xx.fbcdn.net",
            "scontent.xx.fbcdn.net",
            "video.xx.fbcdn.net",
            "fbsbx.com",
            "messenger.com",
            "www.messenger.com",
            "m.me",
            "accountkit.com",
            "workplace.com",
        ],
    },
    "instagram": {
        "file": "rsc/instagram.rsc",
        "list": "APP-INSTAGRAM",
        "asns": {},
        "domains": [
            "instagram.com",
            "www.instagram.com",
            "i.instagram.com",
            "graph.instagram.com",
            "b.i.instagram.com",
            "edge-chat.instagram.com",
            "cdninstagram.com",
            "scontent.cdninstagram.com",
            "static.cdninstagram.com",
            "igcdn.com",
            "ig.me",
            "threads.net",
            "www.threads.net",
            "threads.com",
        ],
    },
    "whatsapp": {
        "file": "rsc/whatsapp.rsc",
        "list": "APP-WHATSAPP",
        "asns": {},
        "domains": [
            "whatsapp.com",
            "www.whatsapp.com",
            "web.whatsapp.com",
            "v.whatsapp.com",
            "whatsapp.net",
            "g.whatsapp.net",
            "dit.whatsapp.net",
            "mmg.whatsapp.net",
            "pps.whatsapp.net",
            "static.whatsapp.net",
            "media.whatsapp.net",
            "crashlogs.whatsapp.net",
            "dyn.web.whatsapp.com",
            "wa.me",
            "whatsapp-plus.info",
        ],
    },
    "tiktok": {
        "file": "rsc/tiktok.rsc",
        "list": "APP-TIKTOK",
        "asns": {
            "138699": "ByteDance / TikTok Asia-Pacific",
            "396986": "ByteDance / TikTok Global",
        },
        "domains": [
            "tiktok.com",
            "www.tiktok.com",
            "m.tiktok.com",
            "vm.tiktok.com",
            "vt.tiktok.com",
            "tiktokv.com",
            "tiktokv.eu",
            "tiktokv.us",
            "tiktokw.us",
            "tiktokcdn.com",
            "tiktokcdn-eu.com",
            "tiktokcdn-us.com",
            "tiktokcdn-in.com",
            "ttlivecdn.com",
            "ttoversea.net",
            "musical.ly",
            "byteoversea.com",
            "ibytedtos.com",
            "ibyteimg.com",
            "ipstatp.com",
            "isnssdk.com",
            "sgsnssdk.com",
            "bytedance.com",
            "byteimg.com",
            "bytetos.com",
        ],
    },
    "youtube": {
        "file": "rsc/youtube.rsc",
        "list": "APP-YOUTUBE",
        "asns": {
            "36040": "YouTube Dedicated Network",
            "43515": "YouTube Global Edge",
        },
        "domains": [
            "youtube.com",
            "www.youtube.com",
            "m.youtube.com",
            "music.youtube.com",
            "kids.youtube.com",
            "tv.youtube.com",
            "youtu.be",
            "yt.be",
            "googlevideo.com",
            "manifest.googlevideo.com",
            "redirector.googlevideo.com",
            "ytimg.com",
            "i.ytimg.com",
            "s.ytimg.com",
            "yt3.ggpht.com",
            "yt4.ggpht.com",
            "youtubei.googleapis.com",
            "youtube-nocookie.com",
            "youtubekids.com",
            "youtubemusic.com",
            "withyoutube.com",
        ],
    },
    "telegram": {
        "file": "rsc/telegram.rsc",
        "list": "APP-TELEGRAM",
        "asns": {
            "62041": "Telegram Messenger DC2/DC4 Europe",
            "62014": "Telegram Messenger DC5 Singapore",
            "59930": "Telegram Messenger DC1/DC3 USA",
            "44907": "Telegram Messenger Network",
            "211157": "Telegram Messenger Global",
        },
        "domains": [
            "telegram.org",
            "web.telegram.org",
            "core.telegram.org",
            "desktop.telegram.org",
            "macos.telegram.org",
            "t.me",
            "telegram.me",
            "telegra.ph",
            "tdesktop.com",
            "telesco.pe",
            "tg.dev",
            "cdn-telegram.org",
            "comments.app",
            "contest.com",
        ],
    },
    "updates": {
        "file": "rsc/updates.rsc",
        "list": "APP-UPDATES",
        "asns": {},
        "domains": [
            # Google Play & Android OTA Updates (Isolated from YouTube)
            "play.googleapis.com",
            "play.google.com",
            "play-fe.googleapis.com",
            "play-lh.googleusercontent.com",
            "android.clients.google.com",
            "gvt1.com",
            "redirector.gvt1.com",
            "edgedl.me.gvt1.com",
            "gvt2.com",
            "gvt3.com",
            "dl.google.com",
            "dl-ssl.google.com",
            "ota.googlezip.net",
            "ota-cache1.googlezip.net",
            "ota-cache2.googlezip.net",
            "xn--ngstr-lra8j.com",
            # Apple iOS / macOS / App Store Updates
            "updates.cdn-apple.com",
            "updates-http.cdn-apple.com",
            "appldnld.apple.com",
            "mesu.apple.com",
            "swcdn.apple.com",
            "swdownload.apple.com",
            "swdist.apple.com",
            "iosapps.itunes.apple.com",
            "osxapps.itunes.apple.com",
            "xp.apple.com",
            "gdmf.apple.com",
            # Windows / Microsoft Store / Office Updates
            "windowsupdate.com",
            "update.microsoft.com",
            "download.windowsupdate.com",
            "dl.delivery.mp.microsoft.com",
            "tlu.dl.delivery.mp.microsoft.com",
            "fg.ds.b1.download.windowsupdate.com",
            "displaycatalog.mp.microsoft.com",
            "officecdn.microsoft.com",
            # Samsung / Xiaomi / Huawei / Oppo OTA Updates
            "fota-cloud-dn.ospserver.net",
            "vas.samsungapps.com",
            "cloud-nebuladn.samsungapps.com",
            "update.miui.com",
            "bigota.d.miui.com",
            "ultimateota.d.miui.com",
            "update.dbankcdn.com",
            "query.hicloud.com",
            "gota.coloros.com",
            # Game Stores & Console Updates (Steam, Epic, PlayStation, Xbox)
            "steamcontent.com",
            "steampowered.com",
            "epicgames-download1.akamaized.net",
            "download.epicgames.com",
            "gst.prod.dl.playstation.net",
            "gs2.ww.prod.dl.playstation.net",
            "assets1.xboxlive.com",
            "xvcf1.xboxlive.com",
            "xvcf2.xboxlive.com",
        ],
    },
}

SOCIAL_KEYS = ["facebook", "instagram", "whatsapp", "tiktok", "youtube", "telegram"]


def fetch_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "HashTik-Apps-NetOps/1.0 (+https://github.com)",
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


def build_rsc_content(
    service_key: str,
    list_name: str,
    domains: list[str],
    cidrs: list[ipaddress.IPv4Network],
    now_str: str,
) -> str:
    tmp_list = f"{list_name}-TMP"
    tag = f"HashTik-{list_name}"
    tmp_tag = f"HashTik-{list_name}-TMP"
    total_items = len(domains) + len(cidrs)
    min_guard = max(1, int(total_items * 0.7))

    lines = [
        f':log info "{tag}: Starting sync ({len(domains)} domains + {len(cidrs)} CIDRs | Built {now_str})...";',
        f'/ip firewall address-list remove [find list="{tmp_list}" dynamic=no];',
    ]

    for domain in domains:
        lines.append(
            f':do {{ /ip firewall address-list add list={tmp_list} address="{domain}" comment="{tmp_tag}"; }} on-error={{}};'
        )

    lines.append(
        f':local rosVer [/system resource get version]; :if ([:tonum [:pick $rosVer 0 [:find $rosVer "."]]] >= 7) do={{ :local subCmd [:parse "/ip firewall address-list set [find list=\\"{tmp_list}\\" dynamic=no address~\\"[a-z]\\"] match-subdomain=yes;"]; $subCmd; }};'
    )

    for net in cidrs:
        lines.append(
            f':do {{ /ip firewall address-list add list={tmp_list} address={net} comment="{tmp_tag}"; }} on-error={{}};'
        )

    lines.append(
        f':local newCount [:len [/ip firewall address-list find list="{tmp_list}" dynamic=no]]; :if ($newCount >= {min_guard}) do={{ /ip firewall address-list remove [find list="{list_name}" dynamic=no comment="{tag}"]; :foreach i in=[/ip firewall address-list find list="{tmp_list}" dynamic=no] do={{ :do {{ /ip firewall address-list set $i list="{list_name}" comment="{tag}"; }} on-error={{ /ip firewall address-list remove $i; }}; }}; /ip firewall address-list remove [find list="{tmp_list}" dynamic=no]; :log info ("{tag}: Sync complete (" . $newCount . " entries)."); }} else={{ /ip firewall address-list remove [find list="{tmp_list}" dynamic=no]; :log warning "{tag}: Sync aborted (incomplete load), kept active list intact."; }};'
    )

    return "\n".join(lines) + "\n"


def main() -> None:
    os.makedirs("rsc", exist_ok=True)
    yemen_tz = timezone(timedelta(hours=3))
    now_str = datetime.now(yemen_tz).strftime("%Y-%m-%d %H:%M:%S UTC+3")

    resolved_data: dict[str, dict] = {}
    seen_domains: set[str] = set()
    seen_cidrs: list[ipaddress.IPv4Network] = []

    for key, cfg in SERVICES.items():
        # Strict cross-service domain isolation
        clean_domains = []
        for d in cfg["domains"]:
            d_low = d.strip().lower()
            if d_low and d_low not in seen_domains:
                seen_domains.add(d_low)
                clean_domains.append(d_low)

        # Fetch and collapse dedicated ASNs (with cross-service CIDR isolation)
        raw_nets: list[ipaddress.IPv4Network] = []
        for asn, desc in cfg["asns"].items():
            nets = get_asn_prefixes(asn)
            print(f"[{key}] AS{asn} ({desc}): {len(nets)} prefixes")
            if cfg["asns"] and len(nets) == 0:
                print(f"[ERROR] Failed fetching required AS{asn} for {key}. Aborting.", file=sys.stderr)
                sys.exit(1)
            raw_nets.extend(nets)

        collapsed_nets = list(ipaddress.collapse_addresses(raw_nets))
        isolated_nets = [
            n for n in collapsed_nets
            if not any(n.subnet_of(existing) or existing.subnet_of(n) for existing in seen_cidrs)
        ]
        seen_cidrs.extend(isolated_nets)

        resolved_data[key] = {
            "file": cfg["file"],
            "list": cfg["list"],
            "domains": clean_domains,
            "cidrs": isolated_nets,
        }

        content = build_rsc_content(
            service_key=key,
            list_name=cfg["list"],
            domains=clean_domains,
            cidrs=isolated_nets,
            now_str=now_str,
        )
        with open(cfg["file"], "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print(f"Generated {cfg['file']} -> {len(clean_domains)} domains, {len(isolated_nets)} CIDRs")

    # Build combined Social Media RSC (rsc/social-all.rsc)
    all_social_domains: list[str] = []
    all_social_nets: list[ipaddress.IPv4Network] = []
    for skey in SOCIAL_KEYS:
        all_social_domains.extend(resolved_data[skey]["domains"])
        all_social_nets.extend(resolved_data[skey]["cidrs"])

    collapsed_social_nets = list(ipaddress.collapse_addresses(all_social_nets))
    social_content = build_rsc_content(
        service_key="social-all",
        list_name="APP-SOCIAL-ALL",
        domains=all_social_domains,
        cidrs=collapsed_social_nets,
        now_str=now_str,
    )
    with open("rsc/social-all.rsc", "w", encoding="utf-8", newline="\n") as f:
        f.write(social_content)
    print(f"Generated rsc/social-all.rsc -> {len(all_social_domains)} domains, {len(collapsed_social_nets)} CIDRs")


if __name__ == "__main__":
    main()
