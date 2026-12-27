# 50 — From navigation commit and response bytes to photons on the panel

Every claim carries one tag. **[spec]** is a W3C editor's draft. **[code]** is source at a pinned tag, with lines found by `grep -n` in downloaded raw files. **[doc]** is a design doc or article. **[observed]** is a measurement taken for this note. **[illustration]** is a simplified model. **[unknown]** is not settled.

## Scope and pinned versions

- Scope: from "the renderer has committed the navigation and body bytes are flowing" to "the eDP panel emits the new frame." The omnibox, navigation up to commit, DNS, transport and input are covered in other notes.
- Google Chrome **159.0.8154.112**, Linux. Chromium links use `github.com/chromium/chromium/blob/159.0.8154.112/…`.
- Ubuntu 26.04.1 LTS, GNOME on Wayland. **mutter 50.1**: Launchpad lists `50.1-0ubuntu2` (Release pocket, 2026-04-16) and `50.1-0ubuntu2.6` (Updates pocket, 2026-12-09) for `resolute` **[observed]** (Launchpad `getPublishedSources` API, queried 2026-12-26). Links use upstream tag `50.1`. Ubuntu's downstream patches are not reviewed here.
- Mesa 26.2.4 (iris), Intel Iris Xe (Raptor Lake-P), `i915`, eDP panel. Linux **v7.0** (`Makefile`: VERSION 7, PATCHLEVEL 0).
- Raw files and a trace are kept in the scratch directory `…/scratchpad/agent-render/` (`src/`, `trace/`).

## Causal steps

### A. Commit and body streaming (renderer)

