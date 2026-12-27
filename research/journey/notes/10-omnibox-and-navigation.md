# 10 — Omnibox and navigation: from keystrokes to commit

## Scope and pinned versions

- **Slice.** Chrome's browser UI and navigation layer. It starts when the omnibox gets characters and ends when the navigation commits in a renderer. DNS, transport/TLS/QUIC, kernel input, and rendering appear only at handoff points.
- **Pinned.** Google Chrome 159.0.8154.112 stable, Linux (Ubuntu 26.04.1, kernel 7.0, GNOME Wayland, x86-64). All code is cited at tag `159.0.8154.112`. All line numbers come from `grep -n` on raw files fetched at that tag.
- **Starting state.** The New Tab Page is open and the omnibox is focused. Google is the default search engine (DSE), suggestions are on, the user is signed out, and the profile has no google.com history.
- **Observations.** The captured runs are headless Chrome for Testing 159.0.8154.112, started with `https://google.com/` on the command line (I read `constants.clientInfo.command_line` in `netlog-cold.json`) [observed]. They bypass the omnibox. Because the URL already had `https://`, they also bypass the http→https upgrade. Headless mode also disables the DSE prewarm (step 5) [code][S51]. They show the network layer correctly, but they are not a recording of the typed journey.
- **Moved files at this tag.** `browser_navigator.cc` is now at `chrome/browser/ui/navigator/`, and `omnibox_edit_model.cc` is at `chrome/browser/ui/omnibox/` [code]. `components/os_crypt/sync/os_crypt_linux.cc` does not exist. Linux cookie encryption keys now come from `components/os_crypt/async/browser/freedesktop_secret_key_provider.cc` [code][S112]. The HSTS pins are in a separate `transport_security_state_static_pins.json` [code][S109].

## Causal steps

1. **A keystroke becomes inserted text.** On Linux, `InputMethodAuraLinux` passes a printable key to `TextInputClient::InsertChar` [code][S1]. The omnibox is a `views::Textfield`. `Textfield::InsertChar` calls `DoInsertChar`, which wraps the edit in `OnBeforeUserAction`/`OnAfterUserAction` [code][S2][S3]. `OmniboxViewViews` turns those calls into `OnBeforePossibleChange`/`OnAfterPossibleChange(true)` [code][S5]. It then calls `OmniboxEditModel::OnAfterPossibleChange` and `TextChanged()` [code][S6].
   *Handoff from the kernel/input slice is at `InputMethodAuraLinux::DispatchKeyEvent`.*

2. **Each change restarts autocomplete.** `OmniboxEditModel::OnAfterPossibleChange` stores the user text and calls `view_->UpdatePopup()` [code][S9]. That calls `UpdateInput` → `StartAutocomplete` [code][S7][S10]. `StartAutocomplete` builds an `AutocompleteInput` and passes `ShouldDefaultTypedNavigationsToHttps()`. It then calls `OmniboxController::StartAutocomplete` → `AutocompleteController::Start(input)` [code][S11][S12]. Separately, `TextChanged()` → `OmniboxEditModel::OnChanged()` → `ChromeOmniboxClient::OnTextChanged` [code][S13][S14]. That path feeds the predictors (step 4). All of this runs once per keystroke: ten times for `google.com` [illustration].

3. **The input is classified, and the default match is `http://google.com/`.** `AutocompleteInput` parses `google.com` as `URL` because it has a known TLD [illustration]. The input is upgraded to `https` only if `should_use_https_as_default_scheme_` is true [code][S19][S20]. That flag is `omnibox::kDefaultTypedNavigationsToHttps`, which is `enable_if(IS_IOS)`, so it is **off on Linux** [code][S21][S22]. The field-trial testing config enables it only for `ios` [code][S34]. The default desktop providers include HistoryURL, HistoryQuick, Search, Shortcuts, Bookmark, Builtin, ZeroSuggest, Keyword, and others [code][S15]. With an empty profile, the history, shortcut, and bookmark providers have nothing to return [illustration]. HistoryURLProvider always makes a `kUrlWhatYouTyped` verbatim match with relevance 1203 [code][S16][S17]. SearchProvider's search-what-you-typed match gets 850 for URL-type input [code][S18]. **The default match is therefore URL-what-you-typed, `http://google.com/`, shown as `google.com`** [code]. Whether a server suggestion could outrank it is [unknown].

4. **The predictors are consulted and do nothing.** On every change, `ChromeOmniboxClient::OnTextChanged` registers transitional matches and calls `AutocompleteActionPredictor::RecommendAction` [code][S38]. Confidence is `hits/(hits+misses)`. It is 0 when fewer than 3 hits exist for the exact (typed prefix, URL) pair [code][S41]. The cutoffs are 0.5 for prerender and 0.3 for preconnect [code][S39][S40]. An empty database gives `ACTION_NONE`: **no prerender and no preconnect from this predictor on a first visit** [code].

5. **The first result change can prewarm a Google renderer.** `OmniboxController::OnResultChanged` calls `MaybePrewarmForDefaultSearchEngine(kUserInteraction)` when `kPrewarm` is on [code][S49]. `kPrewarm` is enabled by default [code][S44]. `PrerenderManager::ShouldPrewarm` refuses in headless mode, with DevTools attached, on low memory, or when the URL is not same-origin with the DSE [code][S51]. When it is allowed, `MaybeStartPrewarmSearchResult` prerenders `https://www.google.com/search/warmup.html` [code][S50][S52]. The URL-match predicate always returns false, so this page can never be activated [code][S50]. It is still a live renderer locked to site `https://google.com`, with a warm connection to `www.google.com` [illustration]. Field trials may override it [unknown].

6. **Search suggestions go out while typing.** `SearchProvider::StartOrStopSuggestQuery` sends a suggest request unless the input is "potentially private". `google.com` has no path, port, user, or query, so it is sent [code][S35]. Requests are spaced at least 100 ms apart by default [code][S36]. They go to the Google base URL with path `/complete/` [code][S37].

7. **Enter opens the default match.** `Textfield::OnKeyPressed` first calls the controller's `HandleKeyEvent` [code][S4]. On `VKEY_RETURN` with the popup open, `OmniboxViewViews` calls `OmniboxEditModel::OpenCurrentSelection` [code][S8]. That goes to `OpenSelection` and then to `OpenMatch` [code][S62][S63]. `AcceptInput` handles only the `kNoMatch` paths, for example Ctrl+Enter [code][S8]. `OpenMatch` calls `ChromeOmniboxClient::OnAutocompleteAccept` with transition `match.transition | PAGE_TRANSITION_FROM_ADDRESS_BAR` and two flags: `added_default_scheme_to_typed_url` (false here) and "typed with http scheme" (false) [code][S64]. The client stores these flags as `LocationBar::NavigationParams` and calls `chrome::OpenCurrentURL` [code][S65]. That builds `NavigateParams` (`is_using_https_as_default_scheme`, `url_typed_with_http_scheme`) and calls `Navigate(&params)` [code][S66][S68].

