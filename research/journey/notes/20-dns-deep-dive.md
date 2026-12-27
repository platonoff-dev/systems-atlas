# 20 — Name resolution, in depth: `google.com` from Chrome's HostCache to one UDP datagram

## Scope and pinned versions

This note follows one name lookup for `google.com`. It starts at Chrome's network service, goes through glibc and systemd-resolved, and ends at the loopback datagram. It covers one cache hit (Chrome's HostCache) and the cache miss behind it. The omnibox, transport and TLS, the keypress, and rendering are covered in other notes.

| Component | Pin | Where it was read |
|---|---|---|
| Chrome | 159.0.8154.112 (`chrome/VERSION`: 159/0/8154/112) | `github.com/chromium/chromium/blob/159.0.8154.112` |
| glibc | `glibc-2.43` (Ubuntu 2.43-2ubuntu2.9) | sourceware gitweb. **The tag is not on the `bminor/glibc` GitHub mirror** (its newest tag is `glibc-2.42.9000`), so the links use sourceware. |
| systemd | `v259` (Ubuntu 259.9-0ubuntu0.1) | `github.com/systemd/systemd/blob/v259` |
| Linux | `v7.0` (Makefile: 7/0/0) | `github.com/torvalds/linux/blob/v7.0` |
| nss-mdns | `v0.15.1` (only for the stock-Ubuntu alternative; the Ubuntu 26.04 package version was not checked) | `github.com/lathiat/nss-mdns` |

How the evidence was gathered:
- Every line number comes from a raw file downloaded at the pinned tag and searched with `grep -n`.
- Observations are in `observations/dns-resolution-path-2026-12-26.txt` (new) and in the files that were already captured.
- Main path: this machine's `hosts: files mymachines dns`, with resolv.conf in stub mode (`nameserver 127.0.0.53`, `options edns0 trust-ad`, one search domain).
- For the resolved layer, the main path is the reference machine, where resolved forwards to a router or ISP resolver. The way this machine differs (a VPN DNS proxy on loopback) is marked where it matters.

Each claim carries exactly one tag: **[spec] [code] [doc] [observed] [illustration] [unknown]**.

---

## Main path: numbered causal steps

### A. Chrome network service: request, HostCache, task choice

1. **Chrome reads the system DNS config when it starts and on every file change.**
   - `DnsConfigServiceLinux` watches `/etc/resolv.conf`, `/etc/nsswitch.conf` and `/etc/hosts` with `FilePathWatcher` ([dns_config_service_linux.cc:352-383](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L352-L383)). **[code]**
   - Its worker calls `res_ninit` through `ResolvReader` and converts the result in `ConvertResStateToDnsConfig`. It parses nsswitch only if the resolv.conf result is still marked "handled" ([dns_config_service_linux.cc:456-484](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L456-L484)). **[code]**