1. "Commit" here means the browser told the chosen renderer to swap in a new document. `RenderFrameImpl::CommitNavigation` receives the response head and a body handle, then calls `WebLocalFrame::CommitNavigation` ([render_frame_impl.cc#L2672-L2970](https://github.com/chromium/chromium/blob/159.0.8154.112/content/renderer/render_frame_impl.cc#L2672-L2970), call at [#L3117](https://github.com/chromium/chromium/blob/159.0.8154.112/content/renderer/render_frame_impl.cc#L3117)) **[code]**.
2. `DocumentLoader::CommitNavigation` creates the new `Document` and its parser ([document_loader.cc#L3054-L3479](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/loader/document_loader.cc#L3054-L3479)) **[code]**.
3. The body arrives over a **Mojo data pipe**. `ReadFromDataPipeImpl` loops on `BeginReadData`/`EndReadData`, and when the pipe is empty it re-arms a `SimpleWatcher` ([navigation_body_loader.cc#L114-L152](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/platform/loader/fetch/url_loader/navigation_body_loader.cc#L114-L152)). Chunks go to `DocumentLoader::BodyDataReceived` ([#L1381](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/loader/document_loader.cc#L1381-L1384)) **[code]**.
4. An off-main-thread body reader exists, but `kThreadedBodyLoader` is `FEATURE_DISABLED_BY_DEFAULT` ([blink features.cc#L2258](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/common/features.cc#L2258); gate at [document_loader.cc#L4049-L4069](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/loader/document_loader.cc#L4049-L4069)). By default the main thread reads the pipe **[code]**.
5. The bytes in the pipe are already **gunzipped**. The network service sets up `FilterSourceStream::CreateDecodingSourceStream` from `Content-Encoding` ([url_request_http_job.cc#L1522-L1560](https://github.com/chromium/chromium/blob/159.0.8154.112/net/url_request/url_request_http_job.cc#L1522-L1560)), and `GzipSourceStream::FilterData` calls zlib `inflate` ([gzip_source_stream.cc#L90-L256](https://github.com/chromium/chromium/blob/159.0.8154.112/net/filter/gzip_source_stream.cc#L90-L256)) **[code]**.

### B. Parse, preload scan, blocking

6. `HTMLDocumentParser::Append` feeds each decoded chunk to the tokenizer input. When the parser runs with a budget, it creates a **preload scanner** and scans ahead, "to make sure that parser-blocking Javascript requests are dispatched in plenty of time" ([html_document_parser.cc#L1107-L1190](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/html/parser/html_document_parser.cc#L1107-L1190); `HTMLPreloadScanner::Scan` [html_preload_scanner.cc#L1357-L1413](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/html/parser/html_preload_scanner.cc#L1357-L1413)) **[code]**.
7. The background (threaded) preload scanner `kThreadedPreloadScanner` is disabled by default ([features.cc#L2260](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/common/features.cc#L2260)). Scanning therefore runs on the main thread **[code]**.
8. `PumpTokenizer` tokenizes and builds the tree in budgeted slices. It yields on token or time budget and on high-priority work, but only after the parser has left `<head>`. It also yields for pending preloads. Each pump is wrapped in `probe::ParseHTML`, which DevTools shows as **ParseHTML** ([#L760-L926](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/html/parser/html_document_parser.cc#L760-L926)) **[code]**.
9. A classic parser-blocking `<script>` stops tree building. It runs only when it is loaded and no style sheet is blocking scripts, which is HTML spec step B.5 as quoted in code ([html_parser_script_runner.cc#L351-L391](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/script/html_parser_script_runner.cc#L351-L391)) **[code]**.
10. Rendering does not begin until **render-blocking resources** (for example `<head>` style sheets) have loaded. `Document::BeginLifecycleUpdatesIfRenderingReady` returns early until `HaveRenderBlockingResourcesLoaded()` ([document.cc#L8335-L8354](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/dom/document.cc#L8335-L8354)) **[code]**.

### C. Paint holding (does it apply NTP → google.com?)

11. **Renderer side.** `kPaintHolding` is enabled by default ([features.cc#L1777](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/common/features.cc#L1777)). For an HTML document served over http(s), `DocumentLoader` allows deferred compositor commits ([document_loader.cc#L3374-L3388](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/loader/document_loader.cc#L3374-L3388)). `LocalFrameView::BeginLifecycleUpdates` then calls `StartDeferringCommits(500 ms, kFirstContentfulPaint)` once for the outermost main frame ([local_frame_view.cc#L5465-L5518](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L5465-L5518); `kCommitDelayDefaultInMs = 500` at [#L301](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L301)) **[code]**.
12. Blink keeps running style, layout and paint during the deferral. Only the cc commit is skipped (`skip_commit = defer_main_frame_update_ || IsDeferringCommits()` in [proxy_main.cc#L386](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/trees/proxy_main.cc#L178-L584)). Deferral ends at FCP via `OnFirstContentfulPaint → StopDeferringCommits` ([local_frame_view.cc#L5650-L5667](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L5650-L5667)), or when the 500 ms timeout expires **[code]**.
13. **Browser side.** Keeping the *old* page's pixels on screen is a separate mechanism. `Navigator::DidNavigate` allows main-frame paint holding only in these cases: leaving an initial empty document, a same-origin navigation, an old page with **sticky user activation**, or an embedder opt-in ([navigator.cc#L565-L590](https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/navigator.cc#L565-L590)). The embedder opt-in defaults to `false` ([content_browser_client.cc#L2041-L2043](https://github.com/chromium/chromium/blob/159.0.8154.112/content/public/browser/content_browser_client.cc#L2041-L2043)), and no override was found in `chrome_content_browser_client.cc` at this tag **[code]**.
14. When paint holding is allowed, `RenderFrameHostManager::CommitPending` calls `new_view->TakeFallbackContentFrom(old_view)` and starts a timeout ([render_frame_host_manager.cc#L5556-L5585](https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L5556-L5585), [#L5727-L5730](https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L5727-L5730)). The timeout is `kNewContentRenderingDelay = 4 s` ([constants.cc#L15](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/common/widget/constants.cc#L15)), and when it fires `ClearDisplayedGraphics` resets the fallback ([render_widget_host_impl.cc#L2814-L2820](https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_widget_host_impl.cc#L2814-L2820)) **[code]**.
15. **NTP → google.com.** The NTP origin (for example `chrome://new-tab-page`) is cross-origin to `https://www.google.com`. Typing in the omnibox is browser UI, not a user activation of the page. So browser-side fallback content is **not** taken unless the user had interacted with the NTP page itself. Renderer-side commit deferral (step 11) **does** apply to the new google.com document **[code]**. What the tab area shows between commit and the first new frame in the no-fallback case is not traced here **[unknown]**.

### D. The rendering lifecycle (renderer main thread)

16. Each BeginMainFrame runs `LocalFrameView::UpdateLifecyclePhasesInternal` ([#L2725-L2970](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L2725-L2970)). Its phases are:
    - Style and layout (LayoutNG): `RunStyleAndLayoutLifecyclePhases` ([#L3102-L3168](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L3102-L3168)).
    - Pre-paint: paint invalidation and paint property trees, in `RunPrePaintLifecyclePhase` ([#L3217-L3271](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L3217-L3271)).
    - Paint: `RunPaintLifecyclePhase` ([#L3283-L3364](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L3283-L3364)).

    **[code]**
17. Paint walks the layout tree into a display item list, grouped into **paint chunks** that share a property-tree state ([paint README#L127-L148](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/paint/README.md#L127-L148)) **[doc]**. `PaintController::CommitNewDisplayItems` yields the `PaintArtifact` ([paint_controller.cc#L820-L858](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/platform/graphics/paint/paint_controller.cc#L820-L858)) **[code]**.
18. **Layerization**: `LocalFrameView::PushPaintArtifactToCompositor` ([#L3593-L3692](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/frame/local_frame_view.cc#L3593-L3692)) calls `PaintArtifactCompositor::Update` ([paint_artifact_compositor.cc#L1167-L1387](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/platform/graphics/compositing/paint_artifact_compositor.cc#L1167-L1387)). That merges paint chunks into `cc::Layer`s and converts Blink property nodes to cc property trees **[code]**. A chunk gets a new layer when it needs a foreign layer, has incompatible direct compositing reasons, or overlaps an unmergeable earlier layer ([compositing README#L15-L29](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/platform/graphics/compositing/README.md#L15-L29)) **[doc]**.
19. In 159, layerization runs on the main thread before commit: trace events `Paint → Layerize → Commit` in that order **[observed]**, consistent with step 18 **[code]**.

### E. cc: commit, tiles, raster (renderer compositor thread + GPU process)

20. Commit copies main-thread layers and property trees to the compositor thread's **pending tree** while the main thread is blocked. `ProxyImpl::ScheduledActionCommit` runs on the compositor thread ([proxy_impl.cc#L884-L915](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/trees/proxy_impl.cc#L884-L915)) **[code]**. The design is described in [how_cc_works.md#L62-L92](https://github.com/chromium/chromium/blob/159.0.8154.112/docs/how_cc_works.md#L62-L92) **[doc]**.
21. `TileManager::PrepareTiles` picks the tiles needed to activate and draw ([tile_manager.cc#L684-L749](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/tiles/tile_manager.cc#L684-L749)) and schedules a task graph ([#L1271](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/tiles/tile_manager.cc#L1271)) **[code]**.
22. **GPU raster is out-of-process (OOP-R).** `GpuRasterBufferProvider::RasterBufferImpl::RasterizeSource` serializes paint ops through the raster interface with `BeginRasterCHROMIUM/RasterCHROMIUM/EndRasterCHROMIUM` ([gpu_raster_buffer_provider.cc#L271-L333](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/raster/gpu_raster_buffer_provider.cc#L271-L333)). The GPU process deserializes and replays them into Skia in `RasterDecoderImpl::DoRasterCHROMIUM` ([raster_decoder.cc#L2873-L2968](https://github.com/chromium/chromium/blob/159.0.8154.112/gpu/command_buffer/service/raster_decoder.cc#L2873-L2968)) **[code]**.
23. **Backend on Linux in 159:**
    - `kVulkan` is `FEATURE_DISABLED_BY_DEFAULT` except on Android ([gl_switches.cc#L431-L437](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/gl/gl_switches.cc#L431-L437)).
    - `kSkiaGraphite` is enabled only on Apple and Windows ([gpu_finch_features.cc#L376-L382](https://github.com/chromium/chromium/blob/159.0.8154.112/gpu/config/gpu_finch_features.cc#L376-L382)). On other platforms `IsSkiaGraphiteSupportedByDevice()` returns `false` and logs that Graphite is "disallowed for safety" ([#L555-L582](https://github.com/chromium/chromium/blob/159.0.8154.112/gpu/config/gpu_finch_features.cc#L555-L582)).
    - ANGLE-on-Vulkan requires Skia on Vulkan ([gl_switches.cc#L442-L472](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/gl/gl_switches.cc#L442-L472)).
    - Ozone/Wayland lists `ANGLEImplementation::kOpenGL` first ([wayland_surface_factory.cc#L221-L231](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/gpu/wayland_surface_factory.cc#L221-L231)).
    - Default result: **Skia Ganesh on GL, GL provided by ANGLE's OpenGL backend over Mesa iris (EGL)** **[code]**.
    - Blocklist: the Linux/Intel/Mesa entries in `software_rendering_list.json` target Mesa older than 10.1 or specific old devices ([#L37-L54](https://github.com/chromium/chromium/blob/159.0.8154.112/gpu/config/software_rendering_list.json#L37-L54)), so none should match Mesa 26.2.4 on Raptor Lake **[code]**. A Finch field trial could change any of these defaults on a real profile **[unknown]**.
24. When raster for the pending tree is complete, it **activates** and becomes the active tree. `LayerTreeHostImpl::DrawLayers` then builds a `CompositorFrame` of render passes and quads ([layer_tree_host_impl.cc#L2857-L3126](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/trees/layer_tree_host_impl.cc#L2857-L3126)) and submits it. `AsyncLayerTreeFrameSink::SubmitCompositorFrame` sends it over Mojo to viz ([async_layer_tree_frame_sink.cc#L182-L270](https://github.com/chromium/chromium/blob/159.0.8154.112/cc/mojo_embedder/async_layer_tree_frame_sink.cc#L182-L270)) **[code]**. In cc, "draw" means building the frame and "swap" means submitting it ([how_cc_works.md#L31-L49](https://github.com/chromium/chromium/blob/159.0.8154.112/docs/how_cc_works.md#L31-L49)) **[doc]**.

### F. viz display compositor (GPU process)

25. `CompositorFrameSinkSupport::MaybeSubmitCompositorFrame` queues the frame on the renderer's `Surface` ([compositor_frame_sink_support.cc#L750-L1063](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/frame_sinks/compositor_frame_sink_support.cc#L750-L1063)) **[code]**.
26. The **browser UI** (tab strip, omnibox text, spinner) is a separate cc client. `ui::Compositor` uses `LayerTreeHost::CreateSingleThreaded` in the browser process ([compositor.cc#L249](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/compositor/compositor.cc#L249)). Its root frame embeds the web contents surface, and `SurfaceAggregator::Aggregate` merges both into one frame ([surface_aggregator.cc#L2157-L2349](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/display/surface_aggregator.cc#L2157-L2349)) **[code]**. A spinner update and a page update are independent frame producers, combined only at aggregation **[code]**.
27. On Linux the root sink drives frames with a `DelayBasedBeginFrameSource`. Its vsync parameters come from the output surface, which in turn gets them from presentation feedback ([root_compositor_frame_sink_impl.cc#L231-L237](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/frame_sinks/root_compositor_frame_sink_impl.cc#L231-L237), [#L297-L306](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/frame_sinks/root_compositor_frame_sink_impl.cc#L297-L306)). The alternative Wayland frame-callback-driven source, `kWaylandExternalBeginFrameSource`, is disabled by default ([ui_base_features.cc#L146-L147](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ui_base_features.cc#L146-L147)) **[code]**.
28. `DisplayScheduler::DrawAndSwap` ([display_scheduler.cc#L322-L401](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/display/display_scheduler.cc#L322-L401)) calls `Display::DrawAndSwap` ([display.cc#L780-L1193](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/display/display.cc#L780-L1193)), which does three things **[code]**:
    - aggregates the frames (`Aggregate` at #L873);
    - draws them with `SkiaRenderer` (`DrawFrame` at #L993), sampling raster tiles as textures, for example `DrawTileDrawQuad` ([skia_renderer.cc#L2890](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/display/skia_renderer.cc#L2890));
    - calls `SwapBuffers` (#L1150).
29. With a GL presenter, the output device is `SkiaOutputDeviceBufferQueue` plus `OutputPresenterGL` ([skia_output_surface_impl_on_gpu.cc#L1976-L2015](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/display_embedder/skia_output_surface_impl_on_gpu.cc#L1976-L2015)). It renders into a queue of GBM/dmabuf-backed buffers **[code]**.

### G. Presentation to mutter (Ozone/Wayland)

30. **Chrome 159 is a native Wayland client by default under GNOME Wayland.** `SetOzonePlatformForLinuxIfNeeded` appends `--ozone-platform=wayland` when `XDG_SESSION_TYPE=wayland`, unless only X11 is reachable ([display_server_utils.cc#L61-L90](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/linux/display_server_utils.cc#L61-L90); caller [chrome_main_delegate.cc#L1775-L1785](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/app/chrome_main_delegate.cc#L1775-L1785)) **[code]**.
31. The GPU process does not talk to Wayland itself. `GbmSurfacelessWayland::Present` queues the frame ([gbm_surfaceless_wayland.cc#L176-L230](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/gpu/gbm_surfaceless_wayland.cc#L176-L230)), and `MaybeSubmitFrames` calls `WaylandBufferManagerGpu::CommitOverlays` ([#L269-L292](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/gpu/gbm_surfaceless_wayland.cc#L269-L292)). That makes a Mojo call to the **browser process** ([wayland_buffer_manager_gpu.cc#L568-L577](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/gpu/wayland_buffer_manager_gpu.cc#L568-L577)), which owns the `wl_display` connection ([wayland_buffer_manager_host.cc#L333-L356](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_buffer_manager_host.cc#L333-L356) → `WaylandWindow::CommitOverlays` [wayland_window.cc#L1306](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_window.cc#L1306)) **[code]**.
32. Buffers are registered once as **linux-dmabuf-v1** `wl_buffer`s. The host calls `zwp_linux_dmabuf_v1_create_params`, then `_add` per plane, then `create_immed` when available, otherwise `create` ([wayland_zwp_linux_dmabuf.cc#L110-L148](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_zwp_linux_dmabuf.cc#L110-L148); host entry [wayland_buffer_manager_host.cc#L171-L231](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_buffer_manager_host.cc#L171-L231)) **[code]**.
33. `WaylandFrameManager::RecordFrame` ([wayland_frame_manager.cc#L130-L163](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L130-L163)) holds the next frame until the previous frame's **`wl_surface.frame` callback** has fired ("WaitForFrameCallback", [#L165-L274](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L165-L274)) **[code]**.
34. For each frame, `PlayBackFrame` → `ApplySurfaceConfigure` ([#L276-L413](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L276-L413), [#L423-L594](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L423-L594)) does the following, then `wl_surface_commit` ([#L278-L282](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_surface.cc#L278-L282)) and flushes **[code]**:
    - sets viewport, crop, scale and opacity;
    - `wl_surface_attach` ([wayland_surface.cc#L539-L542](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_surface.cc#L539-L542));
    - `wl_surface_damage`, which is surface-coordinate damage, not `damage_buffer` ([#L814-L819](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_surface.cc#L814-L819));
    - the optional acquire fence;
    - a new `wl_surface_frame` callback (#L518);
    - a `wp_presentation_feedback` request (#L553-L561).
35. Synchronization is per buffer: none, implicit, DMA fence, or **linux-drm-syncobj** explicit sync ([wayland_frame_manager.cc#L531-L548](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L531-L548)). Chrome binds `wp_linux_drm_syncobj_manager_v1` only if the kernel is new enough ([wayland_connection.cc#L676-L686](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_connection.cc#L676-L686)) **[code]**. Which method is negotiated with mutter 50.1 on this machine was not checked **[unknown]**.
36. **Overlay delegation via subsurfaces is off by default**: `kWaylandOverlayDelegation` is `FEATURE_DISABLED_BY_DEFAULT` ([ozone/common/features.cc#L11](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/common/features.cc#L11)). `supports_overlays` requires it ([ozone_platform_wayland.cc#L405-L407](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/ozone_platform_wayland.cc#L405-L407); [wayland_connection.cc#L558-L575](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_connection.cc#L558-L575)) **[code]**. The whole browser window, UI and page together, is therefore one viz-composited buffer on the root `wl_surface` **[code]**.
37. `wp_presentation.presented` feedback flows back through `OnPresented` ([#L641-L659](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L641-L659)) → `GbmSurfacelessWayland::OnPresentation` ([#L367](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/gpu/gbm_surfaceless_wayland.cc#L367)) → `Display::DidReceivePresentationFeedback` ([display.cc#L1373](https://github.com/chromium/chromium/blob/159.0.8154.112/components/viz/service/display/display.cc#L1373)). That presentation timestamp is what Paint Timing's `presentationTime` approximates (step 46) **[code]**.

### H. mutter → KMS → i915 → panel

38. mutter's `wl_surface_commit` handler ([meta-wayland-surface.c#L1411-L1417](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-surface.c#L1411-1417)) runs `meta_wayland_surface_commit`. That function validates explicit sync and attaches the buffer ([#L1121-L1260](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-surface.c#L1121-1260)). For dmabuf buffers, `meta_wayland_dma_buf_buffer_attach` imports it as a GPU texture ([meta-wayland-dma-buf.c#L529-L539](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-dma-buf.c#L529-539)). No pixel copy happens across the protocol **[code]**.
39. **Composite vs direct scanout.** mutter considers direct scanout only when the top window actor's paint box exactly covers the stage view, plus other conditions: not obscured, no effects, no transitions ([meta-compositor-view-native.c#L108-L202](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/compositor/meta-compositor-view-native.c#L108-202), check at L164-180). A normal windowed Chrome fails that check, so mutter **composites** it with GL into its own onscreen buffer (`meta_onscreen_native_swap_buffers_with_damage`, [meta-onscreen-native.c#L1775-L1831](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-onscreen-native.c#L1775-1831)) **[code]**. A fullscreen Chrome may be scanned out directly: `meta_wayland_dma_buf_try_acquire_scanout` and `meta_onscreen_native_direct_scanout` ([dma-buf.c#L659-L773](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-dma-buf.c#L659-773), [onscreen#L2198-L2230](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-onscreen-native.c#L2198-2230)) **[code]**.
40. mutter assigns the resulting framebuffer to the primary plane (`meta_kms_update_assign_plane`, [onscreen#L776](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-onscreen-native.c#L776)) and posts the update ([#L2085-L2094](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-onscreen-native.c#L2085-2094)). `meta_kms_impl_device_atomic_process_update` builds an atomic request with `FB_ID` and other properties. For a page flip it sets `DRM_MODE_ATOMIC_NONBLOCK | DRM_MODE_PAGE_FLIP_EVENT` and calls **`drmModeAtomicCommit`** ([meta-kms-impl-device-atomic.c#L1153-L1282](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-kms-impl-device-atomic.c#L1153-1282), flags and call at L1234-1250) **[code]**.
41. In the kernel, the ioctl table maps `DRM_IOCTL_MODE_ATOMIC → drm_mode_atomic_ioctl` ([drm_ioctl.c#L701](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/drm_ioctl.c#L701)). That function either test-checks or calls `drm_atomic_nonblocking_commit` ([drm_atomic_uapi.c#L1559-L1737](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/drm_atomic_uapi.c#L1559-L1737), branch at L1714-L1718) **[code]**. i915 registers `.atomic_check = intel_atomic_check` and `.atomic_commit = intel_atomic_commit` ([intel_display_driver.c#L103-L104](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_display_driver.c#L103-L104)) **[code]**.
42. `intel_atomic_commit` swaps state and queues non-modeset nonblocking commits on the `flip` workqueue ([intel_display.c#L7701-L7770](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_display.c#L7701-L7770)) **[code]**. `intel_atomic_commit_tail` first waits for the buffers' fences, which is where the client's or mutter's GPU rendering must finish ([#L7414-L7646](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_display.c#L7414-L7646), fence wait at L7427). It then programs planes **[code]**.
43. `intel_update_crtc` takes one of two paths ([#L6826-L6883](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_display.c#L6826-L6883)) **[code]**:
    - the flip queue or a DSB (display state buffer);
    - CPU **vblank evasion**, in which `intel_pipe_update_start` waits if vblank is less than 100 µs away ([intel_crtc.c#L529-L609](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_crtc.c#L529-L609)).

    `skl_plane_update_arm` writes `PLANE_CTL` and then `PLANE_SURF`, the scanout address, which latches at the next vblank ([skl_universal_plane.c#L1435-L1499](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/skl_universal_plane.c#L1435-L1499)) **[code]**. Which path Raptor Lake uses for this commit was not checked **[unknown]**.
44. After the flip, `drm_crtc_send_vblank_event` delivers the page-flip event ([drm_vblank.c#L1138-L1155](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/drm_vblank.c#L1138-L1155)). mutter receives it in `atomic_page_flip_handler` ([meta-kms-impl-device-atomic.c#L992-L1025](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-kms-impl-device-atomic.c#L992-1025)) and then **[code]**:
    - sends `wp_presentation_feedback.presented` ([meta-wayland-presentation-time.c#L296-L372](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-presentation-time.c#L296-372));
    - sends frame callbacks from its stage update ([meta-wayland.c#L183-L221](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland.c#L183-221)).

    Chrome's next frame is unblocked by those callbacks (step 33).
45. Hardware **[illustration]**:
    - the display engine fetches the scanout surface from memory line by line, through the pipe and the eDP port;
    - it sends pixels over the eDP main link to the panel's timing controller;
    - the panel drives its LCD or OLED cells and backlight, and photons leave the panel.

    With **PSR**, an unchanged frame is held in the panel's remote frame buffer so the link and memory can power down. Frontbuffer tracking and flips cause PSR exit ([intel_psr.c DOC #L60-L104](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_psr.c#L60-L104); [i915.rst#L165-L169](https://github.com/torvalds/linux/blob/v7.0/Documentation/gpu/i915.rst#L165-L169)) **[doc]**.

### I. Metrics

46. **FCP** is "the time when the browser renders the first bit of image or text content from the DOM". "Contentful" includes non-empty text, available images, canvas, video frames, SVG and non-empty `<input>` values. `renderTime` is `presentationTime` when available, otherwise `paintTime`, and presentation time is coarsened to 4 ms for non-cross-origin-isolated documents ([Paint Timing ED, 2026-12-25](https://w3c.github.io/paint-timing/) §1.1, §2, §3, §5.3) **[spec]**.
47. **LCP** reports the largest timing-eligible image or text paint and stops at scroll or input. Text size is the union of the text nodes' boxes clipped to the viewport ([LCP ED, 2026-12-25](https://w3c.github.io/largest-contentful-paint/) §1.1, §4.2–4.3) **[spec]**.

## Observed run (headless Chrome for Testing 159.0.8154.112, one cold profile)

Command (run here): `chrome --headless=new --no-sandbox --password-store=basic --user-data-dir=<new> --trace-startup="loading,blink,blink.user_timing,devtools.timeline,disabled-by-default-devtools.timeline,cc,viz,gpu,benchmark,toplevel,navigation" --trace-startup-format=json --trace-startup-file=trace2.json --trace-startup-duration=12 https://www.google.com/`, killed by `timeout 40`. Without `--trace-startup-format=json`, the file is Perfetto protobuf.

Times are in ms from `navigationStart` in the google.com renderer **[observed]**:

| t (ms) | event |
|---|---|
| 536.3 | `commitNavigationEnd`; main-document `ResourceSendRequest` |
| 537.5 | `NavigationBodyLoader::StartLoadingBody`; first body chunk at 537.6 |
| 538.4 | `/xjs/_/ss/…` CSS requested, priority VeryHigh, `renderBlocking: blocking` |
| 538.7 | `/xjs/_/js/…` requested, Low, `non_blocking` |
| 542.5 | first `ParseHTML` |
| 584.6 | `/tia/tia.png` requested |
| 626.7 | CSS finished |
| 631.2–631.3 | `BeginLifecycleUpdatesIfRenderingReady` goes from `have_render_blocking_resources_loaded: False` to `True` |
| 658.0 | first `PrePaint`/`Paint`/`Layerize`/`Commit` |
| 660.6–660.7 | gstatic `og` JS and CSS requested |
| 667.0 | **main HTML body finished** |
| 676.5 | `firstPaint` = `firstContentfulPaint`; LCP candidate 1: `INPUT`, text, size 2144 |
| 696.7 | LCP candidate 2: a text `DIV`, size 4515 |
| 848.1 | `domContentLoadedEventEnd` |
| 1184.7 | `loadEventEnd` |

The table shows four things:

- Subresource fetches start about 2 ms after commit, while the body is still streaming **[observed]**.
- The first lifecycle paint (658 ms) came before the HTML finished (667 ms). It was gated by the render-blocking CSS, not by the end of the HTML **[observed]**.
- The GPU process in this run used `SoftwareRenderer` (772 `DoDrawQuad`), and raster was `ZeroCopyRasterBuffer::Playback`. The trace metadata says `gpu-gl-renderer: Disabled`. This run therefore shows **software compositing**, not the GPU path in steps 22–29 **[observed]**.
- Headless mode does not present to Wayland or KMS. Steps 30–45 were not exercised **[observed]**.

The same trace also loaded `chrome://webui-toolbar.top-chrome/` and `chrome://omnibox-popup.top-chrome/` in a renderer **[observed]**. At this tag `kWebUIToolbar` and `kInitialWebUI` are disabled by default ([chrome_features.cc#L2015](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/common/chrome_features.cc#L2015), [content_features.cc#L586](https://github.com/chromium/chromium/blob/159.0.8154.112/content/public/common/content_features.cc#L586)) **[code]**. Why these pages loaded, for example top-chrome WebUI preloading, is unexplained **[unknown]**.

## Can overlap / can disappear

- **Overlap with the network:**
  - Body streaming, tokenizing, preload-scanner fetches and script fetches all run while later body bytes are still arriving (table above) **[observed]**.
  - Raster on cc and the GPU process overlaps the next main-thread frame ([how_cc_works.md#L304-L330](https://github.com/chromium/chromium/blob/159.0.8154.112/docs/how_cc_works.md#L304-L330)) **[doc]**.
  - Early Hints (103) are handled by `NavigationBodyLoader::OnReceiveEarlyHints` ([#L382](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/platform/loader/fetch/url_loader/navigation_body_loader.cc#L382)) **[code]**, but no 103 response appears in the captures (`observations/netlog-story-*.txt`) **[observed]**.
- **Cached response:** in the warm capture, the `google.com → www` 301 was served at +2 ms, but the HTML still came from the network (+482 ms, `cache-control: private, max-age=0`) **[observed]**. Even a cached body would still have to be parsed, laid out, painted and rastered in full **[code]**.
- **Prerender activation:**
  - Parse, layout, paint and raster already happened in a hidden page. Activation runs `Document::ActivateForPrerendering` ([document.cc#L10166-L10190](https://github.com/chromium/chromium/blob/159.0.8154.112/third_party/blink/renderer/core/dom/document.cc#L10166-L10190)) **[code]**.
  - Browser-side paint holding is skipped for prerendering frame trees ([render_frame_host_manager.cc#L5559-L5566](https://github.com/chromium/chromium/blob/159.0.8154.112/content/browser/renderer_host/render_frame_host_manager.cc#L5556-L5585)) **[code]**.
  - Viz, mutter and KMS work still happens per frame **[code]**.
  - Whether the omnibox prerenders `www.google.com` on typed input is for the omnibox note **[unknown]**.
- **BFCache restore (Back):**
  - The document, layout and surface are reused, and the existing surface is already embedded (same comment block, L5557-L5563) **[code]**.
  - Parse, style and layout do not repeat; only invalidated work and the frame pipeline run **[illustration]**.
  - LCP is not reset by BFCache restoration (LCP §1.3) **[spec]**.
- **Gzip decode:** happens in the network service (step 5), never in Blink **[code]**.
- **Browser UI frame:** the omnibox text `www.google.com` and the tab spinner come from views → `ui::Compositor` (browser process). They are aggregated with the page only in viz (step 26) **[code]**. A spinner frame can be presented while the page has produced no frame yet **[illustration]**.

## Alternatives

- **X11/XWayland:** `--ozone-platform=x11`, or a session where only X11 is reachable (step 30). Frames then go through the X server and XWayland to mutter **[code]**. XWayland's internal path is not traced here **[unknown]**.
- **Vulkan / Graphite:** `--enable-features=Vulkan` puts Ganesh on Vulkan (`GrContextType::kVulkan`, [gpu_util.cc#L798-L815](https://github.com/chromium/chromium/blob/159.0.8154.112/gpu/config/gpu_util.cc#L798-L813)) **[code]**. Graphite can only be forced with `--enable-skia-graphite` (testing flag, [gpu_finch_features.cc#L585-L610](https://github.com/chromium/chromium/blob/159.0.8154.112/gpu/config/gpu_finch_features.cc#L585-L610)) **[code]**.
- **Direct scanout vs composition:** a fullscreen client may skip mutter's GL composition (step 39) **[code]**. With overlay delegation enabled by flag, video could go to subsurfaces (step 36) **[code]**.
- **Software fallback:** a blocklisted GPU, repeated GPU crashes or headless mode leads to software raster plus `SoftwareRenderer` (see how_cc_works [#L231-L251](https://github.com/chromium/chromium/blob/159.0.8154.112/docs/how_cc_works.md#L231-L251)) **[doc]**. This is what the headless run showed **[observed]**.
- **Wayland-driven BeginFrames:** `--enable-features=WaylandExternalBeginFrameSource` paces BeginFrames from frame callbacks, if the compositor offers `wp_presentation` v2 or later ([wayland_frame_manager.cc#L111-L124](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L111-L124)) **[code]**.

## Misleading shortcuts

- *"The browser draws the page once."* Paint produces display lists. Raster runs per tile, and draw runs per frame. The browser UI and the page are separate compositor clients, and mutter composites again on top **[code]**.
- *"The GPU draws HTML."* The GPU only sees Skia operations replayed from serialized paint ops, and textured quads. HTML, CSS and layout stay on the renderer's main thread **[code]**.
- *"The page appears when the HTML finishes downloading."* The first lifecycle paint came at 658 ms and the HTML finished at 667 ms. Rendering was gated by render-blocking CSS and then by paint holding until FCP **[observed]**.
- *"Commit = paint."* Navigation commit (steps 1–2) and cc commit (step 20) are different events. Paint holding deliberately separates Blink paint from cc commit (step 12) **[code]**.
- *"Paint holding keeps showing the NTP."* For a cross-origin navigation without sticky user activation, it does not (step 15) **[code]**.
- *"Chrome on Linux renders with Vulkan."* By default in 159 it does not (step 23) **[code]**.
- *"Chrome hands frames straight to the display."* On Wayland it hands a dmabuf to mutter, which usually composites it before a KMS flip **[code]**.

## Inspectable and variable events

- **DevTools Performance panel:** ParseHTML, Recalculate Style, Layout, Pre-Paint, Paint, Layerize, Commit, and the FCP/LCP markers. Event names match the trace above **[observed]**. Exact panel labels were not checked in a headed DevTools session **[unknown]**.
- **Perfetto or chrome://tracing:** use categories `blink,cc,viz,gpu,loading,devtools.timeline,benchmark,wayland`. The `Graphics.Pipeline` steps include `STEP_BACKEND_SEND_BUFFER_SWAP` and `…_POST_SUBMIT` ([wayland_frame_manager.cc#L130-L163](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_frame_manager.cc#L130-L163)), plus `WaitForFrameCallback` **[code]**. Not run headed here.
- **`chrome://gpu`:** shows Skia backend (expect Ganesh/GL), ANGLE backend (expect OpenGL), the Ozone platform, and Vulkan status. Not run here.
- **`WAYLAND_DEBUG=client google-chrome`:** look for `zwp_linux_buffer_params_v1.create_immed`, `wl_surface.attach/damage/frame/commit`, `wp_presentation.feedback`, `wl_callback.done`, and `wp_presentation_feedback.presented`. Not run here.
- **mutter:** `MUTTER_DEBUG=kms,render` (topics behind `meta_topic(META_DEBUG_KMS/RENDER …)`, steps 39–40) shows the "No direct scanout candidate: …" reasons **[code]**. Not run here.
- **Display hardware state:** `drm_info` (planes, `FB_ID`, `IN_FORMATS`). `sudo cat /sys/kernel/debug/dri/*/i915_display_info` and `i915_edp_psr_status` need root, which was not available. Not run here.
- **`intel_gpu_top`:** Render/3D busy from Chrome raster, viz and mutter composition. Needs root or a perf-events permission. Not run here.
- **What varies between runs:**
  - Google markup and LCP element **[observed]** (one run only);
  - Finch field trials **[unknown]**;
  - window vs fullscreen, which decides direct scanout **[code]**;
  - fractional scaling, which disables overlay delegation even if enabled (step 36) **[code]**;
  - PSR state **[doc]**.

## Unknowns

- Ubuntu's mutter 50.1 patch set and its effect on scanout or syncobj **[unknown]**.
- Whether mutter 50.1 advertises `wp_linux_drm_syncobj_manager_v1` here, and which sync method Chrome uses **[unknown]**.
- Pixels shown between commit and first frame for NTP → google.com without fallback **[unknown]**.
- i915 DSB/flip-queue vs CPU vblank-evasion path on Raptor Lake-P **[unknown]**.
- Whether PSR1, PSR2 or Panel Replay is active on this panel **[unknown]**.
- Intel PRM display-engine chapters were not read.
- Why headless CfT loaded top-chrome WebUI pages, and whether stable 159 does **[unknown]**.
- GPU-path timings (raster, draw, swap, presentation) on real hardware: no headed trace was taken **[unknown]**.

## Sources

Every source below was downloaded and grepped for this note.

- **Chromium 159.0.8154.112:**
  - Docs: `docs/how_cc_works.md`, `cc/README.md`, `components/viz/README.md`, `third_party/blink/renderer/core/paint/README.md`, `…/platform/graphics/compositing/README.md`.
  - Code: every file linked above, including `content/browser/renderer_host/{navigator,render_frame_host_manager,render_widget_host_impl}.cc`, `ui/ozone/platform/wayland/{host,gpu}/*`, `ui/linux/display_server_utils.cc`, `gpu/config/{gpu_finch_features.cc,gpu_util.cc,software_rendering_list.json}`, `ui/gl/gl_switches.cc` and `net/filter/gzip_source_stream.cc`.
- **mutter 50.1** (gitlab.gnome.org/GNOME/mutter, tag `50.1`): `src/wayland/meta-wayland-{surface,dma-buf,presentation-time}.c`, `src/wayland/meta-wayland.c`, `src/compositor/meta-compositor-view-native.c`, `src/backends/native/meta-{onscreen-native,kms-impl-device-atomic,kms-impl-device}.c`. Launchpad: `api.launchpad.net/1.0/ubuntu/+archive/primary?ws.op=getPublishedSources&source_name=mutter&distro_series=…/resolute`.
- **Linux v7.0:** `drivers/gpu/drm/{drm_ioctl,drm_atomic_uapi,drm_vblank}.c`, `drivers/gpu/drm/i915/display/{intel_display,intel_display_driver,intel_crtc,skl_universal_plane,intel_psr}.c`, `Documentation/gpu/i915.rst`.
- **Specs:** W3C Paint Timing ED (2026-12-25), https://w3c.github.io/paint-timing/. W3C LCP ED (2026-12-25), https://w3c.github.io/largest-contentful-paint/.
- **[doc]:** "RenderingNG architecture", https://developer.chrome.com/docs/chromium/renderingng-architecture. It lists the stages animate, style, layout, pre-paint, scroll, paint, commit, layerize, raster, activate, aggregate and draw, and places raster and draw on the Viz GPU main thread. Its stage order puts layerize after commit, but in 159 the trace and code show layerization on the main thread before commit (step 19).
- **Observations:** headless trace above; `research/journey/observations/netlog-requests-cold.txt` and `netlog-story-warm.txt` (other researchers).