8. **The browser hands off to //content.** `NavigateImpl` calls `LoadURLParamsFromNavigateParams` and then `NavigationController::LoadURLWithParams` [code][S67]. The first function creates a `ChromeNavigationUIData` with `force_no_https_upgrade = url_typed_with_http_scheme || captive-portal`, which is false here [code][S31]. In content, `LoadURLWithParamsForResult` → `NavigateWithoutEntry` → `Navigator::Navigate` [code][S69][S70]. `Navigator::Navigate` dispatches `beforeunload` if needed. Otherwise it calls `NavigationRequest::BeginNavigation()` [code][S71]. Whether the WebUI NTP has a beforeunload handler is [unknown]. I assume it has none.

9. **Prerender check, then the start throttles.** `BeginNavigation` first runs `MaybeStartPrerenderingActivationChecks()` → `PrerenderHostRegistry::FindPotentialHostToActivate` [code][S72][S73]. On a first visit nothing matches, because the warmup prerender never matches [code][S50]. `BeginNavigationImpl` → `WillStartRequest()` registers the navigation throttles and runs `kWillStartRequest` [code][S74]. Chrome adds `HttpsUpgradesNavigationThrottle` [code][S131]. It adds `TypedNavigationUpgradeThrottle` only when `kDefaultTypedNavigationsToHttps` is on [code][S33][S32]. `OnStartChecksComplete` creates and starts the `NavigationURLLoader` [code][S76].

10. **HTTPS-Upgrades rewrites http→https before any network I/O.** `NavigationURLLoaderImpl::Start` → `CreateInterceptors()` → `MaybeStartLoader` loops over the interceptors [code][S77][S78]. Chrome's embedder interceptors include `HttpsUpgradesInterceptor` [code][S79]. For `http://google.com/`, it runs these checks: the scheme is http, the host is not localhost, the hostname is unique, the URL has no explicit `http://` [code][S23][S30]. It also asks the network service `IsHSTSActiveForHost`, which returns false for google.com (step 11) [code][S23][S24]. The feature `kHttpsUpgrades` is enabled by default [code][S29]. The interceptor marks a **typed schemeless upgrade** and records `fallback_url = http://google.com/` [code][S25]. It then serves an *artificial* `307 Temporary Redirect` to `https://google.com/` with `Non-Authoritative-Reason: HttpsUpgrades`, built in the browser process with `encoded_data_length = 0` [code][S26]. **No packet is sent for `http://`.** The curl observation shows the path this avoids: `http://google.com/` → `301` → `http://www.google.com/` [observed].

11. **The artificial redirect follows the normal redirect path.** `NavigationRequest::OnRequestRedirected` recomputes the SiteInstance and calls `WillRedirectRequest`, which re-runs the throttles [code][S87][S88]. On this event, `HttpsUpgradesNavigationThrottle` starts the navigation timeout: `fallback-delay`, 3 s by default [code][S28][S29]. `FollowRedirect` follows, and the interceptor now passes `https` through [code][S89][S23]. The default network loader creates `network::URLLoader`. `ScheduleStart()` calls `net::URLRequest::Start()` [code][S80]. This is the first NetLog event: `REQUEST_ALIVE https://google.com/ priority=HIGHEST`, then `TRANSPORT_SECURITY_STATE_SHOULD_UPGRADE_TO_SSL get_sts_state_result=false` [observed: netlog-story-cold.txt].
    *Handoff to DNS/transport is at `URL_REQUEST_START_JOB`.*

12. **The 301 from google.com stays inside the same request.** google.com answers `301 location: https://www.google.com/` with `cache-control: public, max-age=2592000`, and the cache writes it [observed: cold NetLog `HTTP_CACHE_WRITE_INFO` on source 65]. The 301 reaches `NavigationURLLoaderImpl::OnReceiveRedirect` [code][S90], then `delegate_->OnRequestRedirected` [code][S128], then `NavigationRequest::OnRequestRedirected` → `WillRedirectRequest` throttles → `FollowRedirect` [code][S87][S88][S89]. The default network loader is reused across the redirect [code][S86]. The NetLog shows the same `URL_REQUEST` (source 65) continuing to `www.google.com` [observed].

13. **ACCEPT_CH restart. The hypothesis is CONFIRMED.** When the redirected request binds a stream, `URLLoader::OnConnected` → `ProcessAcceptCHFrameOnConnected` passes `TransportInfo.accept_ch_frame` to `AcceptCHFrameInterceptor` [code][S81]. That frame is the server's ALPS/HTTP/3 ACCEPT_CH. The interceptor computes which hints in the frame are missing from the request headers. If any are missing, it asks the browser over Mojo and returns `ERR_IO_PENDING` [code][S82]. `NavigationURLLoaderImpl::OnAcceptCHFrameReceived` checks the origin and the critical-hint status, adds the hint headers, and replies `net::ERR_ABORTED`. It then calls `Restart()`, which creates a new network loader and therefore a new `URL_REQUEST` [code][S83]. A restart limit returns `ERR_TOO_MANY_ACCEPT_CH_RESTARTS` [code][S83]. `kAcceptCHFrame` is enabled by default [code][S84].
    The cold run matches this exactly [observed]:
    - QUIC session 56 got `QUIC_ACCEPT_CH_FRAME_RECEIVED origin=https://www.google.com` with `Sec-CH-UA-Arch, …-Bitness, …-Model, …-WoW64, …-Platform-Version, …-Full-Version-List, Sec-CH-Prefers-Color-Scheme`.
    - Source 65's `URL_REQUEST_DELEGATE_CONNECTED` showed `accept_ch_frame = Sec-CH-UA-Arch…` and ended `net_error -3`.
    - New source 140 started in the same millisecond. It carried the seven extra `sec-ch-*` headers and reused QUIC session 56.

    The restart is not a redirect and not a new NavigationRequest. No throttle runs again [code][S83]. No request headers were sent on source 65 before the abort [observed]. It costs about 1 ms when the session is shared [observed]. With TCP (`--disable-quic`) there are **two** restarts, one at google.com and one at www.google.com. Each HTTP/2 session carried its own per-origin ACCEPT_CH [observed: netlog-tcp.json `HTTP2_SESSION_RECV_ACCEPT_CH` for both origins]. With QUIC, the google.com request was pooled onto the www.google.com session. That session's frame applied only to `www.google.com`, so only one restart happened [observed]. The warm run had no restart, because the 200's `Accept-CH` header had persisted the hints [observed: warm request carried `sec-ch-ua-arch`, `rtt`, `downlink`].

