# Journey study: "I type `google.com` into a browser and press Enter"

Research for the first Systems Atlas journey (see the repository [README](../../README.md)). Date: 2026-12-26. Everything here is local research: no product code, no deployment.

## Recommendation

1. **Build the journey as one pinned path with three overlays.**
   - **Spine.** Eleven stages (S0 to S10 below) on one stated machine, browser and network. The spine is the story the reader follows.
   - **"Already happened" overlay.** Work that ran before the first key: preconnects, the New Tab Page fetches, the spare renderer, the search-engine prewarm. Present it as part of the starting state, not as trivia.
   - **Branch switches.** Each alternative is tied to one real variable (for example Secure DNS on, second visit, QUIC blocked, USB keyboard). Each switch has an observable difference in a NetLog or a command. The reader flips a switch and sees which events change or disappear.
2. **Use the default-code path as the spine.** On this machine with no field trials, that is: getaddrinfo → systemd-resolved, TCP + TLS 1.3 + HTTP/2, two client-hint restarts, the `301` to `www.google.com`, then render. QUIC/HTTP/3 is a marked branch that real users reach quickly: the first page load already teaches Chrome `alt-svc: h3`. Do not use our Chrome for Testing default run as the spine. Its "preloaded QUIC" comes from a *testing* field-trial config ([note 30](notes/30-transport-and-server.md#a-before-the-request-hints-preconnects-job-setup)).
3. **Ship the two verified depth lenses first.**
   - [DNS](notes/20-dns-deep-dive.md): one cache miss from Chrome's HostCache through glibc and systemd-resolved to the loopback datagram, and the HostCache hit that follows.
   - [Keypress](notes/40-keypress-to-kernel.md): Enter from the embedded controller through IRQ 1, `atkbd`, evdev, mutter and Wayland to `OmniboxViewViews::HandleKeyEvent`.

   Both are cited at pinned tags and partly reproduced on the reference hardware.
4. **Treat Google's side as a sealed box.** Show only what crosses the boundary (addresses, certificates, headers, timing). Label Google's published architecture papers as general, not as a trace of this request ([boundary](#the-google-boundary)).
5. **Tag every claim on the page** with one of six evidence kinds ([legend](#evidence-legend-and-how-claims-were-checked)). Give the reader a "how do we know?" link on each event. Three of our own starting hypotheses were wrong, and the tags are what caught them ([corrections](#corrections-made-during-the-research)).
6. **Key nodes by mechanism, not by journey** (for example `glibc.getaddrinfo`, `linux.tcp-connect`, `tls13.client`). A Kubernetes or database journey can then reuse them with different parameters ([reuse](#reuse-for-future-journeys)). [`examples/journey-map.json`](examples/journey-map.json) shows the shape: 43 nodes and 9 branches.

## Reference state

| Layer | Pinned choice | Why |
|---|---|---|
| Hardware | Lenovo Yoga Pro 9 16IRP8: Core i9-13905H (Raptor Lake-P), Iris Xe (`i915`), built-in keyboard on an EC-emulated i8042 ("AT Translated Set 2 keyboard", IRQ 1 edge), eDP panel | The machine we observed. The i8042 path is short enough to follow byte by byte. |
| Network | Home Wi-Fi behind NAT, **IPv4-only**, no proxy or VPN | Makes Happy Eyeballs visible: IPv6 `connect()` fails at once with `ENETUNREACH`. |
| OS | Ubuntu 26.04.1 LTS, Linux 7.0.0-48, systemd-resolved 259.9 (stub mode), glibc 2.43, GNOME and mutter 50.1 on Wayland, libinput 1.31.1, libxkbcommon 1.13.1, Mesa 26.2.4 | Current LTS; versions from the Launchpad API ([note 40](notes/40-keypress-to-kernel.md#scope-and-pinned-versions)). |
| Name service | `hosts: files mymachines dns`; `/etc/resolv.conf` = `nameserver 127.0.0.53`, `options edns0 trust-ad` | As observed. The `mymachines` entry decides Chrome's resolver choice (S4). |
| Browser | Google Chrome **159.0.8154.112** (current Stable on 2026-12-26), native Wayland | Chromium source is cited at tag `159.0.8154.112`. |
| Profile and start | Fresh profile, defaults, signed out, Google as default search, Secure DNS "automatic", no DevTools. Chrome has run for more than 5 s; the New Tab Page is shown with the omnibox focused. | "Fresh" makes caches cold. "Running" makes the pre-Enter work real. |

The observations were taken on this machine with **Chrome for Testing 159.0.8154.112, headless**. That differs from the reference in four ways, so read every [observed] tag with these in mind:
- The URL came on the command line, so the omnibox and the HTTPS-Upgrades hop are skipped.
- `--no-sandbox` was needed because Ubuntu restricts unprivileged user namespaces for unpackaged binaries.
- `--password-store=basic` was used, after a first run stalled for about 25 s waiting on a D-Bus service.
- The machine's DNS default route goes to a local VPN DNS proxy.

[`examples/capture_netlogs.sh`](examples/capture_netlogs.sh) reproduces every variant.

## The causal map

One path, eleven stages. Each step links to the note that carries the citations. Branches are marked **⑂**.

**S0 · Already happened before the first key**
- Background fetches are in flight: network time, a spellcheck dictionary, the component updater [observed] ([requests](observations/netlog-requests-cold.txt)).
- The New Tab Page already fetched the OneGoogleBar and the doodle from `www.google.com` [code].
- About 5 s after startup, `SearchEnginePreconnector` opened a connection to the default search engine [code].
- A spare renderer process is waiting [code].
- Details: [note 10](notes/10-omnibox-and-navigation.md#before-enter--can-overlap--can-disappear).

**S1 · Typing `g o o g l e . c o m`**
- Each key follows the hardware → kernel → compositor → Chrome path in the [keypress lens](#depth-lens-2-the-enter-key-into-the-kernel-and-hardware).
- Each character is inserted by `InsertChar` and **restarts autocomplete**, ten times in all [code].
- Suggest requests go to `www.google.com/complete/`, at least 100 ms apart [code].
- The first result change can prerender `https://www.google.com/search/warmup.html`. That page is never shown, but it leaves a warm `google.com` renderer [code].
- The default match is URL-what-you-typed **`http://google.com/`** (relevance 1203). It is not `https://`: the omnibox's HTTPS-by-default feature is enabled only on iOS ([omnibox_features.cc#L393-L395](https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/common/omnibox_features.cc#L393-L395)) [code].

**S2 · Enter**
- `VKEY_RETURN` reaches `OmniboxViewViews::HandleKeyEvent`, which calls `OpenCurrentSelection` on the match computed at the `m` keystroke ([omnibox_view_views.cc#L2248-L2290](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2248-L2290)) [code].
- **Enter itself sends nothing over the network.**

**S3 · Navigation starts in the browser process**
- `Navigate()` → `NavigationController::LoadURLWithParams` → `NavigationRequest::BeginNavigation` runs a prerender check, then the start throttles [code].
- `HttpsUpgradesInterceptor` serves a **synthetic `307`** from `http://google.com/` to `https://google.com/`, built in the browser process. No packet is sent, and a fallback to http is armed ([https_upgrades_interceptor.cc#L104-L127](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L104-L127)) [code].
- HSTS has no entry for `google.com`. The preload list entry is certificate pinning only [code+observed].
- The HTTP cache misses [observed].
- Details: [note 10](notes/10-omnibox-and-navigation.md#causal-steps).

**S4 · Name resolution** (in depth in [lens 1](#depth-lens-1-one-dns-miss-and-the-hit-behind-it))
- The HostCache misses.
- Chrome cannot parse the `mymachines` service, so it disables its built-in DNS client and calls `getaddrinfo` on a worker thread.
- glibc reads `/etc/hosts`, asks `mymachines`, then sends A and AAAA in one `sendmmsg` to `127.0.0.53`.
- systemd-resolved answers from its cache or forwards upstream.
- Chrome caches the result for a flat 60 s. **The HTTPS resource record (`alpn="h2,h3"`) is never seen on this path** [code+observed].
- ⑂ With Secure DNS on, Chrome's own client fetches A + HTTPS over DoH, and the first visit goes over HTTP/3 [observed].

**S5 · Connection and TLS**
- The stream factory starts a main TCP job. No QUIC job runs yet, because no Alt-Svc, HTTPS RR or hint is known [code+observed].
- `TcpConnectJob` (Happy Eyeballs v2) tries IPv6 first. `connect()` fails at once with errno 101, and IPv4 connects after about one round trip (about 100 ms observed) [observed].
- TLS 1.3 runs through BoringSSL [code+observed]. Its features:
  - the hybrid post-quantum group **X25519MLKEM768**;
  - a GREASE ECH extension;
  - ALPS;
  - TLS trust anchor IDs;
  - certificate verification against the Chrome Root Store with two SCTs;
  - ALPN `h2`.
- The server's ALPS payload is an **ACCEPT_CH** frame. The request lacks the listed client hints, so Chrome aborts it and **restarts it on the same connection**. This happens twice on this path, once per origin [code+observed].
- Details: [note 30](notes/30-transport-and-server.md).

**S6 · Request, redirect, response**
- `GET /` on HTTP/2 returns `301` to `https://www.google.com/` [observed]. Its headers:
  - `server: gws`;
  - `cache-control: public, max-age=2592000`;
  - `alt-svc: h3=":443"`;
  - no `Strict-Transport-Security`.
- The redirect stays inside the same `NavigationRequest`: throttles run again, but the site is the same (`google.com`) [code].
- `www.google.com` reuses an HTTP/2 session that is already open, and returns `200 text/html`, gzip-encoded [observed]. A preconnect opened that session before the main request in the headless run, but what triggered it there is [unknown]. In the reference state, the S0 search-engine preconnector would open one [code].

**S7 · Google's side** is the [sealed box](#the-google-boundary).

**S8 · Commit**
- Leaving the WebUI New Tab Page forces a new BrowsingInstance. The renderer is the prewarmed process, the spare, or a new process, locked to `https://google.com` [code].
- `CommitNavigation` goes over Mojo. The URL, history entry and security state switch now, **before any paint** [code+doc].

**S9 · Parse, style, layout, paint**
- The body arrives already gunzipped by the network service, over a Mojo data pipe [code].
- The parser and the preload scanner fetch CSS and JS while bytes are still streaming [code+observed].
- Render-blocking CSS gates the first lifecycle. Then style, layout, pre-paint, paint and layerize run [code+observed].
- The compositor commit is held until first contentful paint, or 500 ms at most [code].
- Details: [note 50](notes/50-rendering-to-pixels.md).

**S10 · Raster, composite, present, scan out**
- Tiles are rastered in the GPU process with Skia Ganesh on GL, through ANGLE on Mesa iris [code].
- viz merges the page frame with the browser-UI frame (omnibox text, spinner) and draws into a dmabuf [code].
- The browser process commits that buffer to a `wl_surface` [code].
- mutter composites with GL and submits a KMS atomic commit; `i915` latches `PLANE_SURF` at vblank [code].
- The panel shows the frame [illustration].

### Illustrative timeline (one headless run, no field trials)

From [`observations/netlog-story-nofts.txt`](observations/netlog-story-nofts.txt). Times are ms after the main-frame request was created. A single run measures one moment on one network, so use it for proportion, not as a benchmark.

| t (ms) | Event |
|---:|---|
| −3 | A resolve for `google.com` starts `getaddrinfo` before the main request exists (a stream job set up ahead of it) |
| +48 | `getaddrinfo` returns |
| +68 | IPv6 `connect()` fails (errno 101); IPv4 `connect()` starts |
| +170 | TCP connected (≈ 1 RTT) |
| +331 | TLS 1.3 done, ALPN h2 |
| +333 | ACCEPT_CH restart (`ERR_ABORTED`), new request on the same session |
| +335 | `GET /` sent to `google.com` |
| +807 | `301` received (Google-side time unknown) |
| +810 | Redirect to `www.google.com`; second ACCEPT_CH restart |
| +813 | `GET /` sent on the already-open `www.google.com` session |
| +1235 | `200` headers received |

In a separate trace run, first contentful paint came about 140 ms after commit. The first paint came *before* the HTML finished downloading ([note 50](notes/50-rendering-to-pixels.md#observed-run-headless-chrome-for-testing-15908154112-one-cold-profile)).

## Before Enter, overlap, disappearance

**Already happened** (S0 and S1):
- background fetches;
- New Tab Page fetches;
- the default-search-engine preconnect and prewarm;
- the spare renderer;
- suggest requests.

All are [code], and the background fetches are also [observed].

**Overlaps:**
- A DNS resolve starts before the main request exists ([observed], −3 ms).
- The TCP and QUIC jobs race [code].
- Preload-scanner fetches run while the HTML streams [observed].
- Raster overlaps the next main-thread frame [doc].
- The browser-UI frame and the page frame are produced independently [code].

**Can disappear:**

| What disappears | When | Evidence |
|---|---|---|
| The `301` network trip | Second visit within 30 days (HTTP cache) | [observed] warm run |
| The ACCEPT_CH restarts | Hints already persisted in the profile | [observed] warm run |
| A whole TCP connection | QUIC wins, or the connection is pooled with a preconnect | [observed] |
| The `google.com` handshake | It was discarded after HTTP/3 ORIGIN-frame pooling (Chrome for Testing run) | [observed] |
| The intermediate certificate | Over QUIC, Google sent only the leaf and relied on trust anchor IDs | [observed] |
| DNS | HostCache hit within 60 s | [code+observed] |
| Network, parse, layout, paint | Activation of a prerendered page | [code] |
| The `http://` request | The HTTPS-Upgrades 307 is synthetic | [code] |

## Alternatives (marked branches)

| ⑂ Switch | Effect on the path | Evidence |
|---|---|---|
| Second visit, or later in the same load | Alt-Svc h3 is known, a QUIC job races TCP, and the request is sent after about 1 RTT instead of 2 | [observed] `www.google.com` at +810 ms |
| Secure DNS on (or a Chrome-compatible nsswitch line) | Built-in resolver; the HTTPS RR is fetched; a `dns_alpn_h3` job wins on the first visit; AAAA is dropped by the IPv6 probe | [observed] [`netlog-story-doh.txt`](observations/netlog-story-doh.txt) |
| Stock Ubuntu nsswitch (`files mdns4_minimal [NOTFOUND=return] dns`) | Chrome's own UDP queries go to 127.0.0.53, including the HTTPS RR | [code] only; we could not change `/etc` here |
| Field-trial QUIC hint (Chrome for Testing default) | An infinite-expiry hint for `google.com` and `www.google.com`, and ORIGIN pooling | [observed+code] [`netlog-story-cold.txt`](observations/netlog-story-cold.txt) |
| QUIC blocked | Alt-Svc is marked broken; TCP only | [code], `--disable-quic` [observed] |
| IPv6 network | IPv6 connects; IPv4 races only after 300 ms | [code] |
| The user types `http://google.com` | No upgrade; a plain-http `301` chain | [code+observed] (curl) |
| HTTPS fails | A second synthetic 307 back to http (but not after a timeout for typed schemeless input) | [code] |
| At least 3 typed visits with confidence ≥ 0.5 | Prerender, then activation | [code] |
| USB keyboard | `xhci_irq` → `hid_irq_in` → `hid-input` → the same `input_event()` | [code] |
| An IME is composing | Enter commits the preedit and does not navigate | [code+illustration] |
| X11 session | XWayland path; same `ui::KeyEvent` | [code], partly not traced |

## Depth lens 1: one DNS miss and the hit behind it

The full ladder with all citations is in [note 20](notes/20-dns-deep-dive.md). The spine of it:

1. **Why getaddrinfo.**
   - `kAsyncDns` is on for Linux ([features.cc#L41-L48](https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L41-L48)).
   - But `NsswitchReader::TokenizeService` knows only `files dns mdns* myhostname resolve nis`. `mymachines` becomes `kUnknown`, and `IsNsswitchConfigCompatible` returns false ([dns_config_service_linux.cc#L221-L224](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/dns_config_service_linux.cc#L221-L224)).
   - `DnsClient` then clears the nameservers and refuses insecure transactions. The NetLog shows exactly that: `nameservers: []`, `unhandled_options: true` [code+observed].
   - `trust-ad` and `edns0` are *not* the cause: a `res_ninit` probe shows none of Chrome's rejected option bits [observed].
2. **The miss in Chrome.** The HostCache key is {scheme+host+port, query types, flags, source, network anonymization key, secure, network} ([host_cache.h#L71-L111](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_cache.h#L71-L111)). The task sequence is CACHE_LOOKUP, then SYSTEM. Chrome skips its own `/etc/hosts` read, because getaddrinfo will read the file anyway [code].
3. **glibc 2.43.** `get_nss_addresses` walks NSS with **`ttlp = NULL`**, so the DNS TTL is discarded right here [code]. Then [code+observed]:
   - `files` reads `/etc/hosts`;
   - `mymachines` opens `/run/systemd/machines/google.com`, gets `ENOENT` and returns UNAVAIL;
   - `nss_dns` builds two 39-byte queries (RD and AD set, EDNS0 OPT with a 1200-byte size) and sends both with **one `sendmmsg`** on a connected UDP socket to `127.0.0.53:53`.
4. **Kernel.** `udp_sendmsg` → `ip_finish_output2` → `loopback_xmit` → `__netif_rx`. The datagram never touches a NIC [code].
5. **systemd-resolved v259.** The stub creates one `DnsQuery` per datagram and picks the best-scoring scope. `dns_cache_lookup` runs inside the transaction [code]:
   - **Hit:** RRs are returned with the TTL clamped to the remaining lifetime. No upstream packet is sent.
   - **Miss:** a UDP transaction goes to the scope's server. The reply is cached *unless the sender is localhost* and `CacheFromLocalhost=no`, the default ([resolved-dns-transaction.c#L838-L841](https://github.com/systemd/systemd/blob/v259/src/resolve/resolved-dns-transaction.c#L838-L841)).

   On our observing machine that rule means resolved never caches the VPN proxy's answers. `resolvectl query -i <LAN link>` shows `network`, then `cache` at about 1 ms [observed].
6. **Back up.** glibc sorts the answers by RFC 6724, probing each candidate with a UDP `connect()`. Chrome stores the result with `kCacheEntryTTLSeconds = 60` whatever the DNS TTL was ([host_resolver_manager_job.cc#L55-L63](https://github.com/chromium/chromium/blob/159.0.8154.112/net/dns/host_resolver_manager_job.cc#L55-L63)). Failures are never cached [code].
7. **The hit.** The next lookup in the same load (the TLS connect job) is a `HostCache::Lookup` map find: no job, no thread hop, no syscall. It is logged twice by design [code+observed].

**What a reader can vary here:** the nsswitch line, Secure DNS mode, `CacheFromLocalhost`, waiting more than 60 s, `touch /etc/resolv.conf` (which invalidates the HostCache), and the top-level site (the network anonymization key splits the cache).

## Depth lens 2: the Enter key into the kernel and hardware

The full ladder is in [note 40](notes/40-keypress-to-kernel.md).

1. **Firmware** [unknown, plus observed ACPI]. The EC scans the matrix; its scan rate and debounce are unknown. ACPI exposes a PS/2 keyboard at ports 0x60/0x64, IRQ 1. The controller is in *translate* mode (`serio0` type `06` = `SERIO_8042_XL`), so Enter arrives as the byte `0x1c`.
2. **Interrupt** [code+observed].
   - `common_interrupt` → `handle_edge_irq` → `i8042_interrupt`, which runs `inb(0x64)` for status and `inb(0x60)` for data.
   - Next comes `serio_interrupt`, then `ps2_interrupt`, then **`atkbd_receive_byte`**. v7.0 has no `atkbd_interrupt`: atkbd's `.interrupt` is `ps2_interrupt` ([atkbd.c#L1440](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L1440)).
3. **Keycode** [code]. atkbd undoes the translation: `atkbd_unxlate_table[0x1c] = 0x5a` ([L127](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L127)), and `atkbd_set2_keycode[0x5a] = 28` = `KEY_ENTER` ([L92](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L92)).
4. **Input core and evdev** [code].
   - `input_event` filters out key states that did not change and feeds the timing to the kernel RNG.
   - On `SYN_REPORT`, evdev copies `MSC_SCAN 0x1c`, `KEY_ENTER 1` and `SYN_REPORT` into **every** open client's ring and wakes the pollers.
   - The VT `kbd` handler also sees the key, but drops it: logind put the VT into `K_OFF`.
5. **Compositor** [code]. mutter got the evdev file descriptor from logind `TakeDevice`. On its input thread, libinput reads the events and drops kernel repeats, and XKB maps the key to `Return`. On the main thread:
   1. The text-input filter runs, which with Chrome's text-input-v3 means a round trip to IBus.
   2. Keybindings are checked; there is none for Enter.
   3. `wl_keyboard.key(serial, time, 28, pressed)` goes to the focused surface.
6. **Chrome** [code].
   - Chrome is a native Wayland client because `XDG_SESSION_TYPE=wayland` ([display_server_utils.cc#L61-L90](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/linux/display_server_utils.cc#L61-L90)).
   - The path is `WaylandKeyboard::OnKey` → xkbcommon → `DomKey::ENTER` and `VKEY_RETURN` → aura → `InputMethodAuraLinux` → views → the focused `OmniboxViewViews`.
   - The handler returns `true`, so no character is ever inserted.
7. **Repeat** [code]. With `wl_keyboard` v10, **mutter** generates key repeats and Chrome turns its own repeater off. "Client-side repeat on Wayland" is true only for older protocol versions.

**What a reader can vary here:**
- the `/proc/interrupts` count (+2 for one press and release; run here, 28 at rest);
- an external USB keyboard;
- an IME engine;
- the keyboard layout (the keymap fd changes);
- `--ozone-platform=x11`.

Recipes for `evtest`, `bpftrace` on `ps2_interrupt`, ftrace and `WAYLAND_DEBUG=client` are in note 40. They need root or a desktop session, so they were **not run here**.

## The Google boundary

What crosses the boundary, Google's published general architecture, and the remaining unknowns are separate things. Full text: [note 30](notes/30-transport-and-server.md#google-side-boundary).

- **Observed** [observed]:
  - The front-end addresses and their round-trip times: about 100 ms for one, about 41 ms for another.
  - `server: gws`.
  - The `301` and its caching headers, the Alt-Svc value, and no HSTS header.
  - TLS 1.3 with X25519MLKEM768 and ECDSA P-256.
  - The chain `*.google.com` ← WR2 ← GTS Root R1. It is sent in full over TCP, but over QUIC only the leaf is sent (trust anchor ID `11129.9.6` = WR2 is in the Chrome Root Store, [root_store.textproto#L1671-L1679](https://github.com/chromium/chromium/blob/159.0.8154.112/net/data/ssl/chrome_root_store/root_store.textproto#L1671-L1679)).
  - An ACCEPT_CH frame inside ALPS, and the QUIC transport parameters.
  - Server-side time of about 400–470 ms for each response.
- **Documented in general** [doc]:
  - Google Front Ends terminate TLS with BoringSSL ([infrastructure design](https://docs.cloud.google.com/docs/security/infrastructure/design); [encryption in transit](https://docs.cloud.google.com/docs/security/encryption-in-transit)).
  - Maglev is a software network load balancer ([NSDI 2016](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eisenbud)).
  - Espresso is an SDN peering edge ([SIGCOMM 2017](https://research.google/pubs/taking-the-edge-off-with-espresso-scale-reliability-and-programmability-for-global-internet-peering/)).
  - **None of these traces this request.**
- **Unknown** [unknown]:
  - which machine or site answered;
  - whether the addresses are anycast;
  - which load balancers were on the path;
  - the hops after TLS termination;
  - what `gws` is;
  - whether the `301` was cached;
  - why each response took about 400 ms;
  - why the TCP front end ignored trust anchor IDs.

**Rule for the writing team:** above the line, say "we observed" or "Google documents in general". Below it, say "unknown". Never draw boxes inside Google for this request.

## Evidence legend and how claims were checked

| Tag | Meaning |
|---|---|
| **[spec]** | A standard: RFC, IETF draft, WHATWG/W3C, Wayland protocol XML, the 8042 interface |
| **[code]** | Versioned source read at a pinned tag: Chromium `159.0.8154.112`, Linux `v7.0`, systemd `v259`/`v259.9`, glibc `glibc-2.43`, mutter/gnome-shell `50.1`, libinput `1.31.1`, libxkbcommon `1.13.1`, BoringSSL and QUICHE at the commits in Chromium's `DEPS` |
| **[doc]** | Vendor or project documentation and design docs |
| **[observed]** | Our captured files or a command run on the reference hardware, reproducible with [`examples/`](examples/) |
| **[illustration]** | A reasonable simplification, labeled as such |
| **[unknown]** | Not knowable from here, or not settled |

How the claims were checked:
- Five researchers each read one slice. Every line number in the notes came from `grep -n` on a raw file downloaded at its tag.
- We then re-fetched and re-read the load-bearing citations independently and found no mismatch. They were the nsswitch tokenizer, the incompatibility return, the 60 s TTL, the iOS-only omnibox feature, the synthetic 307, the prewarm URL, the testing-config QUIC hint, `atkbd`'s `.interrupt` and its tables, resolved's `CacheFromLocalhost` check, the Ozone platform choice, overlay delegation being off, the 300 ms IPv6 fallback, the HEv2/HEv3 defaults, and the WR2 trust anchor ID.
- We also ran two A/B observations to test code claims:
  - `--disable-field-trial-config` removes the QUIC hint.
  - Secure DNS switches the resolver task and drops AAAA through the IPv6 probe.

## For the visual and writing teams

### Events a reader can inspect or vary

| Event | What to show | Knob | Observable difference | Evidence |
|---|---|---|---|---|
| IRQ 1 | One byte, one interrupt | Press a key | `/proc/interrupts` i8042 count +2 per press and release | [observed] at rest, [illustration] for the delta |
| evdev packet | `MSC_SCAN 1c`, `KEY_ENTER 1`, `SYN_REPORT` | Hold the key | value 2 repeats in `evtest`; libinput hides them | [code] |
| `wl_keyboard.key` | Evdev code 28 plus the keymap fd, not a character | Change the layout | Same code, different keysym | [spec+code] |
| Autocomplete per key | Ten restarts, one default match | Type slowly or quickly | Suggest requests at least 100 ms apart | [code] |
| Synthetic 307 | A redirect that never touched the network | `#https-upgrades` off | The 307 hop vanishes | [code] |
| HSTS check | "Not preloaded" | Visit `mail.google.com` | `should_upgrade_to_ssl: true` (force-https preload entry) | [code] |
| Resolver choice | `SYSTEM` vs `DNS` task | Secure DNS "secure" | `HOST_RESOLVER_SYSTEM_TASK` → `HOST_RESOLVER_DNS_TASK` plus DoH requests | [observed] |
| HostCache hit | Lookup without I/O | Wait more than 60 s, or `touch /etc/resolv.conf` | `CACHE_HIT` → `MANAGER_JOB` | [code+observed] |
| resolved cache | `Data from: cache` vs `network` | `resolvectl query -i <link>` twice | The second query says `cache` at about 1 ms | [observed] |
| A and AAAA in one syscall | Two datagrams, one `sendmmsg` | `options single-request` | Two separate sends | [code+observed] |
| Happy Eyeballs | IPv6 tried first, instant failure | An IPv6 network | The IPv6 connect succeeds, or IPv4 races after 300 ms | [observed+code] |
| TLS key share | 1216-byte hybrid ML-KEM share | `openssl s_client -groups X25519` | The classical handshake still works | [observed] |
| ACCEPT_CH restart | `ERR_ABORTED`, then the same URL again | Warm profile | Restart gone | [observed] |
| Cached 301 | Redirect with no packet | Second visit | Redirect at +2 ms | [observed] |
| QUIC vs TCP | 1-RTT vs 2-RTT setup | `--disable-quic`, Secure DNS, second visit | `HTTP2` vs `QUIC` send-headers events | [observed] |
| Certificate path | Leaf only over QUIC, full chain over TCP | Protocol | 1 vs 3 certificates | [observed] |
| First paint before HTML end | Paint at 658 ms, HTML done at 667 ms | Throttle the network in DevTools | Gap changes | [observed] |
| Two frame producers | Browser UI and page are separate | Spinner during a slow load | UI frames continue without page frames | [code] |
| Direct scanout | Composite vs scanout | Fullscreen (F11) | mutter debug "direct scanout candidate" | [code] |

### Misleading shortcuts to avoid

1. **"The browser adds `https://`."** On Linux the omnibox produces `http://google.com/`. A browser-side HTTPS-Upgrades interceptor turns it into `https` with a synthetic 307 [code].
2. **"HSTS forces google.com to HTTPS."** There is no HSTS preload or header for `google.com`. The preload entry is pinning only [code+observed].
3. **"Enter starts DNS."** DNS, connections and even a renderer for Google may already be warm. Enter only opens a match computed earlier [code+observed].
4. **"Chrome on Linux uses its own DNS client."** Only when the nsswitch and resolv.conf lines pass its compatibility rules. One unknown service (`mymachines`) sends everything to getaddrinfo [code+observed].
5. **"The browser honors the DNS TTL."** Not on the system path: glibc drops it and Chrome uses 60 s [code].
6. **"Chrome got the HTTPS record, so it used HTTP/3."** On the system path it cannot get it. HTTP/3 came from Alt-Svc, from a field-trial hint, or, with Secure DNS, from the HTTPS RR [code+observed].
7. **"Google preloads QUIC in Chrome."** That was the Chrome for Testing testing config [code+observed].
8. **"QUIC is always one round trip."** The post-quantum ClientHello takes two datagrams. Measured handshakes took about 1.6–2 RTT [observed].
9. **"The keyboard sends ASCII" / "the kernel sends the key to the focused window."** It sends scancodes. The kernel has no windows: evdev hands the event to every reader, and the compositor picks the client [code].
10. **"`ERR_ABORTED` means the navigation was cancelled."** Here it is a client-hint restart inside one navigation [code+observed].
11. **"Commit means the page is visible"** and **"the page appears when the HTML finishes."** Commit happens before paint. The first paint came before the end of the HTML and was gated by CSS [code+observed].
12. **"The GPU draws HTML."** The GPU replays Skia operations and composites quads. HTML and layout stay on the renderer main thread [code].
13. **"The NetLog line says HTTP/1.1 301."** The response came over HTTP/2 or HTTP/3. Chrome logs a synthesized status line [observed].
14. **"Paint holding keeps the New Tab Page on screen."** For a cross-origin navigation without user activation on the page, it does not [code].

### Corrections made during the research

These were our own hypotheses before reading the code. Each was refuted or refined by evidence. They show why the tags matter.

| Hypothesis | Finding |
|---|---|
| Typed `google.com` defaults to `https://` in the omnibox | It defaults to `http://`. HTTPS-Upgrades rewrites it with a synthetic 307 (S3) |
| The QUIC hint with expiry year 293878 is a Chrome default | It is a Chrome for Testing testing field trial, `IncreaseHttp3Usage` |
| The 25 s stall is the Secret Service call timing out | Those calls time out after 3 s. 25 s is libdbus's default timeout on the service-activation call |
| `trust-ad` in resolv.conf disables Chrome's resolver | `mymachines` in nsswitch does |
| The keypress enters `atkbd_interrupt` | That function does not exist in v7.0. The path is `ps2_interrupt` → `atkbd_receive_byte` |
| Wayland key repeat is client-side | mutter repeats for `wl_keyboard` v10 clients such as Chrome 159 |

## Reuse for future journeys

The map is keyed by **mechanism** (see the `mechanism` field in [`journey-map.json`](examples/journey-map.json)), so a later journey can link to the same node and change only its parameters. This section says which parts of *this* map transfer. It makes no claim about how Google runs anything.

| Mechanism node | Kubernetes journey (for example a pod that calls a service) | Database journey (for example a client that commits a transaction) |
|---|---|---|
| `glibc.getaddrinfo`, NSS, search and `ndots` | Reused with a different resolv.conf. Kubernetes documents pod files such as `search <namespace>.svc.cluster.local svc.cluster.local cluster.local` and `options ndots:5` ([dns-pod-service.md#L48-L52](https://github.com/kubernetes/website/blob/9e0fdab8b3ce8e83d3f6b0fae55b52f6c118ec7a/content/en/docs/concepts/services-networking/dns-pod-service.md#L48-L52)) [doc]. glibc tries a name "as is" first only if `dots >= ndots` ([res_query.c#l384](https://sourceware.org/git/?p=glibc.git;a=blob;f=resolv/res_query.c;hb=glibc-2.43#l384)) [code]. So `google.com` inside such a pod goes through the search list *first*: same code, different branch. Other libcs were not studied. | Reused when the client resolves the database host name |
| `linux.udp-loopback` / UDP send | The DNS datagram goes to a cluster DNS address instead of loopback; the kernel path is the same up to routing | Not on the main path |
| `linux.tcp-connect`, `chrome.tcp-connect-job`-style fallback | Reused (pod-to-service TCP), plus a new node for service address translation, which this study did not research | Reused as is (client to server TCP) |
| `tls13.client`, certificate verification | Reused for HTTPS or mTLS between services, with a different trust store | Reused when the database protocol uses TLS; protocol framing is new |
| `linux.irq.edge`, `linux.input.evdev` | Pattern reuse: "device → IRQ → driver → wake a reader" applies to the NIC receive path | Same pattern for storage completion interrupts. The write and flush path is new research |
| `remote.sealed-box` | Use it for any component the reader cannot inspect | Use it for a managed database service |
| Evidence tags, pinned-version table, "already happened / overlap / disappear" overlays | Reuse unchanged | Reuse unchanged |

## Unknowns and next research

- **Real omnibox capture.** No headed, branded Chrome run was captured. The omnibox, prewarm and process-reuse claims rest on code. The next step is a headed `chrome://net-export` plus a Perfetto trace on a GNOME session.
- **Finch.** Stable Chrome's field-trial state (QUIC hints, prewarm parameters, predictor cutoffs) is unknown.
- **Stock Ubuntu 26.04 nsswitch.** The default `hosts:` line without `libnss-mymachines`, and whether IBus runs by default.
- **Root-only observations.** Hardware and timing data that need root: `evtest`, `bpftrace` on `ps2_interrupt`, IRQ latency, `i915_display_info`, the PSR state, resolved's `show-cache` and statistics.
- **GPU path.** Timing of raster, draw, Wayland commit and KMS flip on real hardware. The headless run used software compositing.
- **Google side.** Everything in the sealed box.

## Files

- Notes (each with scope, causal steps, overlaps, alternatives, shortcuts, inspectable events, unknowns and sources):
  - [`notes/10-omnibox-and-navigation.md`](notes/10-omnibox-and-navigation.md): keystrokes to commit, HTTPS-Upgrades, prewarm, ACCEPT_CH restart, HSTS, process selection.
  - [`notes/20-dns-deep-dive.md`](notes/20-dns-deep-dive.md): depth lens 1.
  - [`notes/30-transport-and-server.md`](notes/30-transport-and-server.md): stream jobs, Happy Eyeballs, TLS 1.3 details, QUIC, pooling, the Google boundary.
  - [`notes/40-keypress-to-kernel.md`](notes/40-keypress-to-kernel.md): depth lens 2.
  - [`notes/50-rendering-to-pixels.md`](notes/50-rendering-to-pixels.md): commit to photons.
- Observations (redacted; raw NetLogs are not committed because they contain local addresses):
  - [`observations/netlog-story-nofts.txt`](observations/netlog-story-nofts.txt) (spine), plus `-cold`, `-warm`, `-tcp` and `-doh`.
  - [`observations/netlog-requests-cold.txt`](observations/netlog-requests-cold.txt).
  - [`observations/dns-2026-12-26.txt`](observations/dns-2026-12-26.txt) and [`observations/dns-resolution-path-2026-12-26.txt`](observations/dns-resolution-path-2026-12-26.txt).
  - [`observations/http-tls-2026-12-26.txt`](observations/http-tls-2026-12-26.txt), [`observations/transport-tls-2026-12-26.txt`](observations/transport-tls-2026-12-26.txt) and [`observations/transport-quic-hint-ab-2026-12-26.txt`](observations/transport-quic-hint-ab-2026-12-26.txt).
- Examples:
  - [`examples/capture_netlogs.sh`](examples/capture_netlogs.sh): downloads Chrome for Testing 159 and captures all five variants.
  - [`examples/netlog_story.py`](examples/netlog_story.py): prints the causal story of one navigation from any NetLog, following client-hint restarts.
  - [`examples/journey-map.json`](examples/journey-map.json): the spine as data, with 43 mechanism-keyed nodes and 9 branches, for the visual team.
