# Sample: from the Enter key to an IP address

This is publishable sample copy for one event and one question, written to the method in [../study.md](../study.md). Editor's notes are in blockquotes that start with **Note**; they are not reader copy. Claims are sourced at the end and were checked on 2026-12-26.

---

## Step 1 · You press Enter

Your keyboard reports the key to the computer, and the operating system hands it to the window you're typing in: the browser. The browser reads the address bar, decides that `google.com` is a site and not a search, and turns it into a full web address such as `https://google.com/`. Now it wants to ask Google's computers for that page.

There's a problem. `google.com` is a name for people. The internet delivers messages to numbered addresses, so before the browser can send anything, it needs the number that belongs to that name.

**Ask:** [How does the browser know where to send this?] · How does a keypress reach the browser? · Why `https`?

> **Note:** The story beat introduces no technical term and ends on the problem the ladder solves. Only the first question is written here.

---

## How does the browser know where to send this?

*You left the story at step 1: the browser has a web address and nowhere to send it.*

### 1 · How it works

**The parts**

- **Name and address.** `google.com` is the name. The address is an *IP address*, a number such as `142.251.38.238` that the network can deliver to.
- **Resolver on your computer.** It asks the question but doesn't do the searching. The browser has one, and so does your operating system.
- **Recursive resolver.** A server that does the searching for you and remembers what it finds. Your network or internet provider usually runs one; public ones exist too.
- **Name servers.** Servers that each answer for one part of a name. *Root* servers know who handles `.com`. The `.com` servers know who handles `google.com`. Google's own name servers know the address of `google.com`; they are *authoritative* for it.
- **Cache.** A saved answer. Every answer comes with a *time to live* (TTL), the number of seconds it may be kept.

**The chain**

The browser first checks whether it looked up `google.com` recently. Suppose it hasn't, so it asks a recursive resolver: "What is the address of `google.com`?" The resolver checks its own cache. Suppose that's empty too. This is a *cold* lookup.

No single server knows every name, so the resolver works through the name from the right. It asks a root server. The root server doesn't know `google.com`, but it knows which servers handle `.com`, so it replies with a *referral*: ask these instead. The resolver asks a `.com` server, which refers it to Google's name servers. Those are authoritative, so they reply with the address and a TTL. The resolver passes the answer to your computer, and each of them keeps a copy until the TTL runs out. (Roughly. Section 4 shows that Chrome bends this rule.)

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Recursive resolver
    participant Root as Root server
    participant TLD as .com server
    participant G as Google's name server
    B->>R: 1. Address of google.com?
    R->>Root: 2. Address of google.com?
    Root-->>R: 3. Don't know. Ask the .com servers
    R->>TLD: 4. Address of google.com?
    TLD-->>R: 5. Don't know. Ask ns1–ns4.google.com
    R->>G: 6. Address of google.com?
    G-->>R: 7. 142.251.38.238, keep for 300 s
    R-->>B: 8. 142.251.38.238
```

*Figure 1. A cold lookup for google.com. Arrows are messages, in order. Notice that only the last server knows the answer. Every other server replies with whom to ask next.*

You may have heard DNS called the phonebook of the internet. That's a good start but a poor finish. A phonebook is one book that keeps its entries forever. DNS is spread across thousands of servers, most of which only know whom to ask next, and every copy of an answer expires.

> **Note:** Parts come before the chain (pretraining). Numbers such as "300 s" appear only in the figure. The analogy is named and its breaking point stated.

### 2 · When it doesn't happen that way

**Press Enter on google.com again a few seconds later, and none of the servers in Figure 1 hear from you.**

The browser still has the answer from a moment ago, so it uses that copy and sends no message at all. If its copy had expired, the next cache along the way would usually answer instead: one on your computer, or the recursive resolver's. The resolver goes back to the root only when it has no copy of the answer and no copy of the referrals either. Because many people share each resolver, and referrals such as "who handles `.com`" can be kept for two days, most lookups end at the first cache that has a copy, and the root servers hear only about what all those caches missed.

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Recursive resolver
    participant Root as Root server
    participant TLD as .com server
    participant G as Google's name server
    Note over B: Cache has google.com (still within its TTL)
    Note over R,G: No messages
```

*Figure 2. The same lookup with a warm cache. The browser answers from its own cache, and nothing leaves your computer. Compare with Figure 1: the eight messages were the price of not having a copy.*

**A common belief: "When a site changes its address, the change spreads across the internet."**

People call this *DNS propagation*, and it sounds right: you change a record, and an hour later the whole world has it. But no server pushes your change to anyone. DNS is pull, not push. Each cache that holds the old answer keeps using it until its TTL runs out, and only then asks again. You're not waiting for a change to spread. You're waiting for old copies to expire.

**Predict, then check.** You'll ask the same resolver for `example.com` twice, four seconds apart. The second number on each line is the TTL, in seconds. Before you run it, decide: will the second TTL be (a) the same as the first, (b) about four lower, or (c) higher?