14. **Response and process selection.** The 200 for `www.google.com` arrives about 947 ms after the request starts in the cold run [observed]. `OnResponseStarted` → `WillProcessResponse` throttles → renderer selection [code][S126][S127]. docs/navigation.md describes the same order under "Commit" [doc][S104]. The site is scheme + eTLD+1, so `google.com` and `www.google.com` are both site `https://google.com` [code][S91]. The process-model doc defines sites the same way [doc][S106]. The current frame is the WebUI NTP. Moving from WebUI bindings to a web URL forces a security BrowsingInstance swap and a different process [code][S93]. Strict site-per-process is on for desktop [code][S92]. Which process is used:
    - `kReusePrerenderingProcessForMainFrames` is on by default. It reuses a same-site process that hosts only prerendered frames, such as the step 5 warmup [code][S94][S95].
    - Otherwise, the spare renderer is used if one exists [code][S99][S59].
      The process-model doc describes the spare as a live renderer that is not yet locked to a site [doc][S107].
    - Otherwise, a new process starts [code][S99].
    - The process-per-site threshold policy is on for desktop. Chrome limits it to DSE results-page and prewarm URLs (`kProcessPerSiteForDSE`), so it should not apply to the `google.com` homepage [code][S96][S97][S98].

    Which branch wins on a real desktop is [unknown], because no omnibox trace was captured.

15. **Commit.** `NavigationRequest::CommitNavigation` → `RenderFrameHostImpl::CommitNavigation` → `SendCommitNavigation` → `GetCommitNavigationClient()->CommitNavigation(...)` over Mojo to the renderer's `RenderFrameImpl::CommitNavigation` [code][S129][S130][S101][S103]. The renderer creates the document and replies. `RenderFrameHostImpl::DidCommitNavigation` marks the authoritative commit [code][S102]. **Commit is the moment the browser changes its security state, history entry, and URL to the new document. It happens before parsing, layout, or first paint, which belong to the "loading" phase** [doc][S104][S105]. *Handoff to the rendering slice is at `RenderFrameImpl::CommitNavigation`.*

## Before Enter / can overlap / can disappear

| What | Trigger and condition | On by default in 159 on Linux? | Evidence |
|---|---|---|---|
| Suggest requests to `www.google.com/complete/` | Each keystroke, at least 100 ms apart; skipped if the input looks private | Yes, when suggestions are on | [code][S35][S36][S37] |
| AutocompleteActionPredictor → **DUI prerender** | `confidence ≥ 0.5` (feature param `prerender_dui_confidence_cutoff`) and ≥3 hits for the (prefix, URL) pair. `kOmniboxDuiPrerendering` must be on. Skipped if DevTools is attached. Search matches are downgraded to preconnect | The feature is on, but it is inert in a fresh profile because confidence is 0 | [code][S39][S41][S40][S45][S122][S43] |
| AutocompleteActionPredictor → preconnect | `confidence ≥ 0.3` → `LoadingPredictor::PrepareForPageLoad(OMNIBOX)` | Same: inert on first visit | [code][S39][S47][S48] |
| Cutoff override | `AutocompleteActionPredictorConfidenceCutoff` | Disabled by default [code][S46]; field-trial values [unknown] | [code][S46] |
| **DSE prewarm** (`/search/warmup.html` prerender) | First omnibox result change. Not in headless, not with DevTools, DSE origin must match | Yes (`kPrewarm`); field trial may change it | [code][S44][S49][S50][S51][S52] |
| Search prefetch / prerender of SRPs | Only for search matches with a server prefetch/prerender hint | Yes (`kSearchPrefetchServicePrefetching`); does not apply to a URL default match | [code][S55][S56][S57] |
| SearchEnginePreconnector | Preconnects to the DSE origin, with `NetworkAnonymizationKey::CreateSameSite`, 5 s after startup on desktop, foreground only, requires the suggest pref | Yes (`kPreconnectToSearch`) | [code][S53][S54] |
| LoadingPredictor at navigation start | Always adds the navigated URL's origin to the preconnect set | Yes | [code][S48] |
| Spare renderer | Kept when site-per-process and `kSpareRendererForSitePerProcess` are on | Yes | [code][S58][S59] |
| NTP fetches from Google | OneGoogleBar `https://www.google.com/async/newtab_ogb?hl=…`, doodle `…/async/ddljson` | Yes with Google DSE. Whether their sessions are reused: [unknown] (connection partitioning by NIK is disabled by default) | [code][S60][S61][S119] |

**Observed preconnect.** In the cold run, a `HTTP_STREAM_JOB_CONTROLLER is_preconnect=true url=https://www.google.com/` (NAK `https://google.com same_site`) began about 22 ms before the main request. It opened the QUIC session that the main request later used [observed]. Which trigger issued it is [unknown]. The SearchEnginePreconnector's 5 s desktop delay makes that preconnector unlikely [code][S53]. The two `is_preconnect=true` jobs for `https://google.com/` match LoadingPredictor's "add initial URL" behavior [code][S48].

## Alternatives (branches off the main path)

