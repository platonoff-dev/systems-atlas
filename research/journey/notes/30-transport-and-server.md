# 30 · Transport and the server boundary: from IP addresses to response bytes

## Scope and pinned versions

This note covers what happens after DNS has returned addresses for `google.com`. It runs until the `301` and the `www.google.com` response bytes arrive. It also states plainly what is not visible from outside Google. The omnibox, DNS internals, keypress and rendering are covered in other notes.

- Browser: Google Chrome **159.0.8154.112**, Linux. Chromium tag `159.0.8154.112`, commit `320e043c27115e490236803d38a3bac84239eff5`. This commit matches the `clientInfo.cl` field in the captured NetLogs.
- **BoringSSL** `7968531b8f882e3ab4c38fac8d8674231f40442e` and **QUICHE** `ac027f3065b8dcdf268386040785a5dc759f79a9`, both from `DEPS` at the tag ([C64]).
- Linux kernel **v7.0**.
- Network: home Wi-Fi, NAT, IPv4-only, no proxy and no VPN.
- **Caveat on the observations.** All NetLogs were captured with **Google Chrome for Testing (CfT)** 159.0.8154.112, run headless. CfT is not `GOOGLE_CHROME_BRANDING`, so it applies `fieldtrial_testing_config.json` by default ([C3]). That one fact explains the "preloaded" QUIC hint (step 3). Stable branded Chrome would not do this on a fresh profile unless its Finch seed carries the same study, and that is [unknown].
- Observation files: `netlog-story-{cold,warm,tcp}.txt`, `netlog-requests-cold.txt`, `http-tls-2026-12-26.txt`, plus my two new files, `transport-quic-hint-ab-2026-12-26.txt` (O-AB) and `transport-tls-2026-12-26.txt` (O-TLS). Times are in ms relative to `REQUEST_ALIVE` for `https://google.com/`.

## Causal steps

### A. Before the request: hints, preconnects, job setup

1. Before the navigation request exists, Chrome opens preconnect stream controllers (`is_preconnect: true`): two to `https://www.google.com/` at −22 and −7 ms, and one to `https://google.com/` at −3 ms. The active field-trial list includes `PreconnectToSearchDesktop` and `DsePreload2` [observed]. What triggers them belongs to the navigation note.
2. For a preconnect, the JobController creates a single `PRECONNECT` job. If an alternative service is known and no QUIC session exists, that job targets the QUIC alternative [code] ([C14]). The −22 ms preconnect therefore opened QUIC session #56 to `www.google.com` at −18 ms. Its peer was 142.251.157.119 [observed] (O-AB).
3. **Where the infinite QUIC hint comes from.** `HttpServerProperties` calls `MaybeProcessQuicHints()` in its constructor [code] ([C6]). If the `ConfigureQuicHints` feature is on, that function parses the `quic_hints` parameter as `host,port,alt_port` triples into `known_alternative_service_map_` [code] ([C7], [C4]). `ConfigureQuicHints` is disabled by default [code] ([C4]). When no learned Alt-Svc entry exists, `GetAlternativeServiceInfosInternal` returns the known hint with expiry `base::Time::Max()` [code] ([C8]). Formatted as a date, that maximum is `293878-01-10` [observed]. The CfT testing config contains study **`IncreaseHttp3Usage`**, experiment `EnabledWithConfigureMinimalQuicHintsWithOriginFrame`. Its parameters are `quic_hints: "google.com,443,443,www.google.com,443,443"` and `quic_options: "ORIG"`, and it enables `ConfigureQuicHints` and `TryQuicByDefault` [code] ([C1]).
   - In the NetLog, only `google.com` and `www.google.com` received the infinite hint. Other Google hosts got `dns_alpn_h3` jobs instead [observed] (O-AB).
   - A/B check: the same binary with a fresh profile and `--disable-field-trial-config` showed no `ALT_SVC_FOUND` for `google.com`. It created a `dns_alpn_h3` job and finished on h2 [observed] (O-AB).
   - Ruled out:
     - `try_quic_by_default_` ([C9]) would hint every HTTPS origin, and `update.googleapis.com` got no hint [observed]. On desktop, `TryQuicByDefault` only supplies the QUIC connection option `ORIG` ([C11], [C5]).
     - `--origin-to-force-quic-on` would put QUIC on the *main* job and suppress the alternative job [code] ([C15]).
     - The hint is not an `HttpServerProperties` default; it needs the feature ([C4]).
4. The main request at +1 ms gets `ALT_SVC_FOUND quic google.com:443`. `JobController` then creates a `MAIN` job (TCP) and an `ALTERNATIVE` job (QUIC) [code] ([C12], [C15]). `HappyEyeballsV3` is off by default ([C30]), so the request does not take the `HttpStreamPool` path at L949–954 [code].
5. The `dns_alpn_h3` job needs `use_dns_https_svcb_alpn` (default `true` [code] ([C23])), an HTTPS scheme, a direct connection and QUIC enabled [code] ([C13]). When the alternative job targets the same endpoint, `ClearInappropriateJobs` drops the DNS job [code] ([C17]).
6. The main job is blocked while a QUIC job runs [code] ([C16]). The QUIC job reports how long the main job should wait ([C20]). `GetTimeDelayForWaitingJob` returns zero if QUIC has never worked on this network [code] ([C21]). The log shows `HTTP_STREAM_JOB_DELAYED delay=0` at +3 ms, so TCP and QUIC actually race from the start [observed].

### B. Racing, pooling, picking a winner