2. **resolv.conf passes Chrome's option check; `edns0` and `trust-ad` are harmless.**
   - Chrome requires `RES_RECURSE|RES_DEFNAMES|RES_DNSRCH` ([L95-101](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L95-L101)). It rejects only `RES_USEVC|RES_IGNTC|RES_USE_DNSSEC` ([L103-107](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L103-L107)). **[code]**
   - glibc maps `edns0` to `RES_USE_EDNS0` (0x00100000) and `trust-ad` to `RES_TRUSTAD` (0x04000000) ([res_init.c:689-697](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_init.c;hb=glibc-2.43#l689); [resolv.h:110-138](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/resolv.h;hb=glibc-2.43#l110)). Neither bit is in Chrome's reject mask. **[code]**
   - A `res_ninit` probe on this machine printed `options=0x041002c1`, with the three required bits set, the reject mask at 0, and `ns[0]=127.0.0.53:53`. **[observed]**

3. **`mymachines` makes the nsswitch line "incompatible". This is the exact reason the built-in resolver is unused.**
   - `TokenizeService` knows only `files dns mdns mdns4 mdns6 mdns_minimal mdns4_minimal mdns6_minimal myhostname resolve nis`. Any other name, including `mymachines`, becomes `Service::kUnknown` ([nsswitch_reader.cc:156-207](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/nsswitch_reader.cc#L156-L207)). **[code]**
   - `IsNsswitchConfigCompatible` walks the services in order. It returns `false` as soon as it meets `kUnknown` ([dns_config_service_linux.cc:221-224](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L221-L224)), which sets `unhandled_options = true` ([L476-483](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L476-L483)). **[code]**
   - In the walk, `files` (L226-250) passes, then `mymachines` fails, so `dns` is never examined. **[code]**

4. **`DnsClient` then clears the nameservers and declines insecure transactions.**
   - `BuildEffectiveConfig` runs `UpdateConfigForDohUpgrade`. That function returns early when `unhandled_options` is set ([dns_client.cc:65-67](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L65-L67)). `BuildEffectiveConfig` then runs `config.nameservers.clear()` ([L378-380](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L378-L380)). **[code]**
   - `CanUseInsecureDnsTransactions` for `kEnabledBuiltIn` requires `!nameservers.empty() && !unhandled_options` ([L165-169](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L165-L169)). The NetLog `DNS_CONFIG_CHANGED` dict is this effective config plus that boolean ([L335-341](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L335-L341)). **[code]**
   - The result is exactly what the NetLog shows: `nameservers: []`, `unhandled_options: true`, `can_use_insecure_dns_transactions: false`, and `allow_dns_over_https_upgrade: true`. That last value is a config default the upgrade code never acted on. **[observed]**
   - The earlier event (`unhandled_options:false`, `num_hosts:0`) has the shape `BuildEffectiveConfig` produces before any system config arrives, `system_config_.value_or(DnsConfig())` ([L362-368](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L362-L368)). **[code]**
   - Which call produced that first event (probably `SetConfigOverrides` from the stub-resolver prefs) was not proven. **[unknown]**

5. **The built-in client is switched on; the config, not the feature, blocks it.**
   - `kAsyncDns` is `FEATURE_ENABLED_BY_DEFAULT` on Linux ([net/base/features.cc:41-48](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L41-L48)). It seeds the `kBuiltInDnsClientEnabled` pref ([stub_resolver_config_reader.cc:120-139](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/stub_resolver_config_reader.cc#L120-L139), [L193-194](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/stub_resolver_config_reader.cc#L193-L194)). The network service then gets `InsecureDnsMode::kEnabledBuiltIn` ([L451-471](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/stub_resolver_config_reader.cc#L451-L471)). **[code]**
   - The platform-API mode (`kChromeEnableDnsPlatform`) is disabled by default. `IsDnsPlatformSupported()` returns `false` on everything except Android Q+ ([net/base/features.cc:1072-1081](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L1072-L1081)). **[code]**

6. **A request runs a small state machine: IPv6 probe, then job key, then `ResolveLocally`, then the job.**
   - `RequestImpl::Start` sets `STATE_IPV6_REACHABILITY` ([host_resolver_manager_request_impl.cc:98](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_request_impl.cc#L98)). `DoIPv6Reachability` calls `StartIPv6ReachabilityCheck` ([L290-311](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_request_impl.cc#L290-L311)). **[code]**
   - The probe "connects" a UDP socket to `2001:4860:4860::8888` (`kIPv6ProbeAddress`) and caches the result for `kIPv6ProbePeriodMs = 1000` ([host_resolver_manager.cc:157-162](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L157-L162), [L1571-1638](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1571-L1638)). **[code]**
   - `InitializeJobKeyAndIPAddress` starts from {A, AAAA}. It removes AAAA only if `!use_local_ipv6 && !last_ipv6_probe_result_`. `use_local_ipv6` keeps its initial `true` unless the effective config has nameservers or DoH servers ([L823-844](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L823-L844)). **[code]**
   - With the nameservers cleared in step 4, **the probe result is ignored and AAAA is always kept**. Address-family filtering is left to glibc's `AI_ADDRCONFIG` (step 12). **[code]**
   - `kUseDnsHttpsSvcb` is enabled by default ([features.cc:93](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L93)). For `http/https/ws/wss` hosts it adds HTTPS to the query types ([host_resolver_manager.cc:846-855](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L846-L855)). That gives the NetLog's `types=['A','AAAA','HTTPS']`. **[code]**

7. **The HostCache key holds seven fields; with several query types the type field becomes UNSPECIFIED.**
   - `HostCache::Key` holds `host` (a `SchemeHostPort` or a string), `dns_query_type`, `host_resolver_flags`, `host_resolver_source`, `network_anonymization_key`, `secure` and `target_network`. It compares them as one tuple ([host_cache.h:71-111](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.h#L71-L111)). **[code]**
   - `JobKey::ToCacheKey` maps a set of several types to `DnsQueryType::UNSPECIFIED`. It keeps the scheme and port: `https://google.com:443` and `http://google.com:80` are different keys ([host_resolver_manager_job.cc:138-161](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_job.cc#L138-L161)). **[code]**
   - `kSplitHostCacheByNetworkAnonymizationKey` is enabled by default ([features.cc:239-240](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L239-L240)). So the same host typed in a different top-level site context can miss the cache. **[code]**
   - The cache holds 1000 entries, because `enable_built_in_dns = use_blink` defines `ENABLE_BUILT_IN_DNS` ([resolve_context.cc:109-121](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/resolve_context.cc#L109-L121); [net/BUILD.gn:32](https://github.com/chromium/chromium/blob/159.0.8154.112/net/BUILD.gn#L32), [L97-99](https://github.com/chromium/chromium/blob/159.0.8154.112/net/BUILD.gn#L97-L99)). **[code]**

8. **The task sequence for this machine is `[CACHE_LOOKUP, HOSTS, SYSTEM]`. `ResolveLocally` handles the first two synchronously.**
   - `CreateTaskSequence` puts `CACHE_LOOKUP` first and then `HOSTS` ([host_resolver_manager.cc:1449-1453](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1449-L1453)). **[code]**
   - In Automatic mode with no DoH servers, `FallbackFromSecureTransactionPreferred` is true ([dns_client.cc:220-227](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L220-L227)). Insecure DNS is disabled, so no DNS task is pushed. The "no builtin tasks" rule then appends `SYSTEM` ([host_resolver_manager.cc:1374-1379](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1374-L1379), [L1413-1423](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1413-L1423)). **[code]**
   - `ResolveLocally` handles localhost names, then each cache lookup with `MaybeServeFromCache`, then HOSTS ([L860-993](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L860-L993)). **[code]**
   - Chrome **skips its own `/etc/hosts` lookup when the next task is `SYSTEM`**, because getaddrinfo will read the file anyway ([L1176-1181](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1176-L1181)). **[code]**

9. **The cache hit (warm path).**
   - `HostCache::Lookup` is a `std::map::find`. It then rejects the entry if `IsStale` reports `now >= expires` or `network_changes > 0` ([host_cache.cc:765-795](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.cc#L765-L795), [L634-640](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.cc#L634-L640); [host_cache.h:113-126](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.h#L113-L126)). **[code]**
   - `CACHE_LOOKUP` passes `ignore_secure=true`, so both the secure and the insecure entry are checked and the less stale one wins ([host_cache.cc:869-883](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.cc#L869-L883)). **[code]**
   - The NetLog writes `HOST_RESOLVER_MANAGER_CACHE_HIT` twice per hit, once inside `MaybeServeFromCache` ([L1120-1122](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1120-L1122)) and once in `ResolveLocally` ([L951-953](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L951-L953)). **[code]**
   - That is why `netlog-story-tcp.txt` shows two identical hits at +61 ms: `['142.250.75.174', '2a00:1450:4028:80a::200e']`. **[observed]**
   - Stale entries are served only to callers that ask for `STALE_ALLOWED`, through `LookupStale` ([L797-827](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.cc#L797-L827); [host_resolver_manager.cc:1098-1117](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1098-L1117)). **[code]**

10. **The miss: a `HOST_RESOLVER_MANAGER_JOB` runs `HostResolverSystemTask` on a thread-pool thread.**
    - `StartSystemTask` turns {A, AAAA, HTTPS} into `ADDRESS_FAMILY_UNSPECIFIED` ([host_resolver_manager_job.cc:906-929](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_job.cc#L906-L929); [host_resolver.cc:579-590](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver.cc#L579-L590)). **HTTPS is dropped here.** **[code]**
    - `SystemHostResolverCall` sets `ai_family = AF_UNSPEC`, `ai_flags = AI_ADDRCONFIG` and `ai_socktype = SOCK_STREAM`, then calls getaddrinfo. If the answer is all localhost of one family, it retries without `AI_ADDRCONFIG` ([host_resolver_system_task.cc:553-656](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_system_task.cc#L553-L656), flag at [L593](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_system_task.cc#L593)). **[code]**
    - Before each call, `DnsReloaderMaybeReload()` re-runs `res_ninit` if the config generation changed ([dns_reloader.cc:134-137](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_reloader.cc#L134-L137)). **[code]**
    - If the call is slow, the task starts another attempt after `kDnsDefaultUnresponsiveDelay = 6 s`, up to 4 retries ([host_resolver_system_task.h:73-74](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_system_task.h#L73-L74); [.cc:226-236](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_system_task.cc#L226-L236)). **[code]**

### B. glibc 2.43: getaddrinfo, then NSS, then the stub resolver

11. **getaddrinfo loads the `hosts` action list from nsswitch.conf and walks it.**
    - `get_nss_addresses` calls `__nss_database_get(nss_database_hosts, &nip)` ([getaddrinfo.c:614](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l614)). This reloads nsswitch.conf if it changed ([nss_database.c:466](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/nss_database.c;hb=glibc-2.43#l466)). **[code]**
    - For `PF_UNSPEC` it calls each module's `gethostbyname4_r` with **`ttlp = NULL`**, so the DNS TTL is thrown away at this layer ([getaddrinfo.c:647-659](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l647)). **[code]**
    - `nss_next_action` decides between return and continue ([L831-841](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l831)). **[code]**

12. **`AI_ADDRCONFIG` keeps AAAA on this machine.**
    - `__check_pf` dumps the addresses over netlink. It narrows the family only when exactly one of IPv4 or IPv6 is present ([getaddrinfo.c:2326-2352](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l2326)). Any non-loopback IPv6 address counts as present, including ULA and VPN addresses ([check_pf.c:212-213](https://sourceware.org/git/?p=glibc.git;a=blob;f=sysdeps/unix/sysv/linux/check_pf.c;hb=glibc-2.43#l212)). **[code]**
    - strace shows the `RTM_GETADDR` dump, and both an A and an AAAA query being sent, even though IPv6 later fails with `ENETUNREACH`. **[observed]**

13. **`files`: `/etc/hosts` is read and the result is NOTFOUND, so the walk continues.**
    - `_nss_files_gethostbyname4_r` opens the file and scans it ([files-hosts.c:388-500](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/nss_files/files-hosts.c;hb=glibc-2.43#l388)). strace shows `openat("/etc/hosts")`. **[observed]**

14. **`mymachines`: one failed file open, then UNAVAIL, so the walk continues.**
    - `_nss_mymachines_gethostbyname4_r` first calls `sd_machine_get_class(name)` ([nss-mymachines.c:102](https://github.com/systemd/systemd/blob/v259/src/nss-mymachines/nss-mymachines.c#L102)). That reads `/run/systemd/machines/google.com` and maps `ENOENT` to `-ENXIO` ([sd-login.c:1062-1085](https://github.com/systemd/systemd/blob/v259/src/libsystemd/sd-login/sd-login.c#L1062-L1085)). The module then returns `NSS_STATUS_UNAVAIL` ([nss-mymachines.c:219-223](https://github.com/systemd/systemd/blob/v259/src/nss-mymachines/nss-mymachines.c#L219-L223)). **[code]**
    - The module makes no D-Bus call for an unknown machine. strace shows only `openat("/run/systemd/machines/google.com") = -1 ENOENT`. **[observed]**

15. **`dns`: one call to `_nss_dns_gethostbyname4_r` asks for A and AAAA together.**
    - `__res_context_search(…, T_QUERY_A_AND_AAAA, …)` is used unless `no-aaaa` is set ([dns-host.c:416-424](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/nss_dns/dns-host.c;hb=glibc-2.43#l416)). **[code]**
    - `google.com` has 1 dot, and `ndots` is 1, so the name is tried "as is" first ([res_query.c:384-385](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_query.c;hb=glibc-2.43#l384)). The search domain is used only if that attempt fails. **[code]**
    - `__res_context_query` builds two queries back to back in one buffer ([res_query.c:135-163](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_query.c;hb=glibc-2.43#l135)). **[code]**
    - `trust-ad` sets the **AD bit in the query** ([res_mkquery.c:121-122](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_mkquery.c;hb=glibc-2.43#l121)). It also stops glibc from clearing AD in replies (`mask_ad_bit`, [res_send.c:241-249](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_send.c;hb=glibc-2.43#l241)). **[code]**
    - `edns0` appends an OPT RR with UDP size `RESOLV_EDNS_BUFFER_SIZE = 1200` and DO=0 ([res_mkquery.c:249-299](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_mkquery.c;hb=glibc-2.43#l249); [resolv-internal.h:72](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/resolv-internal.h;hb=glibc-2.43#l72)). The OPT format is defined in RFC 6891 §6.1.2. **[code]**
    - On the wire, both 39-byte queries have flags `0x0120` (RD and AD) and `OPT … 04b0` (1200 bytes). **[observed]**

16. **`send_dg` sends both datagrams in one `sendmmsg` on one connected socket, then waits for the two replies.**
    - `reopen` creates a `SOCK_DGRAM|SOCK_NONBLOCK` socket and `connect`s it to the nameserver ([res_send.c:800-860](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_send.c;hb=glibc-2.43#l800)). **[code]**
    - `send_dg` uses `__sendmmsg(fd, reqs, 2, MSG_NOSIGNAL)` unless `single-request` is set ([L1047-1072](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_send.c;hb=glibc-2.43#l1047)). It polls with a timeout of `retrans << ns` (5 s here) ([L945-949](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_send.c;hb=glibc-2.43#l945)), then receives with `recvfrom` ([L1181](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_send.c;hb=glibc-2.43#l1181)). **[code]**
    - strace shows `connect(127.0.0.53:53)`, then `sendmmsg(…, 2, MSG_NOSIGNAL) = 2`. The A reply arrived 16 ms later and the AAAA reply 64 ms later. **[observed]**

### C. systemd-resolved v259: stub, query, scope, cache, transaction

17. **The stub listener receives the datagram on 127.0.0.53:53.**
    - `manager_dns_stub_fd` binds a nonblocking UDP socket on `INADDR_DNS_STUB` to the loopback interface ([resolved-dns-stub.c:1172-1262](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L1172), [L1386](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L1386)). **[code]**
    - `on_dns_stub_packet_internal` then calls `manager_recv`, `dns_packet_validate_query` and `dns_stub_process_query` ([L1056-1072](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L1056-L1072)). **[code]**

18. **`dns_stub_process_query` checks the packet and creates one `DnsQuery` per datagram.**
    - It refuses:
      - packets from outside localhost (L926-932);
      - repeated packets from the client;
      - unsupported EDNS versions;
      - zone transfers;
      - `RD=0` ([L914-975](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L914-L975)). **[code]**
    - Only DO=1 or a destination of 127.0.0.54 turns on "bypass". glibc's DO=0 query takes the normal path, `dns_query_new(… SD_RESOLVED_NO_SEARCH | SD_RESOLVED_CLAMP_TTL)` ([L985-1014](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L985-L1014)), followed by `dns_query_go` ([L1045](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L1045)). **[code]**
    - The A and AAAA datagrams become two independent queries. **[code]**

19. **`dns_query_go` tries `/etc/hosts`, then the hooks, then the scopes.**
    - The order is `dns_query_try_etc_hosts`, then `manager_hook_query`, then `dns_query_go_scopes` ([resolved-dns-query.c:1031-1062](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-query.c#L1031-L1062)). **[code]**
    - `dns_query_go_scopes` scores every scope with `dns_scope_good_domain`. It sends the query on **all scopes tied for the best score** ([L913-996](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-query.c#L913-L996)). **[code]**

20. **Scope and server selection.**
    - A routing domain match returns `DNS_SCOPE_YES_BASE + labels` ([resolved-dns-scope.c:806](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-scope.c#L806)). A plain default-route scope returns `DNS_SCOPE_MAYBE` ([L825-832](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-scope.c#L825-L832)). **[code]**
    - The server is the scope's current one: `link_get_dns_server`, `dns_delegate_get_dns_server` or `manager_get_dns_server` ([L174-187](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-scope.c#L174-L187)). **[code]**
    - On the reference machine, the link that holds the DHCP default route wins with `MAYBE`. **[illustration]**
    - On this machine, a VPN link carries `~.` and loopback (127.0.2.x) servers. `~.` scores `YES_BASE+0`, which beats the LAN link's `MAYBE`. **[observed]**
    - Transactions are shared: `dns_scope_find_transaction` reuses an in-flight transaction for the same key ([resolved-dns-query.c:154-170](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-query.c#L154-L170)). **[code]**

21. **The cache lookup happens inside the transaction.**
    - `dns_transaction_go` calls `dns_transaction_prepare` ([resolved-dns-transaction.c:2095-2110](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L2095)). That function prunes the scope's cache and calls **`dns_cache_lookup(&t->scope->cache, key, flags|SD_RESOLVED_NO_STALE on attempt 1, …)`** ([L1788-1851](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L1788-L1851)). **[code]**
    - The cache belongs to the **scope**, so each link has its own cache. **[code]**

22. **What a resolved cache hit returns (TTL decrement).**
    - `dns_cache_lookup` ([resolved-dns-cache.c:1032-1294](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L1032-L1294)) follows CNAME, DNAME and NSEC. It misses when `until_valid < now` and NO_STALE is set (L1096-1101). For each RR it calls `answer_add_clamp_ttl`. **[code]**
    - Because the stub set `SD_RESOLVED_CLAMP_TTL`, each RR's TTL is rewritten to **`MAX(1, (until − now)/1 s)`**: the remaining lifetime, never 0 ([L979-1030](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L979-L1030), clamp at L995-1005). **[code]**
    - On a hit, `c->n_hit++` runs and the function returns the RR count with `rcode = SUCCESS` (L1263-1278). The transaction sets `answer_source = DNS_TRANSACTION_CACHE` and completes synchronously ([transaction.c:1840-1842](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L1840-L1842)). **[code]**
    - No upstream packet is sent on a hit. **[code]**
    - The answer RR order is randomized on a hit (`dns_transaction_randomize_answer`, L1818). **[code]**

23. **The miss: a UDP transaction to the upstream server.**
    - `dns_transaction_make_packet` runs, then `dns_transaction_emit_udp` ([L1510-1567](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L1510-L1567)). That function picks the server (L480-488), refuses to loop to its own stub (`-ELOOP`), opens `dns_scope_socket_udp` (a `connect()`ed socket, [scope.c:539](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-scope.c#L539)), adjusts EDNS to the server's feature level, and calls `dns_scope_emit_udp`. **[code]**
    - `dns_scope_emit_udp` leads to `dns_scope_emit_one`, which checks the MTU and calls `manager_write` ([scope.c:238-300](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-scope.c#L238-L300)). **[code]**
    - The reply arrives in `on_dns_packet` and goes to `dns_transaction_process_reply` ([transaction.c:1460](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L1460), [L1076](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L1076)). That sets `answer_source = DNS_TRANSACTION_NETWORK` (L1150) and runs `dns_transaction_process_dnssec`, which calls `dns_transaction_cache_answer` ([L958-1025](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L958-L1025), call at L1014). **[code]**

24. **The CacheFromLocalhost decision and the cache insert.**
    - `dns_transaction_cache_answer` ([L822-857](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L822-L857)) returns early for these cases:
      - mDNS;
      - `Cache=no`;
      - NO_VALIDATE while DNSSEC is on;
      - the exact check **`if (!t->scope->manager->cache_from_localhost && in_addr_is_localhost(t->received->family, &t->received->sender) != 0) return;`** ([L838-841](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L838-L841)). **[code]**
    - The default is `m->cache_from_localhost = false` ([resolved-manager.c:641](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-manager.c#L641)). It is set by `Resolve.CacheFromLocalhost` ([resolved-gperf.gperf:36](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-gperf.gperf#L36)), as documented in [resolved.conf.xml:295-302](https://github.com/systemd/systemd/blob/v259/man/resolved.conf.xml#L295-L302). **[code]**
    - On every other path, `dns_cache_put` calls `dns_cache_put_positive` for each cacheable RR ([cache.c:730](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L730), [L438-556](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L438-L556)). The entry lifetime is `min(RRset min TTL, CACHE_TTL_MAX_USEC = 2 h)` ([L26](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L26), [L341-372](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L341-L372)). The cache holds at most `CACHE_MAX = 4096` entries ([L23](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-cache.c#L23)). **[code]**
    - The resolved cache works on this machine; the default scope just never fills it. `resolvectl query -i <LAN link>` printed `network`, then `cache` twice, at 6.7 ms, 1.2 ms and 0.98 ms. The VPN scope printed `network` three times. **[observed]**
    - The stub's HTTPS answer had TTL 17554, which is above the 7200 s cap. So that answer was passed through, not served from cache. **[observed]**

25. **The reply to the stub client.**
    - `dns_stub_query_complete` collects the sections and follows CNAMEs ([stub.c:755-891](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L755-L891)). `dns_stub_send_reply` then builds the packet. It sets AD only if the request had AD or DO **and** the answer is fully authenticated, and it advertises UDP size `65536−14−20−8 = 65494` ([L604-653](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L604-L653), [L35](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L35)). **[code]**
    - `dns_stub_send` explicitly uses the source address 127.0.0.53, so the reply does not come from 127.0.0.1 ([L528-571](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-stub.c#L528-L571)). **[code]**
    - The replies had flags `0x8180` (AD=0, because DNSSEC=no), OPT size `0xffd6` (65494), A TTL 231 and AAAA TTL 300. **[observed]**

### D. Kernel v7.0: the loopback send (short)

26. **The `sendmmsg` call becomes two `udp_sendmsg` calls on the connected fast path.**
    - `__sys_sendmmsg` loops over the datagrams and calls `___sys_sendmsg` ([socket.c:2690-2757](https://github.com/torvalds/linux/blob/v7.0/net/socket.c#L2690-L2757)). **[code]**
    - `udp_sendmsg` ([udp.c:1270-1549](https://github.com/torvalds/linux/blob/v7.0/net/ipv4/udp.c#L1270-L1549)) reuses the cached route of the connected socket (`sk_dst_check`, L1435-1436). It then builds the skb in the lockless non-corked path, `ip_make_skb`, then `udp_send_skb` (L1476-1487), and `udp_send_skb` calls `ip_send_skb` (L1195). **[code]**

27. **IP output reaches the loopback "driver", which feeds the packet straight back into receive.**
    - `ip_send_skb` calls `ip_local_out` ([ip_output.c:1504](https://github.com/torvalds/linux/blob/v7.0/net/ipv4/ip_output.c#L1504)). The output path then goes through `ip_finish_output2` and `neigh_output` ([L200-247](https://github.com/torvalds/linux/blob/v7.0/net/ipv4/ip_output.c#L200-L247)) to `loopback_xmit`. That function orphans the skb and calls `__netif_rx(skb)` ([loopback.c:70-94](https://github.com/torvalds/linux/blob/v7.0/drivers/net/loopback.c#L70-L94)). **[code]**
    - No NIC or wire is involved. The datagram is queued to the same CPU's backlog and delivered to resolved's socket. **[code]**

### E. Back up the stack

28. **glibc sorts the addresses (RFC 6724) by connecting a UDP socket to each one.**
    - It reads `/etc/gai.conf`. For each candidate it runs `socket(SOCK_DGRAM)`, `connect()` and `getsockname()` to learn the source address ([getaddrinfo.c:2255-2279](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l2255), [L2464-2480](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l2464)). It then calls `__qsort_r(…, rfc3484_sort)` ([L2577-2581](https://sourceware.org/git/?p=glibc.git;a=blob;f=nss/getaddrinfo.c;hb=glibc-2.43#l2577)). **[code]**
    - The IPv6 `connect()` returned `ENETUNREACH`, so IPv4 sorted first. Chrome's NetLog shows `getaddrinfo() returned 2 addresses, first ['142.250.75.174:0', '[2a00…]:0']`. **[observed]**

29. **Chrome stores the result in the cache for 60 s, whatever the DNS TTL was.**
    - `OnSystemTaskComplete` sets `ttl = kCacheEntryTTLSeconds` (**60 s**) on success and `kNegativeCacheEntryTTLSeconds` (**0**) on failure. It stores the entry with `SOURCE_UNKNOWN` ([host_resolver_manager_job.cc:56-63](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_job.cc#L56-L63), [L931-972](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_job.cc#L931-L972)). **[code]**
    - `CacheResult` skips errors whose TTL is not positive, so failed lookups are never cached ([host_resolver_manager.cc:1287-1293](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1287-L1293)). **[code]**
    - The built-in DNS path instead uses `max(DNS TTL, kMinimumTTLSeconds = 60)` ([job.cc:1147-1148](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_job.cc#L1147-L1148)). **[code]**

30. **The cache lasts only as long as the process; it is not saved across browser restarts.**
    - `HostCache::Invalidate()` increments `network_changes_` ([host_cache.cc:953-955](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.cc#L953-L955)). That makes every existing entry stale. It runs on IP address changes and on *every* system DNS config read ([host_resolver_manager.cc:1805-1847](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager.cc#L1805-L1847); [resolve_context.cc:463-474](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/resolve_context.cc#L463-L474)). **[code]**
    - The only `set_persistence_delegate` caller outside tests is Cronet's `HostCachePersistenceManager` ([components/cronet/host_cache_persistence_manager.cc:41](https://github.com/chromium/chromium/blob/159.0.8154.112/components/cronet/host_cache_persistence_manager.cc#L41)). The cache lives in the network-service process and is **not persisted across restarts on desktop Linux**. **[code]**

---

## Cache-hit path versus cache-miss path

**Layer 1: Chrome HostCache** (key `{https://google.com:443, UNSPECIFIED, flags, ANY, NAK, insecure, default network}`)

- **Hit**, at most 60 s after the last getaddrinfo, with no network or DNS config change since:
  1. `ResolveLocally` runs `MaybeServeFromCache`, which runs `HostCache::Lookup`.
  2. Two `HOST_RESOLVER_MANAGER_CACHE_HIT` events are logged.
  3. The request completes synchronously.

  No job is created, no thread hop happens, and no syscall is made. **[code]**
- **Miss**:
  1. `HOST_RESOLVER_MANAGER_JOB` and `HOST_RESOLVER_SYSTEM_TASK` start.
  2. A thread-pool thread calls getaddrinfo.
  3. The glibc NSS walk runs: `/etc/hosts`, then `/run/systemd/machines/…`, then the stub.
  4. `sendmmsg` sends A and AAAA to 127.0.0.53.
  5. The result is cached for 60 s.

  **[code]**

**Layer 2: resolved per-scope cache** (key: the RR key, for example `google.com IN A`, inside the scope's `DnsCache`)

- **Hit** (an entry from a non-loopback upstream with time left): `dns_cache_lookup` returns the RRs with the TTL clamped to the remaining lifetime. `answer_source=cache` is set and the stub replies at once. **[code]**
- **Miss**, or any answer from a loopback upstream: the transaction sends one UDP query to the scope's server. On the reply, `dns_transaction_cache_answer` inserts the answer, **unless the sender is localhost and `CacheFromLocalhost=no`**. **[code]**

**Layer 3: upstream**

- Router or ISP resolver: it answers from its own cache (one LAN or ISP round trip), or it recurses to the root, `.com` and `ns1-4.google.com`, as described in RFC 1034 §5.3.3. **[spec]**
- On this machine, the VPN client's DNS proxy on 127.0.2.x answers in about 2-5 ms with a TTL that does not move between back-to-back queries (21, 21, 21). So it caches on its own, and resolved's refusal to cache costs little here. **[observed]**

---

## Alternatives

**Stock Ubuntu desktop, `hosts: files mdns4_minimal [NOTFOUND=return] dns`, still with stub 127.0.0.53.**
- Chrome treats `mdns4_minimal` as compatible if UNAVAIL means continue. `[NOTFOUND=return]` does not touch that setting ([dns_config_service_linux.cc:299-314](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L299-L314)). `dns` needs only SUCCESS=return (L266-288). The config is therefore compatible. **[code]**
- The built-in `DnsTask` runs. Chrome's own UDP sockets send **A, AAAA and HTTPS** to 127.0.0.53, and resolved answers the HTTPS RR (`1 . alpn="h2,h3"`). Chrome would learn about h3 from DNS, not only from Alt-Svc. **[code]**
- The IPv6 probe now matters, because nameservers are no longer empty. On this machine, where IPv6 is unreachable, AAAA would be dropped (`HOST_RESOLVER_DEFAULT_FAMILY_SET_DUE_TO_NO_IPV6`). **[code]**
- For getaddrinfo callers, `mdns4_minimal` returns UNAVAIL for any non-`.local` name ([nss-mdns src/nss.c:121-131](https://github.com/lathiat/nss-mdns/blob/v0.15.1/src/nss.c#L121-L131)), so lookups continue to `dns`. **[code]**

**Plain `nameserver 192.168.0.1` resolv.conf.**
- With this machine's `mymachines` line, nothing changes: the config is unhandled and getaddrinfo is used. glibc then talks directly to the router, and resolved is not involved. **[code]**
- With the stock nsswitch line, Chrome's DnsTask queries 192.168.0.1 directly. **[code]**
- No DoH upgrade happens, because 192.168.0.1 is in no provider entry. The fallback-DoH rule is blocked for local nameservers by `kDohFallbackAllowedWithLocalNameservers` (disabled, [features.cc:999-1000](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L999-L1000); [dns_client.cc:94-125](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_client.cc#L94-L125)). **[code]**

**Secure DNS "automatic" and the DoH upgrade table.**
- In Automatic mode (`kAutomatic = 1`, [secure_dns_mode.h:23](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/public/secure_dns_mode.h#L23)), DoH is used only when the system nameserver IPs match an enabled `DohProviderEntry`. For example, `8.8.8.8/8.8.4.4/2001:4860:4860::8888/::8844` match `https://dns.google/dns-query{?dns}` ([doh_provider_entry.cc:226-240](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/public/doh_provider_entry.cc#L226-L240); matcher [dns_util.cc:48-69](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_util.cc#L48-L69)). The protocol is RFC 8484. **[code]**
- **On this machine, Chrome sends DoH only if one of these happens:**
  - the user picks a provider (Secure mode or a custom template);
  - policy sets one;
  - nsswitch becomes compatible **and** resolv.conf lists a listed public IP such as `nameserver 8.8.8.8`.

  `127.0.0.53` can never be upgraded. **[code]**
- The fallback-DoH path (`kAddAutomaticWithDohFallbackMode`, enabled, L1002-1003) needs non-empty `fallback_doh_nameservers`. That pref is used only behind `kBundledSecuritySettingsSecureDnsV2` ([stub_resolver_config_reader.cc:142-158](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/stub_resolver_config_reader.cc#L142-L158)). The default of that feature was not checked. **[unknown]**

**Fedora: `files myhostname resolve [!UNAVAIL=return] dns`.**
- `myhostname` is compatible (L316-332). `resolve` counts as `dns`, and as `files` too, when resolv.conf is exactly `nameserver 127.0.0.53` (`IsLikelySystemdResolved`, [resolv_reader.cc:33-55](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/public/resolv_reader.cc#L33-L55); [dns_config_service_linux.cc:252-264](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L252-L264)). `[!UNAVAIL=return]` still means SUCCESS=return. **[code]**
- So Chrome on Fedora uses its **built-in** resolver against 127.0.0.53, which is the opposite of this machine. **[code]**
- Non-Chrome getaddrinfo callers on Fedora skip the stub entirely. `_nss_resolve_gethostbyname4_r` makes a varlink call to `io.systemd.Resolve.ResolveHostname` on `/run/systemd/resolve/io.systemd.Resolve` ([nss-resolve.c:48-52](https://github.com/systemd/systemd/blob/v259/src/nss-resolve/nss-resolve.c#L48-L52), [L191-230](https://github.com/systemd/systemd/blob/v259/src/nss-resolve/nss-resolve.c#L191-L230)), and no DNS datagram is sent on loopback. **[code]**

**VPN or local DNS proxy (this machine).**
- A routing domain `~.` on the VPN link, with 127.0.2.x servers, takes every name. resolved forwards each query and never caches it (CacheFromLocalhost). The proxy caches instead. **[observed]**
- A proxy that rewrites `/etc/resolv.conf` to its own address would also trigger `OnSystemDnsConfigChanged`, which empties Chrome's HostCache. **[code]**

---

## Misleading shortcuts

- *"Chrome uses its own DNS client on Linux."* It does only when nsswitch and resolv.conf pass the compatibility rules. One unknown service such as `mymachines` (or `libvirt`, `wins` or `sss`: any name not in `TokenizeService`) sends everything to getaddrinfo. **[code]**
- *"`trust-ad` or `edns0` disables Chrome's resolver."* Neither bit is in Chrome's reject mask, and the probe showed `chrome_unhandled=0`. **[observed]**
- *"The browser honours the DNS TTL."* On the system path the TTL is discarded at `ttlp=NULL`, and Chrome uses a flat 60 s. On the built-in path the TTL is raised to at least 60 s. **[code]**
- *"resolved caches everything."* It caches per scope, and not answers from loopback servers by default. `resolvectl query` uses varlink, not the stub, but it reaches the same scope and cache code. **[code]**
- *"Chrome got the HTTPS record."* The job lists HTTPS, but `HostResolverSystemTask` cannot query it. On Linux, `IsDnsPlatformSupported()` is false, so no `res_nquery` path exists. h3 came from cached Alt-Svc (`alt-svc known: quic google.com:443`). **[code]**
- *"A and AAAA are sent one after the other."* glibc sends both in one `sendmmsg` on one socket. resolved treats them as two queries and two transactions. **[observed]**
- *"Two CACHE_HIT lines mean two lookups."* It is one lookup that is logged twice. **[code]**
- *"The datagram goes over the network."* For 127.0.0.53, `loopback_xmit` calls `__netif_rx` on the same host. Only resolved's upstream query leaves the machine. **[code]**

---

## Inspectable and variable events

| What | How to look | What changes it |
|---|---|---|
| Effective Chrome DNS config | `chrome://net-export` (look for `DNS_CONFIG_CHANGED`) or `chrome://net-internals/#dns` | Removing `mymachines` from nsswitch makes `nameservers:["127.0.0.53:53"]` and `can_use_insecure_dns_transactions:true` appear |
| HostCache hit or miss | `chrome://net-internals/#dns` "Clear host cache"; NetLog `HOST_RESOLVER_MANAGER_CACHE_HIT` versus `HOST_RESOLVER_MANAGER_JOB` | Waiting more than 60 s; `touch /etc/resolv.conf` (invalidates); a different top-level site (NAK) |
| Task chosen | NetLog `HOST_RESOLVER_MANAGER_TASK_SEQUENCE_CREATED` (`tasks:[…]`); `HOST_RESOLVER_SYSTEM_TASK` versus `HOST_RESOLVER_DNS_TASK` | nsswitch line; Secure DNS setting at `chrome://settings/security` |
| IPv6 probe | NetLog `HOST_RESOLVER_MANAGER_IPV6_REACHABILITY_CHECK` | It affects AAAA only on the built-in path |
| NSS walk | `strace -f -e trace=openat,network getent ahosts google.com` | nsswitch line; `/etc/hosts` entries |
| Query bytes (AD, OPT) | `strace -xx -s 80 -e trace=sendmmsg,recvfrom getent ahosts google.com` | Removing `trust-ad` makes the flags 0x0100; removing `edns0` drops the OPT record; `options single-request` replaces the one `sendmmsg` with two separate sends, one after the other |
| resolved scope and cache | `resolvectl query -i <ifindex> google.com` (shows "Data from: cache/network"); `resolvectl query --cache=no`; `resolvectl dns/domain/default-route` | `CacheFromLocalhost=yes` in `/etc/systemd/resolved.conf.d/*.conf`; VPN `~.` routes |
| resolved internals | `resolvectl statistics` / `resolvectl show-cache` (both needed authorization here); `journalctl -u systemd-resolved` with `resolvectl log-level debug` (needs root) | — |
| Cache-served TTL | `dig google.com @127.0.0.53` twice: a falling TTL that is ≤ 7200 means it was served from cache | Upstream TTL |

---

## Timing (orders of magnitude)

| Layer and event | Figure | Tag |
|---|---|---|
| Chrome HostCache hit (a `std::map` find inside the network-service thread) | about 1-10 µs; the NetLog shows it at the same ms as the connect job | [illustration] |
| Chrome system task, cold, this machine | about 6 ms (`HOST_RESOLVER_SYSTEM_TASK` from −3 to +3 ms) | [observed] |
| getaddrinfo `localhost` (from `/etc/hosts`, no datagram) | 0.06-0.19 ms | [observed] |
| getaddrinfo `google.com`, resolved forwarding to the caching loopback VPN proxy | median 3.2 ms, range 2.0-16 ms | [observed] |
| resolved cache hit (via `resolvectl`, including varlink overhead) | 0.98-1.2 ms | [observed] |
| resolved cache hit via the stub (loopback round trip plus lookup) | about 0.1-0.5 ms | [illustration] |
| resolved miss to router or ISP (upstream cache hit) | about 5-30 ms (6.7 ms observed on the LAN scope) | [illustration] |
| Full recursive miss at the ISP (root → `.com` → google NS) | about 30-200 ms | [illustration] |
| glibc retry floor on a lost datagram | 5 s (`retrans=5`), then retry, 2 attempts | [code] |

---

## Unknowns

- What emits the first `DNS_CONFIG_CHANGED` event (`num_hosts:0`). It is probably `SetConfigOverrides` running before the first config read. This was not traced. **[unknown]**
- Why Chrome tried IPv6 first in `netlog-story-tcp.txt` (errno 101) when getaddrinfo's order was IPv4 first. That is the transport or connect-job layer, outside this slice. **[unknown]**
- The default of `kBundledSecuritySettingsSecureDnsV2`, and so whether fallback DoH is reachable on desktop. **[unknown]**
- Whether `kUseHostResolverCache` (disabled by default, [features.cc:124](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L124)) ships enabled through a field trial in 159. The headless runs did not show it. **[unknown]**
- resolved's internal per-query timing, `show-cache` contents, and stub TTL decrement through `dig`. These needed root or a non-VPN default scope, which were not available. **[unknown]**
- The Ubuntu 26.04 `libnss-mdns` version (`v0.15.1` was read). **[unknown]**
- The `set_persistence_delegate` caller search ran with `gh search code` on Chromium's default branch, not at the tag. The Cronet file was confirmed at the tag. **[unknown]**

---

## Sources

**Chromium 159.0.8154.112** (`github.com/chromium/chromium/blob/159.0.8154.112/…`):
- `net/dns/`:
  - `dns_config_service_linux.cc`, `nsswitch_reader.cc`, `public/resolv_reader.cc`
  - `dns_client.cc`, `dns_config.h`, `dns_util.cc`, `public/doh_provider_entry.cc`, `public/secure_dns_mode.h`
  - `host_resolver_manager.cc`, `host_resolver_manager_request_impl.cc`, `host_resolver_manager_job.cc`
  - `host_resolver_system_task.{h,cc}`, `host_resolver.cc`, `dns_reloader.cc`
  - `host_cache.{h,cc}`, `resolve_context.cc`
- `net/base/features.cc`, `net/BUILD.gn`
- `chrome/browser/net/stub_resolver_config_reader.cc`
- `components/cronet/host_cache_persistence_manager.cc`

**glibc-2.43** (`sourceware.org/git/?p=glibc.git;a=blob;f=…;hb=glibc-2.43`):
- `nss/getaddrinfo.c`, `nss/nss_database.c`, `nss/nss_files/files-hosts.c`
- `resolv/nss_dns/dns-host.c`, `resolv/res_query.c`, `resolv/res_mkquery.c`, `resolv/res_send.c`
- `resolv/res_init.c`, `resolv/resolv.h`, `resolv/resolv-internal.h`
- `sysdeps/unix/sysv/linux/check_pf.c`

**systemd v259** (`github.com/systemd/systemd/blob/v259/…`):
- `src/resolve/`: `resolved-dns-stub.c`, `resolved-dns-query.c`, `resolved-dns-scope.c`, `resolved-dns-transaction.c`, `resolved-dns-cache.c`, `resolved-manager.c`, `resolved-gperf.gperf`
- `man/resolved.conf.xml`
- `src/nss-mymachines/nss-mymachines.c`, `src/nss-resolve/nss-resolve.c`, `src/libsystemd/sd-login/sd-login.c`

**Linux v7.0**: `net/socket.c`, `net/ipv4/udp.c`, `net/ipv4/ip_output.c`, `drivers/net/loopback.c`.

**nss-mdns v0.15.1**: `src/nss.c`.

**RFCs**:
- RFC 1034 §5.3.3 (resolver algorithm)
- RFC 1035 §4.1.1 (header; RD, RA)
- RFC 6891 §6.1.2 (OPT record, UDP payload size)
- RFC 9460 (HTTPS RR; `1 . alpn="h2,h3"` is ServiceMode, priority 1, target ".")
- RFC 8484 (DoH)
- AD bit semantics in queries: RFC 6840 §5.7

**Observations**:
- `observations/dns-resolution-path-2026-12-26.txt` (new: res_ninit probe, strace, decoded datagrams, scope routing, per-scope caching, timing)
- `dns-2026-12-26.txt`, `netlog-requests-cold.txt`, `netlog-story-cold.txt`, `netlog-story-tcp.txt`
