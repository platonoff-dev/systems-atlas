#!/usr/bin/env python3
"""Print the causal story of one main-frame navigation from a Chrome NetLog.

Usage:
    python3 -I netlog_story.py NETLOG.json [URL_PREFIX]

URL_PREFIX defaults to "https://google.com/". The script finds the first
main-frame URL_REQUEST whose URL starts with the prefix. It follows every
NetLog source linked to that request through `source_dependency`, plus the
host-resolver, socket and session sources that served it. Then it prints one
line per interesting event, with time in ms relative to the request start.

Capture a NetLog with:
    chrome --log-net-log=/path/netlog.json --net-log-capture-mode=Default
or from chrome://net-export. The Default capture mode strips cookies and
credentials. It still contains IP addresses and the DNS search list.
"""
import json
import sys
from collections import defaultdict

INTERESTING = {
    "TRANSPORT_SECURITY_STATE_SHOULD_UPGRADE_TO_SSL",
    "URL_REQUEST_START_JOB",
    "HTTP_STREAM_JOB_CONTROLLER_ALT_SVC_FOUND",
    "HTTP_STREAM_JOB",
    "QUIC_SESSION_POOL_USE_EXISTING_SESSION",
    "HTTP2_SESSION_POOL_FOUND_EXISTING_SESSION",
    "HTTP2_SESSION_POOL_IMPORTED_SESSION_FROM_SOCKET",
    "HOST_RESOLVER_MANAGER_REQUEST",
    "HOST_RESOLVER_MANAGER_CACHE_HIT",
    "HOST_RESOLVER_MANAGER_JOB",
    "HOST_RESOLVER_MANAGER_JOB_ATTACH",
    "HOST_RESOLVER_SYSTEM_TASK",
    "HOST_RESOLVER_DNS_TASK",
    "DNS_TRANSACTION",
    "TCP_CONNECT_ATTEMPT",
    "SSL_CONNECT",
    "QUIC_SESSION",
    "QUIC_SESSION_CRYPTO_HANDSHAKE_COMPLETE",
    "QUIC_SESSION_CERTIFICATE_VERIFIED",
    "HTTP_TRANSACTION_SEND_REQUEST_HEADERS",
    "HTTP_TRANSACTION_HTTP2_SEND_REQUEST_HEADERS",
    "HTTP_TRANSACTION_QUIC_SEND_REQUEST_HEADERS",
    "HTTP_TRANSACTION_READ_RESPONSE_HEADERS",
    "URL_REQUEST_REDIRECTED",
    "REQUEST_ALIVE",
}

KEEP_HEADERS = ("location", "alt-svc", "server", "strict-transport-security",
                "content-type", "content-encoding", "cache-control")

TLS_GROUPS = {0x11EC: "X25519MLKEM768", 0x001D: "x25519", 0x0017: "secp256r1"}
TLS_CIPHERS = {0x1301: "TLS_AES_128_GCM_SHA256", 0x1302: "TLS_AES_256_GCM_SHA384",
               0x1303: "TLS_CHACHA20_POLY1305_SHA256"}
TLS_SIGALGS = {0x0403: "ecdsa_secp256r1_sha256", 0x0804: "rsa_pss_rsae_sha256"}