7. QUIC session #75 to `google.com` started at +3 ms toward 142.250.75.174 [observed]. Both QUIC and TCP connect attempts to IPv6 addresses failed at once with `ERR_ADDRESS_UNREACHABLE` [observed] (O-AB).
8. At +69 ms, session #56 (`www.google.com`) received an HTTP/3 **ORIGIN frame** whose origins include `https://google.com` [observed]. QUICHE defines the frame as type `0xC` [code] ([Q2]). The ORIGIN experiment tag is `ORIG` [code] ([Q1]). Chrome sent `google_connection_options ORIG,NOIP,ECCP` [observed]. `NOIP` comes from testing-config study `IgnoreIPMatching` [code] ([C2], [C63]).
9. Pooling is not re-checked while an attempt is in flight. When #75's handshake finished (+167 ms), `QuicSessionAttempt` called `HasMatchingIpSession` [code] ([C25]). That check accepts an active session if its certificate can serve the host *and* either the IP matches, or the session's received ORIGIN set contains the destination, or `NOIP` was negotiated [code] ([C26]). It logged `QUIC_SESSION_POOL_POOLED_WITH_DIFFERENT_IP_SESSION → #56` and closed #75 with QUIC error 62, "An active session exists for the given IP." [observed]. So the `google.com` request went over the `www.google.com` connection. It only did so after a full, wasted handshake to `google.com`.
10. The alternative job was bound at +168 ms and the main TCP job was `CANCELLED` [observed]. If the alternative job wins on the default network and no DNS job exists, `OrphanUnboundJob` cancels the main job [code] ([C18]). If the main job wins, the QUIC jobs are orphaned and run on, so that a failure can be recorded. A failed alternative is marked broken only if the main job succeeded [code] ([C19]).
11. The redirect target `www.google.com` (+535 ms) logged `QUIC_SESSION_POOL_USE_EXISTING_SESSION #56` [observed] ([C27]). One UDP connection carried the preconnect, the 301, the HTML and later subresources [observed].
12. HTTP/2 has the same kind of pooling. `FindAvailableSession` can return a session for another host "from IP pool" ([C28]). `SpdySession::CanPool` requires a clean certificate status, a name match for the new host, no client-certificate conflict, a PKP pass and a CT pass [code] ([C29]). In the TCP run, `www.google.com` reused its own preconnected session (`HTTP2_SESSION_POOL_FOUND_EXISTING_SESSION`) [observed].

### C. TCP path (`--disable-quic` run): Chrome's connection-attempt logic

13. `kHappyEyeballsV2` is enabled by default except in Cronet, and `kHappyEyeballsV3` is disabled [code] ([C30]). With HEv2 on, `SSLConnectJob::DoTransportConnect` creates a **`TcpConnectJob`**, not the old `TransportConnectJob` [code] ([C31]). `TcpConnectJob` starts connecting from partial DNS results and claims to implement "Happy Eyeballs v2 (and v3)" connection behavior [code] ([C32]).
14. A single "first" connector starts with `prefer_ipv6 = true` [code] ([C35]). A 300 ms slow timer (`kIPv6FallbackTime`) starts once that connector is trying an address. If the timer fires, `OnSlow` logs `TCP_CONNECT_JOB_CREATE_SECOND_CONNECTOR` and splits the work into IPv6 and IPv4 connectors [code] ([C32], [C33], [C34]). The RTT-based variant (`kIPv6FallbackBasedOnRTT`) is disabled by default [code] ([C34]).
15. Observed:
    - `connect()` to `[2a00:…]:443` failed synchronously with errno 101 at +61 ms, and the same "first" connector moved straight to 142.250.75.174:443. TCP connected at +165 ms (104 ms) [observed].
    - No second connector was needed for this socket. `CREATE_SECOND_CONNECTOR` appears only on an unrelated later job (+1780 ms) [observed].
    - The address list contained an AAAA record although the resolver had logged `ipv6_available: false` [observed]. Why getaddrinfo still returned AAAA belongs to the DNS note.
16. RFC 8305 asks for staggered (not simultaneous) attempts with a "Connection Attempt Delay" of 250 ms recommended, and cancellation of the losers once one succeeds [spec] ([S8305-5]). The HEv3 draft (-06) adds SVCB/HTTPS-aware grouping and assumes QUIC is preferred over TCP. It recommends a 25 ms Resolution Delay, a 250 ms attempt delay, a 100 ms minimum and a 2 s maximum [spec] ([SHE3-3], [SHE3-10]). Chrome 159 uses 300 ms, and its TCP-versus-QUIC race lives in `JobController`, not in an HEv3 attempt manager. Chrome's design therefore differs from both documents [code] ([C32], [C12]).

### D. Kernel overview (Linux v7.0; abbreviated)