- **A. Second and later visits.** The cached 301 is served with no network round trip [observed: warm `HTTP_CACHE_READ_INFO`, redirect at +2 ms]. Persisted client hints remove the ACCEPT_CH restart [observed]. After ≥3 omnibox hits, typing a prefix starts a DUI prerender of the destination [code][S39][S41][S42][S43]. On Enter, `MaybeStartPrerenderingActivationChecks` → `ReserveHostToActivate` [code][S73][S124]. The throttles are not registered for page activations [code][S74]. The loader becomes `kNoopForPrerender`, built from the prerender's stored response head [code][S75]. `CommitNavigation` then branches to `CommitPageActivation()` with no new network request [code][S100]. The prerender destination is `http://google.com/`, so whether its cross-origin redirect to `www.google.com` is still allowed and activatable is [unknown].
- **B. HTTPS fails.** Cert errors and other net errors fall back to `fallback_url` (`http://google.com/`) through another artificial 307. Without an interstitial, Chrome silently allowlists the host [code][S27]. Hostname-resolution errors and offline errors do not fall back when the interstitial is enabled [code][S27]. **For a typed schemeless upgrade, `ERR_TIMED_OUT` does not fall back** (`kHttpsUpgradesTypedSchemelessNavigationNoTimeoutFallback`, on) [code][S27][S29]. The resulting UX is [unknown].
- **C. HTTPS-First Mode (warning mode).** If enabled (by the user, by auto-enable heuristics, or by balanced mode), fallback shows a dialog or interstitial, and the fallback timer uses `ask-before-http-fallback-delay` (5 s) [code][S28][S29]. The default state for a fresh profile is [unknown]. The auto-enable features are on [code][S29].
- **D. The user types `http://google.com`.** `force_no_https_upgrade` is set. The interceptor exempts and allowlists the host, [code][S30][S31]. The request then follows the plain-http 301 chain seen with curl [observed].
- **E. Field trial turns on `OmniboxDefaultTypedNavigationsToHttps`.** The omnibox itself emits `https://google.com/`, and `TypedNavigationUpgradeThrottle` (3 s timeout param) handles fallback [code][S19][S32][S33].
- **F. QUIC disabled or broken.** TCP+TLS with two ACCEPT_CH restarts [observed].
- **G. DevTools ever attached.** Prewarm is off, DUI prerender is skipped, and main-frame process reuse is blocked unless `kMainFrameProcessReuseAllowDevToolsAttached` is on [code][S51][S122][S94][S121].
- **H. Keyring stall. CONFIRMED with a correction.** The cookie store's load waits for `CookieCryptoDelegate::Init` [code][S116]. Chrome wires the cookie encryption manager into the profile NetworkContext [code][S117]. On Linux, `FreedesktopSecretKeyProvider` uses `PosixKeyProvider` for `--password-store=basic`. Otherwise it picks libsecret or KWallet [code][S112]. Its Secret Service method calls have a **3 s** timeout [code][S111]. But `CheckForServiceAndStart` → `StartServiceByName` and `ListActivatableNames` use `TIMEOUT_USE_DEFAULT` (-1) [code][S113][S114][S115]. In libdbus, that default is `_DBUS_DEFAULT_TIMEOUT_VALUE (25 * 1000)` ms [code][S118]. A 25 s stall fits a hung D-Bus activation of `org.freedesktop.secrets`. It does not fit the 3 s method calls [illustration]. Which call stalled in our run is [unknown]. The libdbus version on Ubuntu 26.04 was not checked.

## Misleading shortcuts

1. **"The omnibox turns `google.com` into `https://`."** Not on Linux in 159. The omnibox emits `http://google.com/`. The `HttpsUpgradesInterceptor` in the URL loader serves an internal 307 to https [code][S21][S25][S26]. This is separate from HSTS and from HTTPS-First warnings [code][S23][S24].
2. **"HSTS preload forces google.com to HTTPS."** The preload JSON has no `google.com` or `www.google.com` entry. Only selected subtrees are listed, for example `{ "name": "mail.google.com", "policy": "google", "mode": "force-https", "include_subdomains": true }` [code][S108]. The pins file has `{ "name": "google.com", "include_subdomains": true, "pins": "google" }`. That entry is pinning, not force-https [code][S110][S109]. Neither response carried `Strict-Transport-Security` [observed: cold NetLog headers; curl].
3. **"The `ERR_ABORTED` is a cancelled or duplicate navigation."** It is the ACCEPT_CH restart inside one NavigationRequest (step 13) [code][S83]. The NetLog shows it with the extra hints on the new request [observed].
4. **"A redirect starts a new navigation."** Both the artificial 307 and the server 301 stay in the same NavigationRequest. They re-run `WillRedirectRequest` throttles and recompute the SiteInstance [code][S87][S88].
5. **"Commit means the page is visible."** Commit is the browser's acknowledgement that a document now exists. Painting happens later [doc][S104][S105].
6. **"www.google.com is a different site, so the redirect forces a process swap."** Same site, same process lock [code][S91]. The swap happens because the navigation leaves the WebUI NTP [code][S93].
7. **"Typing a URL prerenders it."** Only after ≥3 learned hits with ≥0.5 confidence [code][S39][S41].
8. **"DNS and connection setup start at Enter."** The prewarm and the DSE preconnector can warm DNS and the `www.google.com` session first [code][S50][S54]. A preconnect did so in the cold run [observed].
9. **"Our headless NetLogs show what the omnibox does."** They start from a command-line `https://` URL [observed]. Headless mode also disables prewarm [code][S51].

## Inspectable and variable events

- **chrome://flags** (names verified in `about_flags.cc`): `#https-upgrades` [S120a], `#default-search-engine-prewarm` [S120b], `#omnibox-dui-prerendering` [S120c], `#omnibox-search-prefetch` [S120d], `#https-first-balanced-mode` [S120e], `#enable-process-per-site-up-to-main-frame-threshold` [S120f] [code]. Turning off `https-upgrades` removes the 307 hop and any fallback [code][S23]. Turning off prewarm removes the `warmup.html` prerender [code][S51]. There is **no** flag entry for `OmniboxDefaultTypedNavigationsToHttps` [observed: grep of about_flags.cc].
- **Command line.** The two-argument `BASE_FEATURE(kX, …)` form derives the name `X` [code][S125]. So `--disable-features=HttpsUpgrades,Prewarm,AcceptCHFrame,ReusePrerenderingProcessForMainFrames` toggles the mechanisms above, and `--enable-features=OmniboxDefaultTypedNavigationsToHttps` gives branch E [code]. `--password-store=basic` skips the Secret Service [code][S112].
- **chrome://net-export → netlog_story.py.** Look for:
  - `QUIC_ACCEPT_CH_FRAME_RECEIVED` or `HTTP2_SESSION_RECV_ACCEPT_CH`, followed by `URL_REQUEST_DELEGATE_CONNECTED {"net_error": -3}` and a new `REQUEST_ALIVE` (restart).
  - `HTTP_CACHE_READ_INFO` with no `SEND_REQUEST_HEADERS` (cached 301).
  - `is_preconnect: true` stream jobs.

  The artificial 307 is built in the browser process, not by `net::URLRequest`, so it should not appear as a URL_REQUEST [code][S26]. That was not observed, because no capture was typed.
- **chrome://predictors.** Shows the AutocompleteActionPredictor table. The source comment says its UI mirrors the 0.5/0.3 cutoffs [code][S39].
- **chrome://process-internals and the Task Manager.** Show the process lock `https://google.com`, any `warmup.html` prerender process, and whether it is reused [illustration].
- **DevTools.** Opening DevTools changes the result. It disables prewarm and DUI prerender and blocks process reuse (branch G) [code].

## Unknowns

- Whether a server suggestion can displace the URL-what-you-typed default match for `google.com`.
- The trigger for the early `www.google.com` preconnect in headless runs.
- Field-trial state on a real stable Linux client for `Prewarm`, the `PreconnectToSearch` params, `OffloadAcceptCHFrameCheck` (a Linux experiment exists in the testing config), and predictor cutoffs.
- Which renderer process commits `www.google.com` (reused prewarm process, spare, or new) on a real omnibox run.
- Whether HTTPS-First warning mode is on in a fresh profile.
- What a typed-schemeless `ERR_TIMED_OUT` shows the user.
- Whether the NTP's browser-process fetches share sessions with the main navigation.
- Which D-Bus call caused the 25 s stall.
- No real (non-headless) omnibox NetLog was captured. Every omnibox-path claim rests on code.