```console
$ dig +noall +answer example.com; sleep 4; dig +noall +answer example.com
example.com.		8	IN	A	104.20.23.154
example.com.		8	IN	A	172.66.147.243
example.com.		4	IN	A	104.20.23.154
example.com.		4	IN	A	172.66.147.243
```

*Output from a Linux laptop on 26 December 2026. Your numbers will differ; the gap is what matters.*

The answer is (b). The resolver didn't ask anyone the second time. It handed back its saved copy, which is now four seconds closer to expiring. If you see the number jump back up to a round value such as 300, the copy expired and the resolver fetched a fresh one. With big public resolvers you may also reach a different server that has its own cache. `dig` asks the resolver directly, so the browser's own cache plays no part in this test.

> **Note:** The counterexample comes before the misconception, so the refutation has a mechanism to point to. The prediction is multiple choice so that a wrong choice is informative, and the real output is shown after the choice, not before.

### 3 · In real software

Here is where each part of Figure 1 lives when the browser is Chrome on Linux.

1. **The browser process starts the navigation.** The request then goes to Chrome's *network service*, which does all of Chrome's networking. Name lookups enter it through one call, `network::HostResolver::ResolveHost()`.
2. **One `HostResolverManager` serves the whole browser.** It tries fast local sources first: its own cache (the `HostCache`), then the `HOSTS` file, `/etc/hosts`.
3. **If neither has the answer, the question leaves by one of two routes.** Chrome can send the DNS query itself, using its *built-in resolver* (`net::DnsClient`), which is on by default on Linux, macOS, Windows, ChromeOS and Android. Or it can ask the operating system by calling `getaddrinfo()`. With Secure DNS (DNS over HTTPS) set to "secure", the built-in resolver is the only route, because secure requests cannot go through the system resolver.
4. **On the operating-system route, `/etc/nsswitch.conf` sets the order.** A line such as `hosts: files mymachines dns` means "check `/etc/hosts`, then local containers, then DNS". On many distributions, DNS then goes to *systemd-resolved*, a local resolver listening on `127.0.0.53` that has its own cache. Chrome reads the same file to decide whether its built-in resolver can safely stand in for the system.

*Figure 3. Where the lookup lives in Chrome on Linux. A vertical flow: navigation → network service → HostResolverManager → cache → HOSTS file → fork into the built-in resolver (with an optional Secure DNS branch) or getaddrinfo() → nsswitch.conf → systemd-resolved → recursive resolver. Notice the fork: the same question can leave by two routes, and only one of them can use Secure DNS.*

**Watch it yourself**

- `chrome://net-internals/#dns` has a **Lookup** box and a **Clear host cache** button. Clear the cache, reload a site, and the next lookup is cold again. (Its old event viewer has been removed; to record a log, use `chrome://net-export`.)
- `resolvectl query google.com` asks systemd-resolved and ends with `-- Data from: network` or `-- Data from: cache`. If it says `network` every time, your setup may forward to another resolver on the same machine, and systemd-resolved does not cache answers that come from a local address by default (`CacheFromLocalhost=no`).
- `dig +trace google.com` replays Figure 1. `dig` does the walk itself, starting at the root, so you see every referral:

```console
$ dig +trace google.com
;; Received 525 bytes from 127.0.0.53#53(127.0.0.53) in 74 ms
;; Received 1170 bytes from 193.0.14.129#53(k.root-servers.net) in 10 ms
;; Received 644 bytes from 192.26.92.30#53(c.gtld-servers.net) in 60 ms
;; Received 55 bytes from 216.239.38.10#53(ns4.google.com) in 67 ms
```

*Abridged. The four replies are: your resolver giving the list of root servers, a root server referring to `.com`, a `.com` server referring to `ns1`–`ns4.google.com`, and Google's server answering `google.com. 300 A 142.251.38.238`. Each run may pick different servers.*

### 4 · In the source

**Chrome keeps every successful answer for at least 60 seconds.**

When Chrome asks the operating system, `getaddrinfo()` returns addresses but no TTL. Chrome can't know how long the answer is good for, so it picks a number:

```cpp
// Default TTL for successful resolutions with HostResolverSystemTask.
const unsigned kCacheEntryTTLSeconds = 60;

// Default TTL for unsuccessful resolutions with HostResolverSystemTask.
const unsigned kNegativeCacheEntryTTLSeconds = 0;

// Minimum TTL for successful resolutions with HostResolverDnsTask.
const unsigned kMinimumTTLSeconds = kCacheEntryTTLSeconds;
```