17. TCP: `connect(2)` → `__sys_connect` ([K1]) → `__inet_stream_connect` → `sk->sk_prot->connect` ([K2]) → `tcp_v4_connect`. That function looks up the route with `ip_route_connect` and returns `-ENETUNREACH` when there is no route ([K3]), then calls `tcp_connect`. `tcp_connect` builds a `TCPHDR_SYN` skb and sends it via `tcp_transmit_skb` ([K4]). `__tcp_transmit_skb` calls `icsk_af_ops->queue_xmit` = `ip_queue_xmit` ([K5], [K6]). From there: `ip_finish_output2` → `neigh_output` (cached link-layer header, or neighbour resolution, which is ARP for IPv4) ([K7], [K8]) → `__dev_queue_xmit` → qdisc `enqueue` ([K9]) → `netdev_start_xmit` into the driver ([K10]) [code].
18. The IPv6 failure: `tcp_v6_connect` fails at `ip6_dst_lookup_flow` ([K11]). With no global IPv6 route, the lookup yields `-ENETUNREACH` (OUTNOROUTES accounting at [K12]) before any packet is built, which explains the 0 ms errno 101 [code].
19. QUIC: Chrome writes each datagram with `sendto()` ([C38]) → `__sys_sendto` ([K13]) → `udp_sendmsg` ([K14]). The kernel supports `UDP_SEGMENT` and GSO in `udp_send_skb` ([K14]), but Chrome's writer reports `IsBatchMode() == false` and has no `UDP_SEGMENT` code path [code] ([C40], [C38]).
    - Receive side: batched `recvmmsg()` is used (`kQuicUseReadMultiple` is on by default on Linux) ([C37], [C39]). UDP GRO is off by default ([C39]).
    - ECN: Chrome sets `IP_RECVTOS`/`IPV6_RECVTCLASS` during QUIC socket setup ([C36], [C41]), and its writer reports `SupportsEcn() == true` ([C40]) [code].
    - Datagrams are 1250 bytes, with `max_udp_payload_size 1472` [observed].
20. Below the driver: an `iwlwifi`-class driver hands 802.11 data frames, protected by WPA2/WPA3 CCMP/GCMP keys from the 4-way handshake, to the radio. The access point bridges them to the NAT router, which rewrites the source address and port [illustration]. Pointers: `drivers/net/wireless/intel/iwlwifi/` in the kernel tree; IEEE 802.11-2020 §12.

### E. Byte-level timeline and round trips

21. QUIC's first flight:
    - The client Initial carries a ClientHello of about 1.9 KB. That is large because of the hybrid key share: X25519MLKEM768 is 1216 bytes, of which 1184 are ML-KEM and 32 are X25519 [spec] ([SKEM-4.1]).
    - The ClientHello therefore spans **two** padded 1250-byte Initial datagrams [observed]. RFC 9000 requires client Initial datagrams of at least 1200 bytes [spec] ([S9000-14.1]), and before validation a server may send only 3× what it received [spec] ([S9000-8.1]).
    - The server key share is 1120 bytes, 1088 for ML-KEM plus 32 for X25519 [spec] ([SKEM-4.2]), and matches the observed 1120 bytes [observed].
    - Chrome configured CUBIC with an initial window of 32 packets and pacing [observed]. RFC 9002 recommends 10 × max_datagram_size [spec] ([S9002-7.2]).
22. Illustrative budget, with RTT = R and server think time = S, ignoring loss [illustration]:
    - **QUIC 1-RTT:** at t=0 the client sends Initial(CH). At t≈R it receives Initial(SH) + Handshake(EE, Cert, CV, Fin). It then sends Handshake(Fin) and 1-RTT(HEADERS) together, so the request leaves at about **1R** ([S9000-7], [S9001-4]). Response headers arrive at about 2R + S.
    - **TCP + TLS 1.3:** the SYN/SYN-ACK takes R ([S9293-3.5]), then CH → SH…Fin takes another R ([S8446-2]). The request leaves at about **2R** and the response arrives at about 3R + S.