## Sources

All Chromium links are GitHub mirror permalinks at tag `159.0.8154.112`. I fetched each file from `raw.githubusercontent.com` at that tag and took every line range from `grep -n`/`sed -n` on it.

- **S1**: `ui/base/ime/linux/input_method_auralinux.cc` L286-L290. <https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ime/linux/input_method_auralinux.cc#L286-L290>
- **S2**: `ui/views/controls/textfield/textfield.cc` L1808-L1826. <https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L1808-L1826>
- **S3**: `ui/views/controls/textfield/textfield.cc` L2252-L2260. <https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L2252-L2260>
- **S4**: `ui/views/controls/textfield/textfield.cc` L829-L841. <https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L829-L841>
- **S5**: `chrome/browser/ui/views/omnibox/omnibox_view_views.cc` L2431-L2437. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2431-L2437>
- **S6**: `chrome/browser/ui/views/omnibox/omnibox_view_views.cc` L1345-L1377. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L1345-L1377>
- **S7**: `chrome/browser/ui/views/omnibox/omnibox_view_views.cc` L1130-L1133. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L1130-L1133>
- **S8**: `chrome/browser/ui/views/omnibox/omnibox_view_views.cc` L2248-L2291. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2248-L2291>
- **S9**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L1728-L1792. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1728-L1792>
- **S10**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L629-L660. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L629-L660>
- **S11**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L720-L764. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L720-L764>
- **S12**: `chrome/browser/ui/omnibox/omnibox_controller.cc` L82-L89. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_controller.cc#L82-L89>
- **S13**: `chrome/browser/ui/omnibox/omnibox_view.cc` L296-L299. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_view.cc#L296-L299>
- **S14**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L478-L488. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L478-L488>
- **S15**: `components/omnibox/browser/autocomplete_classifier.cc` L55-L122. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/autocomplete_classifier.cc#L55-L122>
- **S16**: `components/omnibox/browser/history_url_provider.cc` L455-L476. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/history_url_provider.cc#L455-L476>
- **S17**: `components/omnibox/browser/history_url_provider.cc` L279-L281. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/history_url_provider.cc#L279-L281>
- **S18**: `components/omnibox/browser/search_provider.cc` L1405-L1412. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/search_provider.cc#L1405-L1412>
- **S19**: `components/omnibox/browser/autocomplete_input.cc` L186-L213. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/autocomplete_input.cc#L186-L213>
- **S20**: `components/omnibox/browser/autocomplete_input.cc` L624-L660. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/autocomplete_input.cc#L624-L660>
- **S21**: `components/omnibox/common/omnibox_features.cc` L393-L395. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/common/omnibox_features.cc#L393-L395>
- **S22**: `chrome/browser/ui/omnibox/chrome_omnibox_client.cc` L417-L419. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L417-L419>
- **S23**: `chrome/browser/ssl/https_upgrades_interceptor.cc` L300-L463. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L300-L463>
- **S24**: `chrome/browser/ssl/https_upgrades_interceptor.cc` L497-L501. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L497-L501>
- **S25**: `chrome/browser/ssl/https_upgrades_interceptor.cc` L736-L763. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L736-L763>
- **S26**: `chrome/browser/ssl/https_upgrades_interceptor.cc` L104-L127. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L104-L127>
- **S27**: `chrome/browser/ssl/https_upgrades_interceptor.cc` L840-L918. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L840-L918>
- **S28**: `chrome/browser/ssl/https_upgrades_navigation_throttle.cc` L270-L285. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_navigation_throttle.cc#L270-L285>
- **S29**: `chrome/common/chrome_features.cc` L1219-L1257. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L1219-L1257>
- **S30**: `chrome/browser/ssl/https_upgrades_interceptor.cc` L249-L275. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L249-L275>
- **S31**: `chrome/browser/ui/navigator/browser_navigator_params_utils.cc` L74-L88. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/navigator/browser_navigator_params_utils.cc#L74-L88>
- **S32**: `chrome/browser/ssl/typed_navigation_upgrade_throttle.cc` L70-L108. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/typed_navigation_upgrade_throttle.cc#L70-L108>
- **S33**: `chrome/browser/chrome_content_browser_client_navigation_throttles.cc` L463-L465. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client_navigation_throttles.cc#L463-L465>
- **S34**: `testing/variations/fieldtrial_testing_config.json` L13638-L13650. <https://github.com/chromium/chromium/blob/159.0.8154.112/testing/variations/fieldtrial_testing_config.json#L13638-L13650>
- **S35**: `components/omnibox/browser/search_provider.cc` L751-L820. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/search_provider.cc#L751-L820>
- **S36**: `components/omnibox/browser/omnibox_field_trial.cc` L559-L559. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/omnibox_field_trial.cc#L559-L559>
- **S37**: `components/search_engines/search_terms_data.cc` L141-L148. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/search_engines/search_terms_data.cc#L141-L148>
- **S38**: `chrome/browser/ui/omnibox/chrome_omnibox_client.cc` L826-L869. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L826-L869>
- **S39**: `chrome/browser/predictors/autocomplete_action_predictor.cc` L66-L83. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L66-L83>
- **S40**: `chrome/browser/predictors/autocomplete_action_predictor.cc` L236-L263. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L236-L263>
- **S41**: `chrome/browser/predictors/autocomplete_action_predictor.cc` L646-L675. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L646-L675>
- **S42**: `chrome/browser/predictors/autocomplete_action_predictor.cc` L208-L233. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L208-L233>
- **S43**: `chrome/browser/preloading/prerender/prerender_manager.cc` L328-L378. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_manager.cc#L328-L378>
- **S44**: `chrome/browser/preloading/preloading_features.cc` L9-L9. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/preloading_features.cc#L9-L9>
- **S45**: `chrome/browser/preloading/preloading_features.cc` L59-L59. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/preloading_features.cc#L59-L59>
- **S46**: `chrome/browser/browser_features.cc` L22-L23. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/browser_features.cc#L22-L23>
- **S47**: `chrome/browser/ui/omnibox/chrome_omnibox_client.cc` L1150-L1160. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L1150-L1160>
- **S48**: `chrome/browser/predictors/loading_predictor.cc` L187-L246. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/loading_predictor.cc#L187-L246>
- **S49**: `chrome/browser/ui/omnibox/omnibox_controller.cc` L125-L139. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_controller.cc#L125-L139>
- **S50**: `chrome/browser/preloading/prerender/prerender_manager.cc` L383-L455. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_manager.cc#L383-L455>
- **S51**: `chrome/browser/preloading/prerender/prerender_manager.cc` L617-L670. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_manager.cc#L617-L670>
- **S52**: `chrome/browser/chrome_content_browser_client.cc` L1567-L1575. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client.cc#L1567-L1575>
- **S53**: `chrome/browser/navigation_predictor/search_engine_preconnector.cc` L101-L107. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/navigation_predictor/search_engine_preconnector.cc#L101-L107>
- **S54**: `chrome/browser/navigation_predictor/search_engine_preconnector.cc` L360-L460. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/navigation_predictor/search_engine_preconnector.cc#L360-L460>
- **S55**: `chrome/browser/ui/omnibox/chrome_omnibox_client.cc` L684-L704. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L684-L704>
- **S56**: `chrome/browser/preloading/prefetch/search_prefetch/search_prefetch_service.cc` L114-L122. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prefetch/search_prefetch/search_prefetch_service.cc#L114-L122>
- **S57**: `chrome/browser/preloading/prefetch/search_prefetch/field_trial_settings.cc` L44-L45. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prefetch/search_prefetch/field_trial_settings.cc#L44-L45>
- **S58**: `content/public/common/content_features.cc` L1280-L1280. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/public/common/content_features.cc#L1280-L1280>
- **S59**: `content/browser/renderer_host/render_process_host_impl.cc` L3632-L3657. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_process_host_impl.cc#L3632-L3657>
- **S60**: `chrome/browser/new_tab_page/one_google_bar/one_google_bar_loader_impl.cc` L315-L323. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/new_tab_page/one_google_bar/one_google_bar_loader_impl.cc#L315-L323>
- **S61**: `components/search_provider_logos/google_logo_api.cc` L39-L55. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/search_provider_logos/google_logo_api.cc#L39-L55>
- **S62**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L1066-L1080. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1066-L1080>
- **S63**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L1057-L1062. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1057-L1062>
- **S64**: `chrome/browser/ui/omnibox/omnibox_edit_model.cc` L2920-L2935. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L2920-L2935>
- **S65**: `chrome/browser/ui/omnibox/chrome_omnibox_client.cc` L948-L995. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L948-L995>
- **S66**: `chrome/browser/ui/browser_commands.cc` L1235-L1272. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/browser_commands.cc#L1235-L1272>
- **S67**: `chrome/browser/ui/navigator/browser_navigator.cc` L1078-L1085. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/navigator/browser_navigator.cc#L1078-L1085>
- **S68**: `chrome/browser/ui/navigator/browser_navigator.cc` L1294-L1297. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/navigator/browser_navigator.cc#L1294-L1297>
- **S69**: `content/browser/renderer_host/navigation_controller_impl.cc` L1775-L1836. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_controller_impl.cc#L1775-L1836>
- **S70**: `content/browser/renderer_host/navigation_controller_impl.cc` L4505-L4513. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_controller_impl.cc#L4505-L4513>
- **S71**: `content/browser/renderer_host/navigator.cc` L1047-L1056. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigator.cc#L1047-L1056>
- **S72**: `content/browser/renderer_host/navigation_request.cc` L2616-L2661. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L2616-L2661>
- **S73**: `content/browser/renderer_host/navigation_request.cc` L2794-L2825. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L2794-L2825>
- **S74**: `content/browser/renderer_host/navigation_request.cc` L9766-L9812. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L9766-L9812>
- **S75**: `content/browser/renderer_host/navigation_request.cc` L6563-L6585. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L6563-L6585>
- **S76**: `content/browser/renderer_host/navigation_request.cc` L6618-L6674. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L6618-L6674>
- **S77**: `content/browser/loader/navigation_url_loader_impl.cc` L749-L820. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L749-L820>
- **S78**: `content/browser/loader/navigation_url_loader_impl.cc` L856-L893. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L856-L893>
- **S79**: `chrome/browser/chrome_content_browser_client.cc` L7094-L7131. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client.cc#L7094-L7131>
- **S80**: `services/network/url_loader.cc` L755-L770. <https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/url_loader.cc#L755-L770>
- **S81**: `services/network/url_loader.cc` L934-L956. <https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/url_loader.cc#L934-L956>
- **S82**: `services/network/accept_ch_frame_interceptor.cc` L106-L156. <https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/accept_ch_frame_interceptor.cc#L106-L156>
- **S83**: `content/browser/loader/navigation_url_loader_impl.cc` L1820-L1996. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L1820-L1996>
- **S84**: `services/network/public/cpp/features.cc` L124-L128. <https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/public/cpp/features.cc#L124-L128>
- **S86**: `content/browser/loader/navigation_url_loader_impl.cc` L823-L850. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L823-L850>
- **S87**: `content/browser/renderer_host/navigation_request.cc` L4245-L4275. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L4245-L4275>
- **S88**: `content/browser/renderer_host/navigation_request.cc` L9817-L9840. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L9817-L9840>
- **S89**: `content/browser/renderer_host/navigation_request.cc` L6983-L6983. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L6983-L6983>
- **S90**: `content/browser/loader/navigation_url_loader_impl.cc` L1644-L1647. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L1644-L1647>
- **S91**: `content/browser/site_info.cc` L1351-L1357. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/site_info.cc#L1351-L1357>
- **S92**: `chrome/common/chrome_features.cc` L1725-L1731. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L1725-L1731>
- **S93**: `content/browser/renderer_host/render_frame_host_manager.cc` L2801-L2812. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L2801-L2812>
- **S94**: `content/browser/renderer_host/render_frame_host_manager.cc` L400-L490. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L400-L490>
- **S95**: `content/common/features.cc` L719-L722. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/common/features.cc#L719-L722>
- **S96**: `content/public/common/content_features.cc` L1094-L1100. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/public/common/content_features.cc#L1094-L1100>
- **S97**: `chrome/common/chrome_features.cc` L1748-L1754. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L1748-L1754>
- **S98**: `chrome/browser/preloading/prerender/prerender_utils.cc` L39-L73. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_utils.cc#L39-L73>
- **S99**: `content/browser/renderer_host/render_process_host_impl.cc` L5492-L5593. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_process_host_impl.cc#L5492-L5593>
- **S100**: `content/browser/renderer_host/navigation_request.cc` L7588-L7590. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L7588-L7590>
- **S101**: `content/browser/renderer_host/render_frame_host_impl.cc` L18109-L18256. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_impl.cc#L18109-L18256>
- **S102**: `content/browser/renderer_host/render_frame_host_impl.cc` L18327-L18327. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_impl.cc#L18327-L18327>
- **S103**: `content/renderer/render_frame_impl.cc` L2672-L2672. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/renderer/render_frame_impl.cc#L2672-L2672>
- **S104**: `docs/navigation.md` L74-L100. <https://github.com/chromium/chromium/blob/159.0.8154.112/docs/navigation.md#L74-L100>
- **S105**: `docs/navigation.md` L104-L122. <https://github.com/chromium/chromium/blob/159.0.8154.112/docs/navigation.md#L104-L122>
- **S106**: `docs/process_model_and_site_isolation.md` L144-L149. <https://github.com/chromium/chromium/blob/159.0.8154.112/docs/process_model_and_site_isolation.md#L144-L149>
- **S107**: `docs/process_model_and_site_isolation.md` L476-L479. <https://github.com/chromium/chromium/blob/159.0.8154.112/docs/process_model_and_site_isolation.md#L476-L479>
- **S108**: `net/http/transport_security_state_static.json` L94-L98. <https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/transport_security_state_static.json#L94-L98>
- **S109**: `net/http/transport_security_state_static_pins.json` L44-L66. <https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/transport_security_state_static_pins.json#L44-L66>
- **S110**: `net/http/transport_security_state_static_pins.json` L669-L673. <https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/transport_security_state_static_pins.json#L669-L673>
- **S111**: `components/os_crypt/async/browser/freedesktop_secret_key_provider.h` L100-L100. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/os_crypt/async/browser/freedesktop_secret_key_provider.h#L100-L100>
- **S112**: `components/os_crypt/async/browser/freedesktop_secret_key_provider.cc` L281-L295. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/os_crypt/async/browser/freedesktop_secret_key_provider.cc#L281-L295>
- **S113**: `components/os_crypt/async/browser/freedesktop_secret_key_provider.cc` L328-L333. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/os_crypt/async/browser/freedesktop_secret_key_provider.cc#L328-L333>
- **S114**: `components/dbus/utils/check_for_service_and_start.cc` L46-L97. <https://github.com/chromium/chromium/blob/159.0.8154.112/components/dbus/utils/check_for_service_and_start.cc#L46-L97>
- **S115**: `dbus/object_proxy.h` L69-L72. <https://github.com/chromium/chromium/blob/159.0.8154.112/dbus/object_proxy.h#L69-L72>
- **S116**: `net/extras/sqlite/sqlite_persistent_cookie_store.cc` L743-L752. <https://github.com/chromium/chromium/blob/159.0.8154.112/net/extras/sqlite/sqlite_persistent_cookie_store.cc#L743-L752>
- **S117**: `chrome/browser/net/profile_network_context_service.cc` L1417-L1419. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/profile_network_context_service.cc#L1417-L1419>
- **S118**: libdbus `main` branch, line 48 (`_DBUS_DEFAULT_TIMEOUT_VALUE`); not pinned to Ubuntu's libdbus version. <https://gitlab.freedesktop.org/dbus/dbus/-/raw/main/dbus/dbus-connection-internal.h>
- **S119**: `net/base/features.cc` L236-L237. <https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L236-L237>
- **S120a**: `chrome/browser/about_flags.cc` L9211-L9213. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L9211-L9213>
- **S120b**: `chrome/browser/about_flags.cc` L11997-L12000. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L11997-L12000>
- **S120c**: `chrome/browser/about_flags.cc` L13878-L13880. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L13878-L13880>
- **S120d**: `chrome/browser/about_flags.cc` L8871-L8875. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L8871-L8875>
- **S120e**: `chrome/browser/about_flags.cc` L9195-L9199. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L9195-L9199>
- **S120f**: `chrome/browser/about_flags.cc` L9958-L9962. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L9958-L9962>
- **S121**: `content/common/features.cc` L515-L516. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/common/features.cc#L515-L516>
- **S122**: `chrome/browser/ui/omnibox/chrome_omnibox_client.cc` L1135-L1148. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L1135-L1148>
- **S124**: `content/browser/renderer_host/navigation_request.cc` L2847-L2872. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L2847-L2872>
- **S125**: `base/feature.h` L66-L72. <https://github.com/chromium/chromium/blob/159.0.8154.112/base/feature.h#L66-L72>
- **S126**: `content/browser/renderer_host/navigation_request.cc` L5241-L5241. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L5241-L5241>
- **S127**: `content/browser/renderer_host/navigation_request.cc` L9861-L9861. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L9861-L9861>
- **S128**: `content/browser/loader/navigation_url_loader_impl.cc` L2594-L2600. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L2594-L2600>
- **S129**: `content/browser/renderer_host/navigation_request.cc` L7905-L7910. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L7905-L7910>
- **S130**: `content/browser/renderer_host/render_frame_host_impl.cc` L13811-L13811. <https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_impl.cc#L13811-L13811>
- **S131**: `chrome/browser/chrome_content_browser_client_navigation_throttles.cc` L589-L592. <https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client_navigation_throttles.cc#L589-L592>