def summarize(name, params, phase):
    p = params or {}
    if name == "HOST_RESOLVER_SYSTEM_TASK" and "address_list" in p:
        return f"getaddrinfo() returned {len(p['address_list'])} addresses, first {p['address_list'][:2]}"
    if name == "HOST_RESOLVER_MANAGER_CACHE_HIT":
        eps = [x["endpoint_address"] for x in p.get("results", {}).get("ip_endpoints", [])]
        return f"HostCache hit -> {eps[:3]}"
    if name == "HOST_RESOLVER_MANAGER_JOB" and "dns_query_types" in p:
        return f"new resolver job host={p.get('host')} types={p['dns_query_types']} secure_dns_mode={p.get('secure_dns_mode')}"
    if name == "HOST_RESOLVER_MANAGER_REQUEST" and "host" in p:
        return f"resolve {p['host']} speculative={p.get('is_speculative')}"
    if name == "SSL_CONNECT" and "version" in p:
        g = p.get("key_exchange_group")
        return (f"{p['version']} cipher={TLS_CIPHERS.get(p.get('cipher_suite'), p.get('cipher_suite'))} "
                f"group={TLS_GROUPS.get(g, g)} sig={TLS_SIGALGS.get(p.get('peer_signature_algorithm'), p.get('peer_signature_algorithm'))} "
                f"alpn={p.get('next_proto')} ech={p.get('encrypted_client_hello')} resumed={p.get('is_resumed')}")
    if name == "TCP_CONNECT_ATTEMPT":
        if "address" in p:
            return f"connect() to {p['address']}"
        if "os_error" in p:
            return f"connect() failed, errno={p['os_error']}"
        return f"connected {p.get('local_address', '')}"
    if name.endswith("READ_RESPONSE_HEADERS") and "headers" in p:
        hs = p["headers"]
        kept = [h for h in hs[1:] if h.split(":", 1)[0].lower() in KEEP_HEADERS]
        return f"{hs[0]} | " + " | ".join(kept)
    if name.endswith("SEND_REQUEST_HEADERS") and "headers" in p:
        hs = p["headers"]
        line = p.get("line") or " ".join(h for h in hs if h.startswith(":"))
        return f"request: {line.strip()[:120]}"
    if name == "URL_REQUEST_REDIRECTED":
        return f"redirect -> {p.get('location')}"
    if name == "TRANSPORT_SECURITY_STATE_SHOULD_UPGRADE_TO_SSL":
        return f"HSTS check host={p.get('host')} upgrade={p.get('should_upgrade_to_ssl')}"
    if name == "HTTP_STREAM_JOB_CONTROLLER_ALT_SVC_FOUND":
        return f"alt-svc known: {p.get('alt_svc')}"
    if name == "HTTP_STREAM_JOB" and "type" in p:
        return f"stream job type={p['type']} quic={p.get('using_quic')}"
    if name == "QUIC_SESSION" and "host" in p:
        return f"QUIC session to {p['host']}:{p.get('port')}"
    if name == "QUIC_SESSION_CERTIFICATE_VERIFIED":
        return f"QUIC cert verified, first SANs {p.get('subjects', [])[:3]}"
    if name == "REQUEST_ALIVE" and "url" in p:
        return f"URL_REQUEST {p['url']} priority={p.get('priority')}"
    if name == "URL_REQUEST_START_JOB" and "url" in p:
        return f"start job {p.get('method')} {p['url']} type={p.get('request_type')}"
    if p:
        return json.dumps(p)[:140]
    return ""


def main():
    path = sys.argv[1]
    prefix = sys.argv[2] if len(sys.argv) > 2 else "https://google.com/"
    log = json.load(open(path))
    c = log["constants"]
    et = {v: k for k, v in c["logEventTypes"].items()}
    ph = {v: k.replace("PHASE_", "") for k, v in c["logEventPhase"].items()}
    events = log["events"]

    by_source = defaultdict(list)
    deps = defaultdict(set)  # undirected links between sources
    for e in events:
        sid = e["source"]["id"]
        by_source[sid].append(e)
        dep = (e.get("params") or {}).get("source_dependency")
        if dep:
            deps[sid].add(dep["id"])
            deps[dep["id"]].add(sid)

    # Every main-frame URL_REQUEST is a root. The first one matches the prefix.
    # Later ones are restarts (for example the ACCEPT_CH restart, which opens
    # a new URL_REQUEST with no source_dependency link) or redirect hops.
    roots = []
    for e in events:
        p = e.get("params") or {}
        if et[e["type"]] == "URL_REQUEST_START_JOB" and p.get("request_type") == "main frame":
            if not roots and not p.get("url", "").startswith(prefix):
                continue
            if e["source"]["id"] not in roots:
                roots.append(e["source"]["id"])
    if not roots:
        sys.exit(f"no main-frame request for {prefix}")
    root = roots[0]

    # Breadth-first walk over linked sources, but do not walk from a shared
    # session (QUIC/HTTP2) into every other request that also used it.
    shared = {"QUIC_SESSION", "HTTP2_SESSION", "QUIC_SESSION_POOL", "NETWORK_QUALITY_ESTIMATOR"}
    st = {v: k for k, v in c["logSourceType"].items()}
    seen, todo = set(roots), list(roots)
    while todo:
        s = todo.pop()
        stype = st[by_source[s][0]["source"]["type"]] if by_source[s] else ""
        if stype in shared and s not in roots:
            continue
        for n in deps[s]:
            if n not in seen:
                seen.add(n)
                todo.append(n)

    t0 = int(by_source[root][0]["time"])
    rows = []
    for s in seen:
        for e in by_source[s]:
            name = et[e["type"]]
            if name not in INTERESTING:
                continue
            p = e.get("params") or {}
            if name == "QUIC_SESSION" or name.endswith("RESPONSE_HEADERS") or name.endswith("REQUEST_HEADERS"):
                # Shared sessions log every stream; keep only rows for this request chain.
                if st[e["source"]["type"]] in shared and s not in roots:
                    continue
            if st[e["source"]["type"]] == "DNS_OVER_HTTPS" and name != "REQUEST_ALIVE":
                continue  # keep DoH requests to one line each
            text = summarize(name, p, e["phase"])
            if e["phase"] == c["logEventPhase"]["PHASE_END"] and not p:
                continue
            rows.append((int(e["time"]) - t0, st[e["source"]["type"]], ph[e["phase"]], name, text))
    for t, stype, phase, name, text in sorted(rows, key=lambda r: r[0]):
        print(f"{t:+7d} ms  {stype:<28} {phase:<5} {name:<46} {text}")


if __name__ == "__main__":
    main()