23. Tied to the observations:
    - Path to 142.250.75.174: QUIC #75 got its first server packet after 103 ms and TCP connected in 104 ms, so R ≈ 100 ms. TCP reached "request sent" at +327 ms, which is 266 ms after the attempt began ≈ 2.6R. QUIC #75 completed its handshake 164 ms after its first packet ≈ 1.6R [observed].
    - Path to 142.251.157.119 (#56): R ≈ 41 ms, handshake complete about 86 ms after the first Initial [observed]. Why #56 needed more than 1R is [unknown]. A second server flight limited by anti-amplification is plausible but not shown.
    - Server think time for the 301 was large: 364 ms over QUIC (+168 → +532) and 437 ms over TCP (+327 → +764) [observed].
24. Resumption and 0-RTT:
    - TLS 1.3 resumption uses PSKs from NewSessionTicket. Optional 0-RTT early data is replayable [spec] ([S8446-2.2], [S8446-4.6.1], [S8446-8]). For QUIC, see RFC 9001 §4.5–4.6 [spec] ([S9001-4.6]).
    - Google's TCP TLS server issues tickets with a 172800 s lifetime hint and `max_early_data 14336`, and `openssl -sess_in` shows "Reused" [observed] (O-TLS).
    - Chrome keeps QUIC session tickets in an in-memory `QuicClientSessionCache` ([C61], [Q3]), so a new browser process starts cold. The warm run (new process, same profile) logged `QUIC_SESSION_ZERO_RTT_STATE NotAttempted`, like the cold run [observed].
    - TLS-over-TCP early data is off by default (`kEnableTLS13EarlyData` disabled), unless the policy `TLS13EarlyDataEnabled` is set [code] ([C59], [C60]).
    - The 0-RTT state is logged once the handshake completes [code] ([C58]). Within one process, a second QUIC connection to Google could attempt 0-RTT [code] ([C61]). A second TCP connection could resume but would not send early data [code] ([C59]).

### F. TLS details: groups, trust anchor IDs, verification, ALPS

25. Groups:
    - Chrome sets groups and key shares through `SSL_set1_group_ids` and `SSL_set1_client_key_shares` [code] ([C42]).
    - The ClientHello offered GREASE, `0x11ec`, `0x001d`, `0x0017` and `0x0018`, with key shares for `0x11ec` and X25519 [observed] (O-TLS).
    - `SSL_GROUP_X25519_MLKEM768` is `0x11ec` in BoringSSL [code] ([B1]), and the draft registers 4588 (0x11EC) [spec] ([SKEM-7.1]).
    - `openssl -groups X25519` still succeeds, so classical-only clients work [observed].
26. Other ClientHello extensions:
    - ECH: there is no ECHConfig for google.com, so Chrome sends a GREASE ECH extension (`0xfe0d`) in opportunistic mode [code] ([C45]). `encrypted_client_hello: false` [observed]. RFC 9849 is the ECH spec cited by BoringSSL ([B2]).
    - Chrome permutes extension order [code] ([C44]).
    - Codepoint `0x12e0` (4832) is BoringSSL's experimental `server_padding` extension. It is "not an IANA defined extension number" [code] ([B2], [B3]). The client requests it, and the NetLog shows `received_server_padding: true` [observed].
27. **Trust Anchor IDs (draft-ietf-tls-trust-anchor-ids-08).**
    - A trust anchor ID is a relative OID under an IANA Private Enterprise Number, written in dotted form. A client sends `trust_anchors` (extension 51764 = `0xca34`) listing the anchors it trusts. The server can select a matching certification path, and in EncryptedExtensions it lists the IDs it can serve, in preference order, for recovery [spec] ([STAI-4], [STAI-5.1], [STAI-5.6]).
    - "Intermediate elision" is a stated use case. Relying parties pre-load intermediates as short-lived trust anchors so that servers can send shorter paths [spec] ([STAI-9.5]).
    - In Chrome, `kTLSTrustAnchorIDs` is enabled by default ([C62]). `SSLConnectJob` passes all compiled-in IDs ([C46], [C47], [C49]). `SSLClientSocketImpl` sends them with `SSL_set1_requested_trust_anchors` and logs `SSL_CLIENT_TRUST_ANCHOR_IDS_LIST` ([C44]). BoringSSL defines `TLSEXT_TYPE_trust_anchors 0xca34` with a TODO to switch to the final codepoint [code] ([B2]).
28. **Which OIDs.** `11129` is Google's PEN, so `11129.9.x` is `1.3.6.1.4.1.11129.9.x`. In the Chrome Root Store at the tag, `11129.9.1` = **GTS Root R1** ([C50]). `11129.9.6` = **WR2**, an intermediate listed under `additional_certs` with `tls_trust_anchor: true`, `enforce_anchor_expiry` and `crs_root_id 36` ([C51]). Chrome loads such entries as trust anchors [code] ([C48]). The WR2 SHA-256 served by Google matches the root-store entry [observed] (O-TLS).
29. What the server did with them [observed] (O-TLS):
    - **Over QUIC**, EncryptedExtensions carried `trust_anchors = [11129.9.6, 11129.9.1]`. The CompressedCertificate (brotli, 1446 bytes) decompresses to 2195 bytes, which is exactly one CertificateEntry: the 2182-byte leaf plus an empty 4-byte `trust_anchors` extension. Google sent the leaf **without WR2 or the cross-sign** and relied on Chrome trusting WR2 directly.
    - **Over TCP**, the same ClientHello extension got no `trust_anchors` in EncryptedExtensions, and a 4878-byte, three-certificate chain (leaf, WR2, GTS Root R1 cross-signed by GlobalSign).
    - Why the two front ends differ is [unknown].
30. Verification on Linux:
    - Linux builds are `chrome_root_store_only` ([C52]). The system trust store is the Chrome Root Store plus NSS, the latter for locally added anchors ([C53]) [code].
    - The builtin verifier checks SCTs against the CT policy and adds `kCtRequirementsNotMet` when the requirements fail [code] ([C54]).
    - Policy: certificates valid for 180 days or less need 2 embedded SCTs from diverse operators, longer ones need 3 [code] ([C55]). The leaf is valid for 84 days and embeds 2 SCTs [observed] (O-TLS).
    - QUIC logged `QUIC_SESSION_CERTIFICATE_VERIFIED` at +68 ms [observed].
31. **ALPS and ACCEPT_CH.**
    - Chrome adds ALPS (`application_settings`, new codepoint 17613 = `0x44cd` [code] ([B2])) per ALPN protocol [code] ([C43]). The server's EncryptedExtensions carried an ALPS payload that *is* an ACCEPT_CH frame: HTTP/2 frame type `0x89`, and HTTP/3 `ACCEPT_CH = 0x89` [code] ([Q2]). The payload names the origin and `Sec-CH-UA-Arch, …, Full-Version-List` [observed].
    - The client also sends its own ALPS in a client EncryptedExtensions message [observed] (O-TLS). ALPS is a declaration and not a negotiation, and client settings must not depend on the server's [spec] ([SALPS-3]).
    - ACCEPT_CH frames exist so that Client Hint preferences are known *before the first request* [spec] ([SACH-4]).
    - Chrome parses ALPS into `HTTP2_SESSION_RECV_ACCEPT_CH` ([C56]) and `QUIC_ACCEPT_CH_FRAME_RECEIVED` ([C57]) [code]. That is why the first `GET /` already carried `sec-ch-ua*` headers [observed].

### G. Response bytes

32. Over QUIC stream 4, the client sent `HEADERS :authority google.com :path /` with priority `u=0, i` at +168 ms. At +532 ms the `:status 301` headers arrived [observed]. The NetLog prints this as "HTTP/1.1 301"; see "Misleading shortcuts".
33. Chrome stores `alt-svc: h3=":443"; ma=2592000` through `ProcessAlternativeServices` → `SetAlternativeServices` [code] ([C24]). `ma` is a freshness lifetime in seconds [spec] ([S7838-3.1]). The learned entry takes precedence over the known hint because `server_info_map_` is consulted first [code] ([C8]). That is why `www.google.com` shows `expires 2027-01-25` (+30 days) from +535 ms [observed].
34. The 301 is cacheable: `cache-control: public, max-age=2592000` [observed]. `max-age` sets freshness ([S9111-4.2.1]), and 301 is heuristically cacheable anyway ([S9110-15.4.2]) [spec]. In the warm run, `HTTP_CACHE_READ_INFO` → `URL_REQUEST_REDIRECTED` happened within 1 ms with no network round trip [observed].

## What can overlap and what can disappear

- **Overlap:**
  - Preconnects (step 1) overlap typing and the navigation.
  - The TCP and QUIC jobs race from +3 ms (step 6).
  - DNS and TCP connects overlap inside `TcpConnectJob` (step 13).
  - The `/async/folae` request was sent on #56 at +69 ms, before the main request [observed].
- **Disappear:**
  - Whole connections: the `google.com` QUIC handshake was discarded in favor of the pooled `www.google.com` session (step 9).
  - The 301 network trip, through the HTTP cache (step 34).
  - Full handshakes, through resumption, but only within one process for QUIC (step 24).
  - The intermediate certificate, through trust-anchor elision (step 29).
  - TCP entirely, when QUIC wins.

## Alternatives

- **QUIC blocked** (UDP/443 dropped):
  - The alternative job fails while TCP succeeds, so the alternative service is marked broken [code] ([C19]).
  - Later requests in this network context run only TCP, with HTTP/2 multiplexed over one TLS-over-TCP connection [spec] ([S9113-9.1.1]).
  - `--disable-quic` reproduces the TCP path [observed].
- **First visit without a hint** (stable Chrome, a fresh profile, no Finch study):
  - A DNS HTTPS RR with `alpn="h2,h3"` lets the `dns_alpn_h3` job try QUIC immediately [code] ([C13], [C22]). RFC 9460 §7.1.2 allows parallel TLS and QUIC attempts from one ALPN set [spec] ([S9460-7.1.2]).
  - In this environment Chrome used the getaddrinfo system task (`tasks:[0]`), which cannot return HTTPS RRs. The DNS job therefore failed with no h3 ALPN and the page loaded over h2 [observed] (O-AB). `dig` shows the RR exists [observed] (`dns-2026-12-26.txt`).
- **IPv6 networks:**
  - A global IPv6 route would let the IPv6-first connector succeed.
  - After 300 ms without success, IPv4 races in parallel (step 14).
  - QUIC would use the AAAA address. QUIC sessions are pooled by IP and by ORIGIN, regardless of address family [code] ([C26]).
- **Proxy/VPN:**
  - A proxy disables the DNS-ALPN job (direct connections only) and the HEv3 path [code] ([C13], [C12]). It moves DNS and TCP to the proxy.
  - A full-tunnel VPN keeps the same Chrome logic but changes the routes, MTU and RTTs [illustration].
- **ECH-capable origins:**
  - An HTTPS RR `ech=` parameter would replace GREASE with a real ECHConfigList ([C45]).
  - `TcpConnectJob` waits for HTTPS records when ECH is possible ([C32]) [code].
  - google.com publishes no `ech` parameter [observed] (`dns-2026-12-26.txt`).

## Google-side boundary

### (a) Observed externally, for this request [observed]

- Two connected front-end addresses:
  - 142.250.75.174 (`google.com`), RTT ≈ 100 ms.
  - 142.251.157.119 (`www.google.com` session #56), RTT ≈ 41 ms.
  - `www.google.com` resolved to 16 addresses in the warm run.
- Responses:
  - `server: gws`.
  - `alt-svc: h3=":443"; ma=2592000,h3-29=":443"; ma=2592000`.
  - A 301 with `max-age=2592000` and no `Strict-Transport-Security`.
  - Think time of 364–437 ms.
- TLS/QUIC behavior:
  - TLS 1.3 with X25519MLKEM768 and ECDSA P-256.
  - Leaf `*.google.com` ← WR2 ← GTS Root R1, sent in full over TCP and elided over QUIC.
  - ALPS with ACCEPT_CH; an ORIGIN frame listing Google origins.
  - Server transport parameters `max_idle_timeout 240000` and `initial_max_data 196608`, with versions `00000001,aa8adaaa,ff00001d`.
  - Session tickets that allow 14336 bytes of early data.

### (b) What Google documents about its serving infrastructure in general [doc]

- *Google infrastructure security design overview* (last updated June 2024) ([D1]):
  - Internet-facing services register with the **Google Front End (GFE)**. The GFE ensures "all TLS connections are terminated with correct certificates", forwards requests to backends over Google's RPC security protocol, and applies DoS protection that reports to a central DoS service.
  - Traffic passes "several layers of hardware and software load balancers".
  - The infrastructure lives in a private IP address space, and only a subset of machines face the internet.
- *Encryption in transit in Google Cloud* (April 2025) ([D2]):
  - "GFE points of presence exist around the globe with paths that are advertised using unicast or Anycast".
  - The GFE terminates HTTP(S), TCP and TLS, and "TLS in the GFE is implemented with BoringSSL".
  - GFE-to-service hops use ALTS, with PSP encryption on SmartNICs where available.
- *Maglev* (NSDI 2016) ([D3]): Google's software network load balancer runs on commodity Linux servers. Routers spread packets to Maglevs with ECMP. Maglev uses consistent hashing and connection tracking, and has served Google traffic since 2008.
- *Espresso* (SIGCOMM 2017) ([D4]): Google's SDN peering edge uses commodity switches plus host-based routing and packet processing, and "serves over 22% of Google's traffic to the Internet" (as of the paper).
- Limit of my reading: for Maglev and Espresso I read only the abstracts on the publication pages. I could not extract text from the PDFs in this environment.
- **These documents describe general architecture. None of them traces this request, and none says that `google.com` traffic took any particular component.**

### (c) Unknown for this request [unknown]

- Which machine, PoP, metro or cluster terminated each connection.
- Whether 142.250.75.174 and 142.251.157.119 are anycast or unicast, and whether Maglev, Espresso or another load balancer was on the path.
- What "gws" is internally. Google's public documents above do not define the `server: gws` token.
- Hops after TLS termination, and whether ALTS was used on them for this request.
- Whether the 301 came from a cache or was computed, and why it took about 400 ms.
- Why the TCP front end ignored trust anchor IDs while QUIC used them.
- What the experimental `server_padding` extension measures.
- Why the cause is unknowable from outside: the TLS/QUIC connection ends at Google's edge, response headers name no hop, and the IP address does not say where the machine is. The public documents are written about the general architecture, not about individual requests.

## Misleading shortcuts

- "Chrome preloads QUIC for Google." Chrome for Testing applies a *test* field-trial config ([C1], [C3]). Branded stable Chrome on a fresh profile does not, unless its Finch seed contains the same study.
- "The `google.com` request used the `google.com` connection." It rode the `www.google.com` connection through ORIGIN-frame pooling, after a discarded handshake (step 9).
- "NetLog says HTTP/1.1 301." The response came over HTTP/3. Chrome converts response headers to an HTTP/1.1-style status line for logging (`HTTP_TRANSACTION_READ_RESPONSE_HEADERS`) [observed].
- "QUIC is always 1 RTT." The post-quantum ClientHello takes two datagrams, and the measured handshakes took about 1.6–2 R.
- "Happy Eyeballs means 250 ms." Chrome uses 300 ms, and errno 101 skips the wait entirely.
- "No HSTS header means plain HTTP is possible." The omnibox already chose `https`. HSTS is outside this note.
- "Cert chain = what openssl shows." Chrome over QUIC received the leaf only.

## Inspectable and variable events

- Flags:
  - `--disable-quic`, the TCP run.
  - `--disable-field-trial-config`, which removes the hint in CfT (O-AB).
  - `--enable-field-trial-config`, which applies the hint in branded Chrome ([C3]).
  - `--force-fieldtrials=IncreaseHttp3Usage/EnabledWithConfigureMinimalQuicHintsWithOriginFrame` combined with `--force-fieldtrial-params` (untested).
  - `--origin-to-force-quic-on=google.com:443`.
  - `--log-net-log=FILE --net-log-capture-mode=Default`.
- Pages:
  - `chrome://net-internals/#sockets`.
  - `chrome://net-internals/#quic`: sessions, `ip pooled` closes.
  - `chrome://net-internals/#http2`.
  - `chrome://net-internals/#alt-svc`: hints and broken entries.
  - `chrome://net-export`, then the NetLog viewer: `HTTP_STREAM_JOB_CONTROLLER`, `TCP_CONNECT_JOB_*`, `QUIC_SESSION_ORIGIN_FRAME_RECEIVED`, `QUIC_SESSION_POOL_POOLED_WITH_DIFFERENT_IP_SESSION`, `SSL_CLIENT_TRUST_ANCHOR_IDS_LIST`, `QUIC_SESSION_ZERO_RTT_STATE`.
  - `chrome://version/?show-variations-cmd`.
- Commands:
  - `openssl s_client -connect google.com:443 -groups X25519MLKEM768:X25519 -alpn h2 -showcerts`.
  - `openssl s_client … -sess_out s.pem` and then `-sess_in s.pem`.
  - `dig google.com HTTPS`.
  - `ip -6 route show default`, which explains errno 101.
  - `curl --http3`. It needs an HTTP/3-enabled build; the local curl 8.18.0 lacks one [observed].
  - `ss -uapn` to see Chrome's connected UDP sockets.
- Variables: RTT per front-end IP, the active Finch study, QUIC reachability, and IPv6 availability.

## Unknowns

- Whether stable Google Chrome 159 receives `IncreaseHttp3Usage`, `IgnoreIPMatching` or a similar study from Finch.
- Why the extra round trip in #56's handshake.
- The Google-side items in (c).
- The full Maglev and Espresso text, not just the abstracts.
- Whether Chrome implements the TAI recovery retry at this tag. I found no retry path in `ssl_connect_job.cc`, though a comment in `ssl_config_service.cc` mentions "the retry flow" ([C47]).

## Sources

Chromium @ `159.0.8154.112` (base `https://github.com/chromium/chromium/blob/159.0.8154.112/`):

[C1]: https://github.com/chromium/chromium/blob/159.0.8154.112/testing/variations/fieldtrial_testing_config.json#L11732-L11755
[C2]: https://github.com/chromium/chromium/blob/159.0.8154.112/testing/variations/fieldtrial_testing_config.json#L11637-L11660
[C3]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/variations/service/variations_field_trial_creator.cc#L133-L157
[C4]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L950-L960
[C5]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L971-L985
[C6]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_server_properties.cc#L172-L173
[C7]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_server_properties.cc#L363-L458
[C8]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_server_properties.cc#L824-L894
[C9]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_server_properties.cc#L945-L962
[C11]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool.cc#L2535-L2543
[C12]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L944-L954
[C13]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L963-L975
[C14]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L976-L1027
[C15]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L1073-L1120
[C16]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L1122-L1137
[C17]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L1150-L1174
[C18]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L1176-L1260
[C19]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job_controller.cc#L1302-L1347
[C20]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory_job.cc#L915-L924
[C21]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool.cc#L1677-L1699
[C22]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool_direct_job.cc#L270-L291
[C23]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_network_session.h#L164-L165
[C24]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/http_stream_factory.cc#L130-L149
[C25]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_attempt.cc#L470-L509
[C26]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool.cc#L1793-L1870
[C27]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool.cc#L314-L320
[C28]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/spdy/spdy_session_pool.cc#L236-L283
[C29]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/spdy/spdy_session.cc#L723-L763
[C30]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L126-L136
[C31]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/ssl_connect_job.cc#L248-L286
[C32]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/tcp_connect_job.h#L41-L85
[C33]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/tcp_connect_job.cc#L443-L528
[C34]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/tcp_connect_job.cc#L573-L610
[C35]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/tcp_connect_job.h#L208-L211
[C36]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/udp_socket_posix.cc#L775-L802
[C37]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/udp_socket_posix.cc#L1193-L1194
[C38]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/udp_socket_posix.cc#L1418-L1419
[C39]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L935-L948
[C40]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_chromium_packet_writer.cc#L299-L305
[C41]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool.cc#L1296-L1316
[C42]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/ssl_client_socket_impl.cc#L700-L710
[C43]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/ssl_client_socket_impl.cc#L815-L836
[C44]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/ssl_client_socket_impl.cc#L864-L885
[C45]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/ssl_client_socket_impl.cc#L1825-L1847
[C46]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/socket/ssl_connect_job.cc#L422-L424
[C47]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/ssl/ssl_config_service.cc#L82-L103
[C48]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/cert/internal/trust_store_chrome.cc#L260-L274
[C49]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/cert/internal/trust_store_chrome.cc#L718-L732
[C50]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/data/ssl/chrome_root_store/root_store.textproto#L304-L309
[C51]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/data/ssl/chrome_root_store/root_store.textproto#L1671-L1679
[C52]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/features.gni#L68-L70
[C53]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/cert/internal/system_trust_store.cc#L250-L256
[C54]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/cert/cert_verify_proc_builtin.cc#L783-L796
[C55]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/certificate_transparency/chrome_ct_policy_enforcer.cc#L307-L327
[C56]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/spdy/spdy_session.cc#L936-L980
[C57]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_chromium_client_session.cc#L1317-L1335
[C58]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_chromium_client_session.cc#L2000-L2002
[C59]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L205
[C60]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/system_network_context_manager.cc#L1227-L1235
[C61]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/quic/quic_session_pool.cc#L3036-L3044
[C62]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L793
[C63]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L987-L997
[C64]: https://github.com/chromium/chromium/blob/159.0.8154.112/DEPS#L345-L447

- C1–C64 above: `C1` IncreaseHttp3Usage · `C2` IgnoreIPMatching · `C3` testing-config gating · `C4`/`C5`/`C63` features · `C6`–`C9` HttpServerProperties hints · `C11` QUIC connection options · `C12`–`C19` JobController · `C20`/`C21` main-job delay · `C22` DNS-ALPN check · `C24` Alt-Svc processing · `C25`–`C27` QUIC pooling · `C28`/`C29` H2 pooling · `C30`–`C35` TcpConnectJob/HEv2 · `C36`–`C41` UDP · `C42`–`C47` TLS config · `C48`–`C55` root store, verifier and CT · `C56`/`C57` ALPS · `C58`–`C61` 0-RTT · `C64` DEPS (`boringssl_revision` L345, `quiche_revision` L447).

BoringSSL @ `7968531b8f882e3ab4c38fac8d8674231f40442e`, QUICHE @ `ac027f3065b8dcdf268386040785a5dc759f79a9`:

[B1]: https://github.com/google/boringssl/blob/7968531b8f882e3ab4c38fac8d8674231f40442e/include/openssl/ssl.h#L2732
[B2]: https://github.com/google/boringssl/blob/7968531b8f882e3ab4c38fac8d8674231f40442e/include/openssl/tls1.h#L116-L146
[B3]: https://github.com/google/boringssl/blob/7968531b8f882e3ab4c38fac8d8674231f40442e/include/openssl/ssl.h#L5845-L5870
[Q1]: https://github.com/google/quiche/blob/ac027f3065b8dcdf268386040785a5dc759f79a9/quiche/quic/core/crypto/crypto_protocol.h#L490-L494
[Q2]: https://github.com/google/quiche/blob/ac027f3065b8dcdf268386040785a5dc759f79a9/quiche/quic/core/http/http_frames.h#L31-L34
[Q3]: https://github.com/google/quiche/blob/ac027f3065b8dcdf268386040785a5dc759f79a9/quiche/quic/core/crypto/quic_client_session_cache.h#L22-L24

- `B1` X25519MLKEM768 = 0x11ec · `B2` ALPS 17613, ECH 0xfe0d (RFC 9849), trust_anchors 0xca34, server_padding 4832 · `B3` server padding API · `Q1` NOIP/ORIG tags · `Q2` ORIGIN 0xC, ACCEPT_CH 0x89 · `Q3` in-memory session cache.

Linux v7.0 (`https://github.com/torvalds/linux/blob/v7.0/`):

[K1]: https://github.com/torvalds/linux/blob/v7.0/net/socket.c#L2072-L2095
[K2]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/af_inet.c#L632-L685
[K3]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_ipv4.c#L222-L346
[K4]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c#L4296-L4378
[K5]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/tcp_output.c#L1693-L1694
[K6]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/ip_output.c#L463-L546
[K7]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/ip_output.c#L200-L237
[K8]: https://github.com/torvalds/linux/blob/v7.0/include/net/neighbour.h#L543-L556
[K9]: https://github.com/torvalds/linux/blob/v7.0/net/core/dev.c#L4760-L4819
[K10]: https://github.com/torvalds/linux/blob/v7.0/net/core/dev.c#L3877-L3888
[K11]: https://github.com/torvalds/linux/blob/v7.0/net/ipv6/tcp_ipv6.c#L133-L282
[K12]: https://github.com/torvalds/linux/blob/v7.0/net/ipv6/ip6_output.c#L1217-L1218
[K13]: https://github.com/torvalds/linux/blob/v7.0/net/socket.c#L2171
[K14]: https://github.com/torvalds/linux/blob/v7.0/net/ipv4/udp.c#L1117-L1270

Specifications (sections relied on):

[S9293-3.5]: https://www.rfc-editor.org/rfc/rfc9293#section-3.5
[S8446-2]: https://www.rfc-editor.org/rfc/rfc8446#section-2
[S8446-2.2]: https://www.rfc-editor.org/rfc/rfc8446#section-2.2
[S8446-4.6.1]: https://www.rfc-editor.org/rfc/rfc8446#section-4.6.1
[S8446-8]: https://www.rfc-editor.org/rfc/rfc8446#section-8
[S9000-7]: https://www.rfc-editor.org/rfc/rfc9000#section-7
[S9000-8.1]: https://www.rfc-editor.org/rfc/rfc9000#section-8.1
[S9000-14.1]: https://www.rfc-editor.org/rfc/rfc9000#section-14.1
[S9001-4]: https://www.rfc-editor.org/rfc/rfc9001#section-4
[S9001-4.6]: https://www.rfc-editor.org/rfc/rfc9001#section-4.6
[S9002-7.2]: https://www.rfc-editor.org/rfc/rfc9002#section-7.2
[S9114-3.3]: https://www.rfc-editor.org/rfc/rfc9114#section-3.3
[S9113-9.1.1]: https://www.rfc-editor.org/rfc/rfc9113#section-9.1.1
[S9110-15.4.2]: https://www.rfc-editor.org/rfc/rfc9110#section-15.4.2
[S9111-4.2.1]: https://www.rfc-editor.org/rfc/rfc9111#section-4.2.1
[S7838-3.1]: https://www.rfc-editor.org/rfc/rfc7838#section-3.1
[S9460-7.1.2]: https://www.rfc-editor.org/rfc/rfc9460#section-7.1.2
[S8305-5]: https://www.rfc-editor.org/rfc/rfc8305#section-5
[SKEM-4.1]: https://www.ietf.org/archive/id/draft-ietf-tls-ecdhe-mlkem-05.html#section-4.1
[SKEM-4.2]: https://www.ietf.org/archive/id/draft-ietf-tls-ecdhe-mlkem-05.html#section-4.2
[SKEM-7.1]: https://www.ietf.org/archive/id/draft-ietf-tls-ecdhe-mlkem-05.html#section-7.1
[STAI-4]: https://www.ietf.org/archive/id/draft-ietf-tls-trust-anchor-ids-08.html#section-4
[STAI-5.1]: https://www.ietf.org/archive/id/draft-ietf-tls-trust-anchor-ids-08.html#section-5.1
[STAI-5.6]: https://www.ietf.org/archive/id/draft-ietf-tls-trust-anchor-ids-08.html#section-5.6
[STAI-9.5]: https://www.ietf.org/archive/id/draft-ietf-tls-trust-anchor-ids-08.html#section-9.5
[SHE3-3]: https://www.ietf.org/archive/id/draft-ietf-happy-happyeyeballs-v3-06.html#section-3
[SHE3-10]: https://www.ietf.org/archive/id/draft-ietf-happy-happyeyeballs-v3-06.html#section-10
[SALPS-3]: https://www.ietf.org/archive/id/draft-vvv-tls-alps-01.html#section-3
[SACH-4]: https://www.ietf.org/archive/id/draft-davidben-http-client-hint-reliability-03.html#section-4

- More spec context: RFC 9114 §3.3 (HTTP/3 connection reuse across origins the certificate covers) underlies step 9 ([S9114-3.3]). RFC 9113 §9.1.1 is the HTTP/2 equivalent ([S9113-9.1.1]). RFC 7838 §3.1: `ma` is a max-age in seconds, defaulting to 24 h. RFC 9460 §7.1.2: one ALPN set can drive parallel TLS and QUIC attempts.

Google documents (general architecture only):

[D1]: https://docs.cloud.google.com/docs/security/infrastructure/design
[D2]: https://docs.cloud.google.com/docs/security/encryption-in-transit
[D3]: https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eisenbud
[D4]: https://research.google/pubs/taking-the-edge-off-with-espresso-scale-reliability-and-programmability-for-global-internet-peering/

Observations: `research/journey/observations/` — `netlog-story-cold.txt`, `netlog-story-warm.txt`, `netlog-story-tcp.txt`, `netlog-requests-cold.txt`, `http-tls-2026-12-26.txt`, `dns-2026-12-26.txt`, **`transport-quic-hint-ab-2026-12-26.txt`** (O-AB), **`transport-tls-2026-12-26.txt`** (O-TLS).