Observations (read, and re-analysed with my own scripts):
- `research/journey/observations/netlog-story-cold.txt`, `netlog-story-warm.txt`, `netlog-story-tcp.txt`, `netlog-requests-cold.txt`, `http-tls-2026-12-26.txt`.
- The raw NetLog JSON behind them (`netlog-cold.json`, `netlog-warm.json`, `netlog-tcp.json`) lives in session scratch, which is not durable. I queried events by source ID (65/140 cold, 55 warm, 55/84/104 TCP). The raw files contain local addresses, so do not commit them.

Could not open or not present at the tag (HTTP 404): `chrome/browser/ui/browser_navigator.cc` (moved to `chrome/browser/ui/navigator/`), `components/os_crypt/sync/os_crypt_linux.cc` (replaced by `os_crypt/async`), `content/browser/spare_render_process_host_manager_impl.cc` (it is under `renderer_host/`), `chrome/browser/predictors/preconnect_manager.cc`, `components/search_engines/prepopulated_engines.json`, and `third_party/search_engines_data/resources/definitions/prepopulated_engines.json`. So I did not quote the exact Google suggest URL template.

[S1]: https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ime/linux/input_method_auralinux.cc#L286-L290
[S2]: https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L1808-L1826
[S3]: https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L2252-L2260
[S4]: https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L829-L841
[S5]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2431-L2437
[S6]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L1345-L1377
[S7]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L1130-L1133
[S8]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2248-L2291
[S9]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1728-L1792
[S10]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L629-L660
[S11]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L720-L764
[S12]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_controller.cc#L82-L89
[S13]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_view.cc#L296-L299
[S14]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L478-L488
[S15]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/autocomplete_classifier.cc#L55-L122
[S16]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/history_url_provider.cc#L455-L476
[S17]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/history_url_provider.cc#L279-L281
[S18]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/search_provider.cc#L1405-L1412
[S19]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/autocomplete_input.cc#L186-L213
[S20]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/autocomplete_input.cc#L624-L660
[S21]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/common/omnibox_features.cc#L393-L395
[S22]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L417-L419
[S23]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L300-L463
[S24]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L497-L501
[S25]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L736-L763
[S26]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L104-L127
[S27]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L840-L918
[S28]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_navigation_throttle.cc#L270-L285
[S29]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L1219-L1257
[S30]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/https_upgrades_interceptor.cc#L249-L275
[S31]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/navigator/browser_navigator_params_utils.cc#L74-L88
[S32]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ssl/typed_navigation_upgrade_throttle.cc#L70-L108
[S33]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client_navigation_throttles.cc#L463-L465
[S34]: https://github.com/chromium/chromium/blob/159.0.8154.112/testing/variations/fieldtrial_testing_config.json#L13638-L13650
[S35]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/search_provider.cc#L751-L820
[S36]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/omnibox/browser/omnibox_field_trial.cc#L559-L559
[S37]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/search_engines/search_terms_data.cc#L141-L148
[S38]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L826-L869
[S39]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L66-L83
[S40]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L236-L263
[S41]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L646-L675
[S42]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/autocomplete_action_predictor.cc#L208-L233
[S43]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_manager.cc#L328-L378
[S44]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/preloading_features.cc#L9-L9
[S45]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/preloading_features.cc#L59-L59
[S46]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/browser_features.cc#L22-L23
[S47]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L1150-L1160
[S48]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/predictors/loading_predictor.cc#L187-L246
[S49]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_controller.cc#L125-L139
[S50]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_manager.cc#L383-L455
[S51]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_manager.cc#L617-L670
[S52]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client.cc#L1567-L1575
[S53]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/navigation_predictor/search_engine_preconnector.cc#L101-L107
[S54]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/navigation_predictor/search_engine_preconnector.cc#L360-L460
[S55]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L684-L704
[S56]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prefetch/search_prefetch/search_prefetch_service.cc#L114-L122
[S57]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prefetch/search_prefetch/field_trial_settings.cc#L44-L45
[S58]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/public/common/content_features.cc#L1280-L1280
[S59]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_process_host_impl.cc#L3632-L3657
[S60]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/new_tab_page/one_google_bar/one_google_bar_loader_impl.cc#L315-L323
[S61]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/search_provider_logos/google_logo_api.cc#L39-L55
[S62]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1066-L1080
[S63]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1057-L1062
[S64]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L2920-L2935
[S65]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L948-L995
[S66]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/browser_commands.cc#L1235-L1272
[S67]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/navigator/browser_navigator.cc#L1078-L1085
[S68]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/navigator/browser_navigator.cc#L1294-L1297
[S69]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_controller_impl.cc#L1775-L1836
[S70]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_controller_impl.cc#L4505-L4513
[S71]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigator.cc#L1047-L1056
[S72]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L2616-L2661
[S73]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L2794-L2825
[S74]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L9766-L9812
[S75]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L6563-L6585
[S76]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L6618-L6674
[S77]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L749-L820
[S78]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L856-L893
[S79]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client.cc#L7094-L7131
[S80]: https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/url_loader.cc#L755-L770
[S81]: https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/url_loader.cc#L934-L956
[S82]: https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/accept_ch_frame_interceptor.cc#L106-L156
[S83]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L1820-L1996
[S84]: https://github.com/chromium/chromium/blob/159.0.8154.112/services/network/public/cpp/features.cc#L124-L128
[S86]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L823-L850
[S87]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L4245-L4275
[S88]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L9817-L9840
[S89]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L6983-L6983
[S90]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L1644-L1647
[S91]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/site_info.cc#L1351-L1357
[S92]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L1725-L1731
[S93]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L2801-L2812
[S94]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L400-L490
[S95]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/common/features.cc#L719-L722
[S96]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/public/common/content_features.cc#L1094-L1100
[S97]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L1748-L1754
[S98]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/preloading/prerender/prerender_utils.cc#L39-L73
[S99]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_process_host_impl.cc#L5492-L5593
[S100]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L7588-L7590
[S101]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_impl.cc#L18109-L18256
[S102]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_impl.cc#L18327-L18327
[S103]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/renderer/render_frame_impl.cc#L2672-L2672
[S104]: https://github.com/chromium/chromium/blob/159.0.8154.112/docs/navigation.md#L74-L100
[S105]: https://github.com/chromium/chromium/blob/159.0.8154.112/docs/navigation.md#L104-L122
[S106]: https://github.com/chromium/chromium/blob/159.0.8154.112/docs/process_model_and_site_isolation.md#L144-L149
[S107]: https://github.com/chromium/chromium/blob/159.0.8154.112/docs/process_model_and_site_isolation.md#L476-L479
[S108]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/transport_security_state_static.json#L94-L98
[S109]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/transport_security_state_static_pins.json#L44-L66
[S110]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/http/transport_security_state_static_pins.json#L669-L673
[S111]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/os_crypt/async/browser/freedesktop_secret_key_provider.h#L100-L100
[S112]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/os_crypt/async/browser/freedesktop_secret_key_provider.cc#L281-L295
[S113]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/os_crypt/async/browser/freedesktop_secret_key_provider.cc#L328-L333
[S114]: https://github.com/chromium/chromium/blob/159.0.8154.112/components/dbus/utils/check_for_service_and_start.cc#L46-L97
[S115]: https://github.com/chromium/chromium/blob/159.0.8154.112/dbus/object_proxy.h#L69-L72
[S116]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/extras/sqlite/sqlite_persistent_cookie_store.cc#L743-L752
[S117]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/net/profile_network_context_service.cc#L1417-L1419
[S118]: https://gitlab.freedesktop.org/dbus/dbus/-/raw/main/dbus/dbus-connection-internal.h
[S119]: https://github.com/chromium/chromium/blob/159.0.8154.112/net/base/features.cc#L236-L237
[S120a]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L9211-L9213
[S120b]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L11997-L12000
[S120c]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L13878-L13880
[S120d]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L8871-L8875
[S120e]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L9195-L9199
[S120f]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/about_flags.cc#L9958-L9962
[S121]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/common/features.cc#L515-L516
[S122]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/chrome_omnibox_client.cc#L1135-L1148
[S124]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L2847-L2872
[S125]: https://github.com/chromium/chromium/blob/159.0.8154.112/base/feature.h#L66-L72
[S126]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L5241-L5241
[S127]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L9861-L9861
[S128]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/loader/navigation_url_loader_impl.cc#L2594-L2600
[S129]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigation_request.cc#L7905-L7910
[S130]: https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_impl.cc#L13811-L13811
[S131]: https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/chrome_content_browser_client_navigation_throttles.cc#L589-L592