*[`net/dns/host_resolver_manager_job.cc`, lines 56–63](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_resolver_manager_job.cc#56), Chromium `main` at commit `4d7cb44e`, 26 December 2026.*

The last line also governs the built-in route. When Chrome sends the query itself, it does get a real TTL, but it stores `std::max(ttl, 60 seconds)` ([line 1148](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_resolver_manager_job.cc#1148)). So the "keeps a copy until the TTL runs out" from section 1 is not quite true for Chrome:

- A site whose record has a 5-second TTL is still served from Chrome's cache for a full minute.
- A failed lookup through the operating system is not cached at all (TTL 0), so Chrome asks again next time.
- This explains a familiar puzzle. You change a DNS record, a command-line lookup already shows the new address, and Chrome keeps going to the old one for up to a minute. They are reading different caches.

> **Note:** The detail changes behavior the reader can see, it corrects a simplification that section 1 flagged, and it is pinned to a commit. Chromium also has an `OptimisticDnsForTcp` feature, on by default, whose effect on stale entries we did not trace. Until it is traced, don't claim that Chrome never uses an expired entry.

---

↩ **Back to the journey.** You left at step 1, with a web address and nowhere to send it. The browser now has an IP address for `google.com`, such as `142.251.38.238`. It came from the browser's own cache if you visited in the last minute. Otherwise it came from a resolver, which went to the root servers only if no cache had a copy. **Next, step 2: the browser opens a connection to that address.**

> **Note:** The rejoin line appears after every section in the product, not only at the bottom, so a reader can leave from any depth. Its last sentence matches the opening of step 2.

---

## Sources for this sample

Each was opened and checked on 2026-12-26. Chromium links are pinned to commit `4d7cb44e0afaacc2d206c01ddb815618aec70275`; `P` below stands for `https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275`.

| Claim | Source |
|---|---|
| Names → referrals → authoritative answer; iterative and recursive modes | [RFC 1034 §2.2](https://www.rfc-editor.org/rfc/rfc1034#section-2.2), [§4.3.1](https://www.rfc-editor.org/rfc/rfc1034#section-4.3.1) |
| TTL limits how long a record may be cached | [RFC 1034 §3.6](https://www.rfc-editor.org/rfc/rfc1034#section-3.6), [RFC 1035 §4.1.3](https://www.rfc-editor.org/rfc/rfc1035#section-4.1.3), [RFC 2181 §8](https://www.rfc-editor.org/rfc/rfc2181#section-8) |
| Root servers see only cache misses | [APNIC blog, 2025](https://blog.apnic.net/2025/03/18/the-root-of-the-dns-2/) |
| "Propagation" is caches expiring | [Julia Evans, 2021](https://jvns.ca/blog/2021/12/06/dns-doesn-t-propagate/) |
| TTL counts down on repeat queries; public resolvers have several caches | Run above; [Evans 2020](https://jvns.ca/blog/how-updating-dns-works/); [Google Public DNS performance](https://developers.google.com/speed/public-dns/docs/performance) |
| `dig +trace` follows referrals from the root | [BIND 9 manual](https://bind9.readthedocs.io/en/latest/manpages.html); run above |
| Navigation, network service, the `ResolveHost` entry point, the manager's fast local sources | `P/docs/navigation.md`, `P/services/network/README.md`, [`P/net/dns/README.md`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/README.md) |
| Cache lookup first, then HOSTS | [`P/net/dns/host_resolver_manager.cc#1483`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_resolver_manager.cc#1483) |
| Built-in resolver on by default (`kAsyncDns`) | [`P/net/base/features.cc#43`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/base/features.cc#43) |
| `getaddrinfo()` call | [`P/net/dns/address_info.cc#201`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/address_info.cc#201) |
| Secure DNS cannot use the system resolver | `P/net/dns/README.md`; [`P/net/dns/public/secure_dns_mode.h`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/public/secure_dns_mode.h) |
| Chrome reads nsswitch.conf | [`P/net/dns/dns_config_service_linux.cc#214`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/dns_config_service_linux.cc#214) |
| net-internals: Clear host cache exists, event viewer removed | [`P/chrome/browser/resources/net_internals/index.html#80`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/chrome/browser/resources/net_internals/index.html#80) |
| nsswitch order; systemd-resolved stub and cache; `CacheFromLocalhost` | [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html), [systemd-resolved.service(8)](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html), [resolved.conf(5)](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html) |
| `-- Data from:` wording | [`resolvectl.c` L247–250](https://github.com/systemd/systemd/blob/b5ee89a58965a0f3889bfc97e20ed204885f9d0a/src/resolve/resolvectl.c#L247-L250) |
| 60-second TTL; at least 60 s on the built-in route; failures not cached | [`P/net/dns/host_resolver_manager_job.cc#56`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_resolver_manager_job.cc#56), [#956](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_resolver_manager_job.cc#956), [#1148](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_resolver_manager_job.cc#1148); corroborated by [Eric Lawrence, 2022](https://textslashplain.com/2022/03/31/chromiums-dns-cache/) |

**Simplifications a reviewer should know about.** Step 1 does not describe how the address bar decides between a URL and a search, or whether it adds `https://` (out of scope here). Section 1 skips how the resolver finds the root servers in the first place (a "root hints" file, [IANA](https://www.iana.org/domains/root/servers)). It also skips IPv6 (`AAAA`) records. Chrome's cache is also partitioned by the site you're on ([`host_cache.h`](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/dns/host_cache.h#444)). Revisiting the same site hits the same partition, so the warm-cache claim holds for this journey.
