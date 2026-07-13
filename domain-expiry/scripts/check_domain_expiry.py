#!/usr/bin/env python3
"""Query domain expiry dates via RDAP using only the Python standard library."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

IANA_BOOTSTRAP = "https://data.iana.org/rdap/dns.json"
USER_AGENT = "codex-domain-expiry-skill/1.0"


def normalize_domain(value: str) -> str:
    value = value.strip().lower().rstrip(".")
    if "://" in value:
        value = urllib.parse.urlparse(value).hostname or value
    return value.strip().rstrip(".")


def load_bootstrap(timeout: float) -> list[dict[str, Any]]:
    req = urllib.request.Request(IANA_BOOTSTRAP, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp).get("services", [])


def rdap_base_for_tld(tld: str, services: list[dict[str, Any]]) -> str | None:
    tld = tld.lower()
    for suffixes, urls in services:
        if tld in [s.lower() for s in suffixes] and urls:
            return urls[0].rstrip("/")
    return None


def fetch_json(url: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rdap+json, application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def parse_rdap_datetime(value: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def expiry_events(data: dict[str, Any]) -> list[tuple[str, str]]:
    out = []
    for event in data.get("events", []) or []:
        action = str(event.get("eventAction", "")).lower()
        date = event.get("eventDate")
        if date and any(key in action for key in ("expiration", "expiry", "expire")):
            out.append((action, date))
    return out


def query_domain(domain: str, services: list[dict[str, Any]], timeout: float) -> dict[str, Any]:
    domain = normalize_domain(domain)
    if not domain or "." not in domain:
        return {"domain": domain, "ok": False, "error": "not a fully qualified domain name"}
    tld = domain.rsplit(".", 1)[-1]
    base = rdap_base_for_tld(tld, services)
    if not base:
        return {"domain": domain, "ok": False, "error": f"no RDAP server found for .{tld}"}
    url = f"{base}/domain/{urllib.parse.quote(domain)}"
    try:
        data = fetch_json(url, timeout)
    except urllib.error.HTTPError as exc:
        return {"domain": domain, "ok": False, "rdap_url": url, "error": f"HTTP {exc.code}: {exc.reason}"}
    except Exception as exc:  # network/protocol failure should be reported per domain
        return {"domain": domain, "ok": False, "rdap_url": url, "error": str(exc)}

    events = expiry_events(data)
    best_date = None
    if events:
        parsed = [(parse_rdap_datetime(date), action, date) for action, date in events]
        parsed = [item for item in parsed if item[0] is not None]
        if parsed:
            parsed.sort(key=lambda item: item[0])
            best_date = parsed[-1][2]
        else:
            best_date = events[-1][1]

    result = {
        "domain": domain,
        "ok": True,
        "rdap_url": url,
        "status": data.get("status", []),
        "expiry_date": best_date,
        "expiry_events": [{"action": action, "date": date} for action, date in events],
        "registrar": None,
    }
    entities = data.get("entities", []) or []
    for entity in entities:
        roles = [str(r).lower() for r in entity.get("roles", [])]
        if "registrar" in roles:
            vcard = entity.get("vcardArray", [None, []])[1]
            for entry in vcard:
                if entry and entry[0] == "fn":
                    result["registrar"] = entry[3]
                    break
            break
    return result


def human_line(item: dict[str, Any]) -> str:
    if not item.get("ok"):
        return f"{item.get('domain')}: ERROR - {item.get('error')}"
    expiry = item.get("expiry_date") or "not provided by RDAP"
    registrar = f"; registrar: {item['registrar']}" if item.get("registrar") else ""
    status = ", ".join(item.get("status") or []) or "unknown status"
    return f"{item['domain']}: expiry {expiry}; status: {status}{registrar}; source: {item.get('rdap_url')}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Query domain expiry dates with RDAP.")
    parser.add_argument("domains", nargs="+", help="Domain names or URLs to query")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    parser.add_argument("--timeout", type=float, default=15.0, help="Network timeout in seconds")
    args = parser.parse_args()

    try:
        services = load_bootstrap(args.timeout)
    except Exception as exc:
        print(f"Failed to load IANA RDAP bootstrap: {exc}", file=sys.stderr)
        return 2

    results = [query_domain(domain, services, args.timeout) for domain in args.domains]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for item in results:
            print(human_line(item))
    return 0 if all(item.get("ok") for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
