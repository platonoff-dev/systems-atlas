# 40 — One keypress, in depth: Enter from the embedded controller to the omnibox handler

## Scope and pinned versions

This note follows one event, the **Enter keypress** that ends "type `google.com`, press Enter". It starts at the laptop keyboard, goes through the Linux input stack, mutter (the GNOME Wayland compositor) and the Wayland socket, and ends in Chrome's `OmniboxViewViews::HandleKeyEvent`, where the omnibox decides to open a selection. What the omnibox does next, DNS, transport and rendering are in other notes. The note also covers how the character keys before Enter differ.

| Component | Pin (Ubuntu package) | Read at |
|---|---|---|
| Linux | `v7.0` (7.0.0-48-generic) | `github.com/torvalds/linux/blob/v7.0` |
| mutter | `50.1` (50.1-0ubuntu2.6, resolute-updates) | `gitlab.gnome.org/GNOME/mutter/-/blob/50.1` |
| gnome-shell | `50.1` (50.1-0ubuntu1.5, resolute-updates) | `gitlab.gnome.org/GNOME/gnome-shell/-/blob/50.1` |
| libinput | `1.31.1` (1.31.1-1ubuntu1.2) | `gitlab.freedesktop.org/libinput/libinput/-/blob/1.31.1` |
| libxkbcommon | `xkbcommon-1.13.1` (1.13.1-1) | `github.com/xkbcommon/libxkbcommon/blob/xkbcommon-1.13.1` |
| wayland (protocol XML) | `1.24.0` (1.24.0-2) | `gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0` |
| systemd-logind | `v259.9` (259.9-0ubuntu0.1) | `github.com/systemd/systemd/blob/v259.9` |
| Chrome | `159.0.8154.112` (`chrome/VERSION` 159/0/8154/112) | `github.com/chromium/chromium/blob/159.0.8154.112` |

How the evidence was gathered:
- The package versions come from the Launchpad API (`getPublishedSources`, `distro_series=resolute`) on 2026-12-26. Only upstream tags were read. **Ubuntu's patches were not read.**
- Every line number comes from a file downloaded at the pinned tag (raw file or tag tarball) and searched with `grep -n`.
- This host runs the same kernel on the same hardware family. DMI reports `LENOVO`, `Yoga Pro 9 16IRP8`, with an i9-13905H. **GNOME, mutter, IBus and Chrome are not installed here** (`dpkg-query`), and there is no root access, so every user-space claim rests on source code. The `[observed]` items are read-only `/proc` and `/sys` reads.
- Each claim carries exactly one tag: **[spec] [code] [doc] [observed] [illustration] [unknown]**. The IBM PC/AT Technical Reference was not reachable (bitsavers returned 403). In its place, the `[spec]` items for the 8042 use A. Brouwer's transcription of the AT keyboard-controller interface, which is a secondary source.

---

## Causal steps (key press)

### A. Hardware and firmware

1. **The embedded controller (EC) scans the key matrix and detects Enter.** How it scans, how often, and how it debounces are vendor firmware. **[unknown]**

2. **The firmware exposes a PS/2 keyboard at the legacy 8042 ports. Linux sees no separate keyboard chip.**
   - On this host, ACPI declares `\_SB_.PC00.LPCB.PS2K` (HID `IDEA0102`, PNP `PNP0303`) with `io 0x60`, `io 0x64` and `irq 1`. The EC, `\_SB_.PC00.LPCB.H_EC` (`PNP0C09`), sits on the same LPC/eSPI bridge. **[observed]**
   - That the EC implements this 8042 emulation is the usual design and fits the ACPI layout, but it was not verified. **[unknown]**

3. **The controller is in "translate" mode, so the CPU reads set-1 codes.**
   - In the AT controller's command byte, bit 6 means "translate keyboard scancodes". Translation turns a set-2 `f0` prefix into "OR 0x80 on the next byte". For Enter, set 2 is `5a` and its translation is `1c` ([Brouwer §11, command byte](https://www.win.tue.nl/~aeb/linux/kbd/scancodes-11.html); [§10.3 and table row "Enter"](https://www.win.tue.nl/~aeb/linux/kbd/scancodes-10.html)). **[spec]**
   - Linux names that bit `I8042_CTR_XLATE 0x40` ([i8042.h:53](https://github.com/torvalds/linux/blob/v7.0/include/linux/i8042.h#L53)). If firmware left translation off, the driver goes "direct" ([i8042.c:1038-1049](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/i8042.c#L1038-L1049)). The port type is `SERIO_8042_XL` only when it is not direct ([i8042.c:1331](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/i8042.c#L1331); [serio.h:30,34](https://github.com/torvalds/linux/blob/v7.0/include/uapi/linux/serio.h#L30-L34)). **[code]**
   - `/sys/devices/platform/i8042/serio0/id/type` is `06` (`SERIO_8042_XL`), `set` is `2`, and the input name is "AT Translated Set 2 keyboard". The firmware therefore left XLATE on. **[observed]**
   - Whether the EC really runs set-2 codes through a translation table, or emits set-1 bytes directly, cannot be seen from the host. **[unknown]**

4. **One byte becomes one edge interrupt on IRQ 1.**
   - The controller sets OBF (status bit 0, "output buffer full"). Reading port 0x60 clears it ([Brouwer §11.1](https://www.win.tue.nl/~aeb/linux/kbd/scancodes-11.html)). **[spec]**
   - On this host, `/proc/interrupts` shows `1: … IR-IO-APIC 1-edge i8042`. `/sys/kernel/irq/1` shows `chip_name=IR-IO-APIC`, `type=edge` and `actions=i8042`, with all 28 interrupts so far on CPU 3. "IR" means the line passes through VT-d interrupt remapping. **[observed]**
   - A legacy ISA IRQ is marked edge-triggered, so the IO-APIC code installs `handle_edge_irq` ([io_apic.c:845-860](https://github.com/torvalds/linux/blob/v7.0/arch/x86/kernel/apic/io_apic.c#L845-L860)). **[code]**
   - How SERIRQ or eSPI virtual wires carry the EC's request to IO-APIC pin 1 was not inspected. **[unknown]**

### B. Kernel: interrupt to evdev, all in hard-IRQ context

5. **The x86 entry code dispatches the vector to the IRQ descriptor.**
   - `common_interrupt` (`DEFINE_IDTENTRY_IRQ`) calls `call_irq_handler`, which looks up `vector_irq[vector]`. On x86-64 it then calls `generic_handle_irq_desc` ([arch/x86/kernel/irq.c:258-264](https://github.com/torvalds/linux/blob/v7.0/arch/x86/kernel/irq.c#L258-L264), [L281-288](https://github.com/torvalds/linux/blob/v7.0/arch/x86/kernel/irq.c#L281-L288), [L326-337](https://github.com/torvalds/linux/blob/v7.0/arch/x86/kernel/irq.c#L326-L337)). **[code]**
   - `handle_edge_irq` acks the chip and then calls `handle_irq_event` ([kernel/irq/chip.c:823-858](https://github.com/torvalds/linux/blob/v7.0/kernel/irq/chip.c#L823-L858)). `__handle_irq_event_percpu` calls each `action->handler` ([handle.c:185-209](https://github.com/torvalds/linux/blob/v7.0/kernel/irq/handle.c#L185-L209)). **[code]**

6. **`i8042_interrupt` reads the status port, then the data port.**
   - The handler was registered with `request_irq(I8042_KBD_IRQ, i8042_interrupt, IRQF_SHARED, "i8042", …)` ([i8042.c:1495-1496](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/i8042.c#L1495-L1496)). It is not threaded. **[code]**
   - `i8042_interrupt` → `i8042_handle_data`. Under `i8042_lock`, that function does `str = inb(0x64)` and returns if OBF is clear. It then does `data = inb(0x60)` and picks the KBD or AUX port from `I8042_STR_AUXDATA` (0x20). Next it runs `i8042_filter` (extra ACKs, platform filters), drops the lock, and calls `serio_interrupt(serio, data, dfl)` ([i8042.c:557-611](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/i8042.c#L557-L611); port I/O at [i8042-acpipnpio.h:40-55](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/i8042-acpipnpio.h#L40-L55); bits at [i8042.h:37,42](https://github.com/torvalds/linux/blob/v7.0/include/linux/i8042.h#L37-L42)). **[code]**
   - The byte for an Enter press is `0x1c`. **[illustration]**

7. **The serio and libps2 layers pass the byte to atkbd.**
   - `serio_interrupt` takes `serio->lock` and calls `serio->drv->interrupt` ([serio.c:961-976](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/serio.c#L961-L976)). **[code]**
   - **v7.0 has no `atkbd_interrupt`.** atkbd's `.interrupt` is `ps2_interrupt` ([atkbd.c:1440](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L1440)). That function runs `atkbd_pre_receive_byte`. If no PS/2 command is in flight, it calls `receive_handler` = `atkbd_receive_byte` ([libps2.c:597-622](https://github.com/torvalds/linux/blob/v7.0/drivers/input/serio/libps2.c#L597-L622); wired at [atkbd.c:1286-1287](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L1286-L1287)). **[code]**

8. **atkbd turns `0x1c` into `KEY_ENTER` (28).**
   - For `SERIO_8042_XL`, atkbd sets `translated = true` ([atkbd.c:1293-1294](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L1293-L1294)). At connect time, `atkbd_set_keycode_table` builds `keycode[i] = atkbd_set2_keycode[atkbd_unxlate_table[i]]` ([L1125-1140](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L1125-L1140)). In effect, the kernel undoes the 8042 translation and indexes its set-2 table. **[code]**
   - `atkbd_unxlate_table[0x1c] = 90 = 0x5a` ([L127](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L127)), and `atkbd_set2_keycode[0x5a] = 28` ([L92](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L92)). `KEY_ENTER` is 28 ([input-event-codes.h:104](https://github.com/torvalds/linux/blob/v7.0/include/uapi/linux/input-event-codes.h#L104)). **[code]**
   - `atkbd_receive_byte` emits `EV_MSC/MSC_RAW` and takes the release bit with `release = code >> 7` (L457-469). Prefix bytes (`e0`, `e1`) return early (L478-483). It then looks up `keycode = atkbd->keycode[code]` and emits `EV_MSC/MSC_SCAN` (L502-511). For a new press it calls `input_event(dev, EV_KEY, keycode, 1)` and `input_sync(dev)` ([L442-562](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L442-L562)). **[code]**
   - `softraw=1` (so no `MSC_RAW` bit in `mscbit`) and `softrepeat=0` in sysfs. `B: EV=120013` means SYN, KEY, MSC, LED and REP. **[observed]**

9. **The input core filters the event, batches it, and flushes on `SYN_REPORT`.**
   - `input_event` checks `evbit`, takes `dev->event_lock` with IRQs off, and calls `input_handle_event` ([input.c:391-399](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input.c#L391-L399)). **[code]**
   - For `EV_KEY`, `input_get_disposition` passes the event only if the key's bit in `dev->key` actually changes. Value 2 (autorepeat) bypasses that state check. `SYN_REPORT` yields `INPUT_PASS_TO_HANDLERS | INPUT_FLUSH` ([L220-249](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input.c#L220-L249)). **[code]**
   - Every non-SYN event also feeds `add_input_randomness`, so keystroke timing seeds the kernel RNG ([L358-372](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input.c#L358-L372)). **[code]**
   - `input_event_dispose` appends to `dev->vals[]`. On FLUSH, `input_pass_values` runs the handles: filters first, then regular handles, or only the grabbing handle if there is one ([L111-145](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input.c#L111-L145), [L318-350](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input.c#L318-L350)). **[code]**
   - The kernel docs say `input_sync()` tells receivers "that we've sent a complete report" ([input-programming.rst:116-123](https://github.com/torvalds/linux/blob/v7.0/Documentation/input/input-programming.rst#L116-L123)). **[doc]**
   - The packet for one press is: `MSC_SCAN 0x1c`, `KEY_ENTER 1`, `SYN_REPORT`. **[illustration]**

10. **Four handlers see the packet; only evdev's leads to Chrome** (`H: Handlers=sysrq kbd event3 leds` **[observed]**).
    - **sysrq** is a `.filter` ([sysrq.c:936](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/sysrq.c#L936), [L1034-1035](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/sysrq.c#L1034-L1035)). It suppresses keys only while SysRq mode is active (`suppress = sysrq->active`, [sysrq.c:899](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/sysrq.c#L899)). Otherwise it records key state and lets Enter through. **[code]**
    - **kbd** is the VT console keyboard ([input.rst:109-113](https://github.com/torvalds/linux/blob/v7.0/Documentation/input/input.rst#L109-L113)). **[doc]**
    - `kbd_event` → `kbd_keycode` runs for every key ([keyboard.c:1506-1521](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/vt/keyboard.c#L1506-L1521)). But logind's `session_prepare_vt` puts the session's VT into `KDSKBMODE K_OFF` and `KD_GRAPHICS` ([logind-session.c:1378-1390](https://github.com/systemd/systemd/blob/v259.9/src/login/logind-session.c#L1378-L1390)), and `K_OFF` maps to `VC_OFF` ([keyboard.c:1821-1823](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/vt/keyboard.c#L1821-L1823)). **[code]**
    - Enter's keysym is of type `KT_SPEC`, and `k_spec` returns early in `VC_OFF` ([keyboard.c:651-662](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/vt/keyboard.c#L651-L662)). Letters such as `g` stop at [L1494-1495](https://github.com/torvalds/linux/blob/v7.0/drivers/tty/vt/keyboard.c#L1494-L1495). Nothing goes to a tty. Even with a tty, the kbd handler writes to a VT, never to a GUI window. **[code]**
    - **leds** (`input_leds_event`, [input-leds.c:72](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input-leds.c#L72), [L203-204](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input-leds.c#L203-L204)) mirrors `EV_LED` state into `input3::capslock`, `::numlock` and `::scrolllock` (**[observed]** in sysfs). It ignores `EV_KEY`. **[code]**

11. **evdev copies the packet into each open client's ring and wakes readers.**
    - `evdev_events` loops over **every** client in `client_list`, or only the grabbing client ([evdev.c:291-310](https://github.com/torvalds/linux/blob/v7.0/drivers/input/evdev.c#L291-L310)). **[code]**
    - `evdev_pass_values` timestamps the events with the client's clock and drops empty `SYN_REPORT`s. On a real `SYN_REPORT` it calls `wake_up_interruptible_poll(…EPOLLIN…)` ([L244-286](https://github.com/torvalds/linux/blob/v7.0/drivers/input/evdev.c#L244-L286)). **[code]**
    - If the ring overflows, `__pass_event` replaces the queue with `SYN_DROPPED` plus the newest event ([L214-242](https://github.com/torvalds/linux/blob/v7.0/drivers/input/evdev.c#L214-L242)). **[code]**
    - `struct input_event` holds time, type, code and value. For `EV_KEY`, value 0 is release, 1 is press and 2 is autorepeat ([input.rst:255-279](https://github.com/torvalds/linux/blob/v7.0/Documentation/input/input.rst#L255-L279); [event-codes.rst:97-117](https://github.com/torvalds/linux/blob/v7.0/Documentation/input/event-codes.rst#L97-L117)). **[doc]**

### C. User space: logind, libinput, mutter

12. **mutter holds `/dev/input/event3` through logind, not through file permissions.**
    - The node is `crw-rw---- root input 13,67`. **[observed]**
    - libinput calls mutter's `open_restricted`. For non-`/sys` paths it sets `META_DEVICE_FILE_FLAG_TAKE_CONTROL` ([meta-seat-impl.c:2946-2977](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L2946-L2977)). The device pool then calls `TakeDevice(major, minor)` on the logind session over D-Bus ([meta-device-pool.c:179-205](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-device-pool.c#L179-L205), [L255-269](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-device-pool.c#L255-L269)). **[code]**
    - logind checks that the caller is the session controller and opens the node `O_RDWR|O_CLOEXEC|O_NOCTTY|O_NONBLOCK`. If the session is inactive, it revokes the fd at once with `EVIOCREVOKE`. It returns the fd as a D-Bus handle ([logind-session-dbus.c:563-610](https://github.com/systemd/systemd/blob/v259.9/src/login/logind-session-dbus.c#L563-L610); [logind-session-device.c:99-107](https://github.com/systemd/systemd/blob/v259.9/src/login/logind-session-device.c#L99-L107), [L138-170](https://github.com/systemd/systemd/blob/v259.9/src/login/logind-session-device.c#L138-L170); kernel side [evdev.c:1090-1094](https://github.com/torvalds/linux/blob/v7.0/drivers/input/evdev.c#L1090-L1094)). **[code]**
    - This is why a VT switch silences a background session: its evdev clients are revoked, and `evdev_pass_values` returns early for `client->revoked`. **[code]**

13. **mutter's input thread wakes, and libinput reads the packet.**
    - mutter runs libinput on a dedicated "Mutter Input Thread" ([meta-seat-impl.c:3165-3235](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L3165-L3235), started at [L3259-3261](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L3259-L3261)). It watches `libinput_get_fd` with a GSource ([L3119-3135](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L3119-L3135)). That fd is libinput's epoll set over the device fds ([libinput.c:1829-1846](https://gitlab.freedesktop.org/libinput/libinput/-/blob/1.31.1/src/libinput.c#L1829-L1846)). **[code]**
    - `dispatch_libinput` → `libinput_dispatch` → `process_events` ([L372-380](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L372-L380), [L2931-2943](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L2931-L2943)). **[code]**
    - Inside, `evdev_device_dispatch` drains the fd with `libevdev_next_event`, which is the `read()` of `struct input_event` ([evdev.c:1041-1054](https://gitlab.freedesktop.org/libinput/libinput/-/blob/1.31.1/src/evdev.c#L1041-L1054)). libinput sets the evdev clock to `CLOCK_MONOTONIC` ([evdev.c:2296](https://gitlab.freedesktop.org/libinput/libinput/-/blob/1.31.1/src/evdev.c#L2296)). **[code]**

14. **libinput emits `LIBINPUT_EVENT_KEYBOARD_KEY` and drops kernel repeats.**
    - `fallback_process_key` ignores `value == 2` ("ignore kernel key repeat") and keys whose state does not change ([evdev-fallback.c:586-622](https://gitlab.freedesktop.org/libinput/libinput/-/blob/1.31.1/src/evdev-fallback.c#L586-L622)). **[code]**
    - `keyboard_notify_key` stores the keycode, the state and the **seat-wide** key count ([libinput.c:2462-2486](https://gitlab.freedesktop.org/libinput/libinput/-/blob/1.31.1/src/libinput.c#L2462-L2486)). **[code]**

15. **mutter's input thread runs XKB and queues a Clutter key event.**
    - `process_device_event` drops presses whose `seat_key_count != 1` (the same key already held on another keyboard). It then calls `meta_seat_impl_notify_key_in_impl` ([meta-seat-impl.c:2379-2421](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L2379-L2421)). **[code]**
    - That function converts `keycode = evdev + 8` ([L615](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L615); [meta-xkb-utils.c:154-158](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-xkb-utils.c#L154-L158)). It looks up the keysym in the seat `xkb_state` (`XKB_KEY_Return`), builds the event with `meta_key_event_new_from_evdev`, and updates the XKB state. Then it calls `queue_event` ([L580-660](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L580-L660)), and **arms mutter's own repeat timer** (step 24). **[code]**
    - `queue_event` → `_clutter_event_push` pushes onto a `GAsyncQueue` and wakes the main context ([meta-seat-impl.c:409-425](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L409-L425); [clutter-event.c:944-964](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/clutter/clutter/clutter-event.c#L944-L964)). **[code]**

16. **On the compositor's main thread, the event goes through mutter's filter.**
    - The backend's GSource pops the event (`dispatch_clutter_event`) and calls `clutter_stage_handle_event` ([meta-backend.c:1119-1137](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/meta-backend.c#L1119-L1137)). That function runs the event filters ([clutter-main.c:160-234](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/clutter/clutter/clutter-main.c#L160-L234); [clutter-event.c:1236-1258](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/clutter/clutter/clutter-event.c#L1236-L1258)). mutter's own filter is `event_callback` → `meta_display_handle_event` ([events.c:310-332](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/core/events.c#L310-L332)). **[code]**
    - The order inside `meta_display_handle_event` ([events.c:116-307](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/core/events.c#L116-L307)) is **[code]**:
      1. captured input and the a11y grab;
      2. **the text-input (IME) filter** (`meta_wayland_text_input_update`, L168-171), see step 17;
      3. updating the user time;
      4. **keybindings** (`meta_keybindings_process_event`, L256-258). This is where Super, Alt+Tab and the like are swallowed. Plain Enter has no binding, so `process_event` → `get_keybinding` finds nothing ([keybindings.c:1421-1435](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/core/keybindings.c#L1421-L1435), [L1692-1714](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/core/keybindings.c#L1692-L1714));
      5. no forwarding if the shell's stage UI holds key focus (L263-267);
      6. `meta_wayland_compositor_handle_event` (L304).

17. **With Chrome's text-input-v3 active, Enter first goes to the IBus round trip** (the default in this stack, see Alternatives).
    - If the focused surface has text-input enabled, `meta_wayland_text_input_update` passes key events to `clutter_input_focus_filter_event` → `clutter_input_method_filter_key_event` ([meta-wayland-text-input.c:897-920](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-text-input.c#L897-L920); [clutter-input-focus.c:184-203](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/clutter/clutter/clutter-input-focus.c#L184-L203)). **[code]**
    - gnome-shell's `InputMethod` (installed at [main.js:240-241](https://gitlab.gnome.org/GNOME/gnome-shell/-/blob/50.1/js/ui/main.js#L240-L241)) returns `true` and calls `IBus.InputContext.process_key_event_async(keysym, keycode-8, state)`. On reply it calls `notify_key_event(event, retval)` ([inputMethod.js:331-357](https://gitlab.gnome.org/GNOME/gnome-shell/-/blob/50.1/js/misc/inputMethod.js#L331-L357)). **[code]**
    - If IBus did not consume the key, mutter re-queues a copy flagged `CLUTTER_EVENT_FLAG_INPUT_METHOD` ([clutter-input-method.c:322-352](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/clutter/clutter/clutter-input-method.c#L322-L352)). The IM filter skips that copy ([L452-466](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/clutter/clutter/clutter-input-method.c#L452-L466)), so it takes steps 16.3–16.6. **[code]**
    - With a plain XKB layout, the shell still selects an IBus engine `xkb:<layout>::<lang>` ([status/keyboard.js:510-522](https://gitlab.gnome.org/GNOME/gnome-shell/-/blob/50.1/js/ui/status/keyboard.js#L510-L522)). Whether that engine passes Enter through was not read in the IBus source. **[unknown]**

18. **mutter sends `wl_keyboard.key` with the evdev code.**
    - `meta_wayland_seat_handle_event` → `meta_wayland_keyboard_handle_event` ([meta-wayland-seat.c:509-513](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-seat.c#L509-L513)). That function ignores synthetic events that are not from the IM ([meta-wayland-keyboard.c:624-628](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L624-L628)). **[code]**
    - `meta_wayland_keyboard_broadcast_key` takes `key = clutter_event_get_event_code()` (the **evdev** code, 28), takes the next serial, records the key-down serial, and calls `wl_keyboard_send_key(resource, serial, time, key, PRESSED)` for each `wl_keyboard` of the focused client ([L236-297](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L236-L297)). **[code]**
    - The protocol says the key is a platform code to be fed to the keymap, and that for `xkb_v1` "clients must add 8" ([wayland.xml:2459](https://gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0/protocol/wayland.xml#L2459), [L2532-2562](https://gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0/protocol/wayland.xml#L2532-L2562)). **[spec]**
    - The message waits in the client buffer until `wayland_event_source_prepare` calls `wl_display_flush_clients` on the next main-loop iteration ([meta-wayland.c:129-137](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland.c#L129-L137)). It is not tied to a frame. **[code]**
    - The keymap was shared earlier, when the keyboard was bound. `send_keymap` passes a read-only anonymous file fd (`XKB_V1`), and Chrome maps it `MAP_PRIVATE` from v7 ([meta-wayland-keyboard.c:117-145](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L117-L145); [wayland.xml:2463-2475](https://gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0/protocol/wayland.xml#L2463-L2475)). **[code]**

### D. Chrome

19. **Chrome 159 runs as a native Wayland client by default in this session.**
    - The browser process calls `ui::SetOzonePlatformForLinuxIfNeeded` before the sandbox ([chrome_main_delegate.cc:1774-1785](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/app/chrome_main_delegate.cc#L1774-L1785)). **[code]**
    - Unless `--ozone-platform` is given, `use_wayland` starts as `XDG_SESSION_TYPE == "wayland"`. It is overridden only when exactly one of Wayland (`WAYLAND_SOCKET` / `WAYLAND_DISPLAY` / `$XDG_RUNTIME_DIR/wayland-0`) or X11 (`DISPLAY`) is reachable. The result is appended as `--ozone-platform=wayland` or `=x11` ([display_server_utils.cc:33-44](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/linux/display_server_utils.cc#L33-L44), [L61-90](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/linux/display_server_utils.cc#L61-L90)). **[code]**
    - In GNOME on Wayland, the session type is `wayland`, so both cases (DISPLAY set for Xwayland, or not) give Wayland. **[code]**
    - **The code read for 159 has no `--ozone-platform-hint` logic.** `platform_selection.cc` reads only `--ozone-platform` ([L17-25](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform_selection.cc#L17-L25); [ozone_switches.cc:10](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/public/ozone_switches.cc#L10)). **[code]**
    - Whether Google's `.desktop` file or wrapper adds flags was not checked. **[unknown]**

20. **Chrome's browser UI thread reads the socket and calls `WaylandKeyboard::OnKey`.**
    - Outside single-process mode, `use_threaded_polling` is false ([ozone_platform_wayland.cc:273-289](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/ozone_platform_wayland.cc#L273-L289)). The `wl_display` fd is therefore watched on the UI thread's message pump ([wayland_event_watcher.cc:127-174](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/platform/wayland/wayland_event_watcher.cc#L127-L174)). **[code]**
    - Chrome binds `wl_seat` up to v10 ([wayland_seat.cc:21-39](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_seat.cc#L21-L39)). mutter advertises v10 ([meta-wayland-versions.h:38](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-versions.h#L38)). **[code]**
    - `OnKey` → `ProcessKey`. That function records the press serial and updates `auto_repeat_handler_` ([wayland_keyboard.cc:306-316](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_keyboard.cc#L306-L316), [L402-442](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_keyboard.cc#L402-L442)). **[code]**
    - `DispatchKey` maps the code with `KeycodeConverter::EvdevCodeToDomCode(28)` → evdev+8 → `DomCode::ENTER` ([L444-460](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_keyboard.cc#L444-L460); [keycode_converter.cc:105](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/dom/keycode_converter.cc#L105), [L207-211](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/dom/keycode_converter.cc#L207-L211)). In the row `DOM_CODE(0x070028, 0x001c, 0x0024, …, "Enter")`, USB HID 0x28 = evdev 28 = XKB 36 ([dom_code_data.inc:183](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/dom/dom_code_data.inc#L183)). **[code]**

21. **xkbcommon, with mutter's keymap, gives `DomKey::ENTER` and `VKEY_RETURN`.**
    - `OnKeymap` mmaps the fd and calls `SetCurrentLayoutFromBuffer` → `xkb_keymap_new_from_buffer` → `xkb_state_new` ([wayland_keyboard.cc:243-275](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_keyboard.cc#L243-L275); [xkb_keyboard_layout_engine.cc:899-917](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/ozone/layout/xkb/xkb_keyboard_layout_engine.cc#L899-L917); [keymap.c:202](https://github.com/xkbcommon/libxkbcommon/blob/xkbcommon-1.13.1/src/keymap.c#L202)). `wl_keyboard.modifiers` keeps that state in sync. **[code]**
    - `WaylandEventSource::OnKeyboardKeyEvent` calls `layout_engine->Lookup` ([wayland_event_source.cc:244-310](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_event_source.cc#L244-L310)). `XkbLookup` calls `xkb_state_key_get_one_sym` and `xkb_state_key_get_utf32` ([xkb_keyboard_layout_engine.cc:1057-1074](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/ozone/layout/xkb/xkb_keyboard_layout_engine.cc#L1057-L1074); [state.c:1438](https://github.com/xkbcommon/libxkbcommon/blob/xkbcommon-1.13.1/src/state.c#L1438), [L1551](https://github.com/xkbcommon/libxkbcommon/blob/xkbcommon-1.13.1/src/state.c#L1551)). **[code]**
    - `XKB_KEY_Return` is non-printable, so it maps to `DomKey::ENTER` ([keyboard_code_conversion_xkb.cc:33-35](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/keyboard_code_conversion_xkb.cc#L33-L35)) and then to `VKEY_RETURN` ([dom_us_layout_data.h:279](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/dom_us_layout_data.h#L279); path in [xkb_keyboard_layout_engine.cc:828-838](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/ozone/layout/xkb/xkb_keyboard_layout_engine.cc#L828-L838)). **[code]**
    - The `ui::KeyEvent(kKeyPressed, VKEY_RETURN, DomCode::ENTER, flags, DomKey::ENTER, ts)` is targeted at the keyboard-focused `WaylandWindow`. It is marked "IME ignored" (a real `wl_keyboard.key`, not a peek) and dispatched (L271-309). **[code]**
    - Chrome finds xkbcommon through `pkg_config("xkbcommon")` ([ui/events/ozone/layout/BUILD.gn:10-12](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/ozone/layout/BUILD.gn#L10-L12)). That the shipped binary loads the system 1.13.1 at run time was not checked. **[unknown]**

22. **Platform window, then aura, then IME, then views.**
    - `PlatformEventSource::DispatchEvent` runs the dispatchers ([platform_event_source.cc:82-103](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/platform/platform_event_source.cc#L82-L103)). `WaylandWindow::DispatchEvent` sends key events to the root parent window, or to an active bubble ([wayland_window.cc:873-887](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_window.cc#L873-L887)). From there it goes to `PlatformWindowDelegate::DispatchEvent` ([L1239-1250](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_window.cc#L1239-L1250)), then `WindowTreeHostPlatform::DispatchEvent` (`TRACE_EVENT0("input", …)`) and `SendEventToSink` ([window_tree_host_platform.cc:305-310](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/aura/window_tree_host_platform.cc#L305-L310)). **[code]**
    - In pre-dispatch, `WindowEventDispatcher::PreDispatchKeyEvent` hands the event to `InputMethodAuraLinux::DispatchKeyEvent` ([window_event_dispatcher.cc:639-640](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/aura/window_event_dispatcher.cc#L639-L640), [L1165-1185](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/aura/window_event_dispatcher.cc#L1165-L1185)). **[code]**
    - `WaylandInputMethodContext::DispatchKeyEvent` returns `false` for a non-peek key unless Chrome's local `CharacterComposer` (dead keys and compose sequences) consumes it ([wayland_input_method_context.cc:347-368](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_input_method_context.cc#L347-L368)). On `false`, `DispatchKeyEventPostIME` re-sends the event to the sink with IME skipped ([input_method_auralinux.cc:136-224](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ime/linux/input_method_auralinux.cc#L136-L224); [window_tree_host.cc:306-322](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/aura/window_tree_host.cc#L306-L322)). **[code]**
    - That the composer passes a plain Enter through is expected, but its source was not read. **[unknown]**
    - The focused aura window's `NativeWidgetAura::OnKeyEvent` → `Widget::OnKeyEvent` → `SendEventToSink` (the RootView) ([native_widget_aura.cc:1343-1354](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/widget/native_widget_aura.cc#L1343-L1354); [widget.cc:2315-2321](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/widget/widget.cc#L2315-L2321)). `ViewTargeter::FindTargetForKeyEvent` returns `FocusManager::GetFocusedView()` ([view_targeter.cc:77-81](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/view_targeter.cc#L77-L81)), which is the omnibox. **[code]**

23. **The omnibox handler decides to navigate. This is where the note stops.**
    - `View::OnKeyEvent` → `Textfield::OnKeyPressed` → `controller_->HandleKeyEvent(this, event)` ([view.cc:1808-1815](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/view.cc#L1808-L1815); [textfield.cc:829-845](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L829-L845)). `OmniboxViewViews` is a `views::Textfield` and its own controller ([omnibox_view_views.h:82-84](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.h#L82-L84); [omnibox_view_views.cc:245](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L245)). **[code]**
    - In `case ui::VKEY_RETURN`, Ctrl may first open AI Mode if `kShowRhsAimHint` is set. Otherwise the code computes a `WindowOpenDisposition` from the modifiers. With the popup open and no Ctrl, it calls `edit_model()->OpenCurrentSelection(event.time_stamp(), disposition, /*via_keyboard=*/true)`. In any other case it calls `OpenSelection(kNoMatch, …)` (the Ctrl+Enter "www.…com" path). It returns `true` ([omnibox_view_views.cc:2248-2290](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2248-L2290)). **[code]**
    - `OpenCurrentSelection` opens `popup_selection_`, the match the popup already shows ([omnibox_edit_model.cc:1066-1080](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1066-L1080)). The omnibox note continues from here. **[code]**
    - Because the handler returned `true`, the event stops propagating, and `InputMethodAuraLinux` never calls `InsertChar`. No `'\r'` is ever inserted ([input_method_auralinux.cc:204-224](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ime/linux/input_method_auralinux.cc#L204-L224)). **[code]**

### E. Release and repeat

24. **Key repeat comes from the compositor (server side), not from Chrome.**
    - Wayland 1.24 `wl_keyboard` v10 adds `key_state.repeated = 2`. A compositor may send it after a `repeat_info` with rate 0 ([wayland.xml:2515-2530](https://gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0/protocol/wayland.xml#L2515-L2530), [L2552-2555](https://gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0/protocol/wayland.xml#L2552-L2555), [L2595-2614](https://gitlab.freedesktop.org/wayland/wayland/-/blob/1.24.0/protocol/wayland.xml#L2595-L2614)). **[spec]**
    - For clients at v10 or later, mutter sends `repeat_info(0, 0)` ([meta-wayland-keyboard.c:376-408](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L376-L408)). It then forwards its own timer repeats from the input thread as `WL_KEYBOARD_KEY_STATE_REPEATED` (`keyboard_repeat` with `AUTOREPEAT_VALUE` 2, [meta-seat-impl.c:383-405](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L383-L405), [L690-728](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L690-L728); sent at [meta-wayland-keyboard.c:276-293](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L276-L293)). **[code]**
    - Chrome binds v10. It turns its own repeater off when the rate is 0 ([wayland_keyboard.cc:336-358](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_keyboard.cc#L336-L358)) and dispatches `REPEATED` as `EF_IS_REPEAT` ([L409-439](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_keyboard.cc#L409-L439)). **The classic "client-side repeat" applies only to clients below v10.** For those, mutter sends GNOME's `repeat-interval` and `delay` ([L444](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L444)) and Chrome's `EventAutoRepeatHandler` repeats on its own. **[code]**
    - Hardware typematic still runs: atkbd sets 250 ms / 33 ms, and the kernel's software timer stays off ([atkbd.c:1222-1225](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L1222-L1225); [input.c:2351-2352](https://github.com/torvalds/linux/blob/v7.0/drivers/input/input.c#L2351-L2352)). The EC's repeated make codes become value-2 events, which libinput discards (step 14). **[code]**
    - On this host, gsettings reports `delay 500` and `repeat-interval 30`. These are schema defaults; there is no GNOME session here. **[observed]**

25. **Release follows the same path with the high bit set.**
    - `0x9c` gives `release = 1`, so atkbd emits value 0 ([atkbd.c:465](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L465), [L549-551](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L549-L551)). libinput reports `RELEASED` with seat count 0. mutter clears its repeat source ([meta-seat-impl.c:690-698](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/backends/native/meta-seat-impl.c#L690-L698)) and sends `wl_keyboard.key(…, 0)`. **[code]**
    - `HandleKeyEvent` returns `false` for releases, except for Ctrl ([omnibox_view_views.cc:2223-2230](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2223-L2230)). By then the navigation has already started. **[code]**

### F. How the character keys differ (`g`, `o`, …, `m`)

26. **The kernel, compositor and Wayland path is the same; only the key code differs.**
    - `g` is translated set-1 `0x22`. `atkbd_unxlate_table[0x22] = 0x34` ([atkbd.c:128](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L128)) and `atkbd_set2_keycode[0x34] = 34 = KEY_G` ([L90](https://github.com/torvalds/linux/blob/v7.0/drivers/input/keyboard/atkbd.c#L90); [input-event-codes.h:110](https://github.com/torvalds/linux/blob/v7.0/include/uapi/linux/input-event-codes.h#L110)). In Chrome it is `DomCode` "KeyG" ([dom_code_data.inc:149](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/dom/dom_code_data.inc#L149)) with a printable keysym, so `DomKey` is the character. **[code]**
    - Shift for `:`/`.` is a modifier key. It produces its own `wl_keyboard.key` and `wl_keyboard.modifiers`. **[illustration]**

27. **Characters are inserted after the key event, by the IME layer.**
    - `OmniboxViewViews::HandleKeyEvent` has no case for `VKEY_G`, so the key is not handled. `InputMethodAuraLinux` then calls `GetTextInputClient()->InsertChar(*event)` for an unfiltered press that has a character ([input_method_auralinux.cc:204-224](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ime/linux/input_method_auralinux.cc#L204-L224)). **[code]**
    - `Textfield::InsertChar` → `DoInsertChar` → `OnAfterUserAction` → `OmniboxViewViews::OnAfterUserAction` → `OnAfterPossibleChange` → `OmniboxEditModel::OnAfterPossibleChange` → `view_->UpdatePopup()`, which runs `StartAutocomplete` ([textfield.cc:1808-1826](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L1808-L1826), [L2253-2259](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L2253-L2259), [L3095-3098](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/views/controls/textfield/textfield.cc#L3095-L3098); [omnibox_view_views.cc:1345-1356](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L1345-L1356), [L2435-2436](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/views/omnibox/omnibox_view_views.cc#L2435-L2436); [omnibox_edit_model.cc:1728](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1728), [L1781-1791](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L1781-L1791), [L720-764](https://github.com/chromium/chromium/blob/159.0.8154.112/chrome/browser/ui/omnibox/omnibox_edit_model.cc#L720-L764)). **[code]**
    - **Each letter starts autocomplete. Enter starts none and only opens what is already there.** **[code]**

---

## Overlaps and disappearances

- **Enter acts on an earlier result.** `OpenCurrentSelection` uses `popup_selection_` from the last autocomplete pass, which was started by the `m` keystroke (steps 23, 27). Whether async providers have finished by the time Enter arrives depends on timing. The omnibox note covers what happens then. **[code]**
- **The IME round trip can swallow Enter.** With an IBus engine that is composing (for example a CJK preedit), the engine consumes Enter to commit the preedit. Chrome then receives `zwp_text_input_v3.commit_string` ([meta-wayland-text-input.c:288](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-text-input.c#L288) → [wayland_input_method_context.cc:234-235](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_input_method_context.cc#L234-L235)) and no `wl_keyboard.key`, so a second Enter is needed to navigate. **[illustration]**
- **Three independent XKB states exist:** mutter's seat state (input thread), `MetaWaylandKeyboard`'s state (main thread, [L592-608](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/wayland/meta-wayland-keyboard.c#L592-L608)), and Chrome's. They are kept consistent through `wl_keyboard.modifiers`. **[code]**
- **Disappearances on the way:** the kernel drops duplicate key states (step 9). libinput drops kernel repeats and non-transitions (step 14). mutter drops non-seat-wide presses (step 15) and swallows keybindings (step 16). `kbd` throws everything away in `VC_OFF` (step 10). An evdev overflow collapses the queue to `SYN_DROPPED` (step 11). **[code]**
- **The keystroke also feeds the kernel RNG** (`add_input_randomness`, step 9). **[code]**
- **One interrupt per byte, not per key.** Enter takes two IRQs (`1c` on press, `9c` on release). Keys with an `e0` prefix, such as keypad Enter `e0 1c`, take two IRQs per transition ([Brouwer table row "KP-Enter"](https://www.win.tue.nl/~aeb/linux/kbd/scancodes-10.html)). **[spec]**

## Alternatives

- **USB HID keyboard (an external keyboard):**
  - `xhci_irq` → `handle_tx_event` → `xhci_giveback_urb_in_irq` → `usb_hcd_giveback_urb` ([xhci-ring.c:3177](https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c#L3177), [L2633](https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c#L2633), [L825-842](https://github.com/torvalds/linux/blob/v7.0/drivers/usb/host/xhci-ring.c#L825-L842)). The interrupt-IN URB's completion is `hid_irq_in` ([usbhid/hid-core.c:1155-1156](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/usbhid/hid-core.c#L1155-L1156), [L273-287](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/usbhid/hid-core.c#L273-L287)), which calls `hid_input_report` ([hid-core.c:2164](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/hid-core.c#L2164)). **[code]**
  - The boot report lists the pressed usages. `hid_input_array_field` diffs it against the previous report ([hid-core.c:1651-1684](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/hid-core.c#L1651-L1684)). `hidinput_hid_event` → `input_event` ([hid-input.c:1550](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/hid-input.c#L1550), [L1754](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/hid-input.c#L1754)) maps usage 0x28 through `hid_keyboard[0x28] = 28` ([L27-30](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/hid-input.c#L27-L30), [L754](https://github.com/torvalds/linux/blob/v7.0/drivers/hid/hid-input.c#L754)). **[code]**
  - From `input_event` onward, steps 9–27 are identical. The device's repeat is software (`input_enable_softrepeat` because the driver sets no `rep[]`), and libinput again discards it. **[code]**
  - The polling interval (bInterval) replaces the EC as the source of latency. **[illustration]**
  - Whether xHCI giveback runs in hard IRQ or in a BH was not checked. **[unknown]**
- **X11 via Xwayland** (`--ozone-platform=x11`, or `XDG_SESSION_TYPE=x11`):
  - Chrome selects x11 by the logic in step 19. **[code]**
  - mutter would then send `wl_keyboard.key` to Xwayland, its own Wayland client. Xwayland emits an X `KeyPress` with keycode 36 (evdev+8) to Chrome's X11 Ozone backend, which builds the same `ui::KeyEvent`. That code path was not read for this note. **[illustration]**
- **The IME path is the default, not a rare alternative:**
  - Chrome 159 has `kWaylandTextInputV3` `FEATURE_ENABLED_BY_DEFAULT` ([ui_base_features.cc:140](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/base/ui_base_features.cc#L140)), so `IsImeEnabled()` is true and text-input-v3 is created ([wayland_input_method_context.cc:83-87](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_input_method_context.cc#L83-L87), [L294-306](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/ozone/platform/wayland/host/wayland_input_method_context.cc#L294-L306)). **[code]**
  - gnome-shell always installs its IBus-backed `InputMethod` and spawns `ibus-daemon --panel disable` when no systemd unit exists ([ibusManager.js:111-113](https://gitlab.gnome.org/GNOME/gnome-shell/-/blob/50.1/js/misc/ibusManager.js#L111-L113)). **[code]**
  - With a CJK engine, characters arrive as `commit_string` instead of key-driven `InsertChar`. **[code]**
  - Whether IBus is installed and running on a stock Ubuntu 26.04 desktop was not verified; it is absent on this host. **[unknown]**

## Misleading shortcuts

- **"The keyboard sends ASCII."** It sends make/break scancodes: `5a` in set 2, `1c` after 8042 translation. The kernel turns that into `KEY_ENTER = 28`. The only "character" is in Chrome (`DomKey::ENTER`, U+000D, [dom_key_data.inc:35](https://github.com/chromium/chromium/blob/159.0.8154.112/ui/events/keycodes/dom/dom_key_data.inc#L35)), and the omnibox never inserts it. **[code]**
- **"The kernel delivers the key to the focused window."** The kernel has no windows. evdev copies the packet to every open client of `event3` (step 11). mutter alone chooses the surface, and logind decides who may read (step 12). **[code]**
- **"Wayland sends characters or keysyms."** It sends evdev codes plus a keymap fd. Each client runs xkbcommon itself (steps 18, 21). **[spec]**
- **"On Wayland, key repeat is client-side."** That holds below `wl_keyboard` v10 only. mutter 50.1 with Chrome 159 uses compositor-generated `repeated` events (step 24). **[code]**
- **"Chrome picks Wayland via `--ozone-platform-hint=auto`."** In the 159 code read, the session type and socket checks decide, with no hint switch (step 19). **[code]**
- **"Enter makes a network request."** Enter calls `OpenCurrentSelection` on a match computed during typing. Any earlier network activity comes from autocomplete or prediction and belongs to other notes. **[code]**
- **"There is an 8042 chip."** It is an ACPI-described emulation behind the LPC bridge (step 2). **[observed]**

## Inspectable and variable events (reproducible recipes, **not run here** unless marked)

| What | Command | Expected |
|---|---|---|
| IRQ count, run here | `grep i8042 /proc/interrupts` | 28 on CPU 3 at both reads (no keys pressed in between). **[observed]** With one Enter press and release, expect +2. **[illustration]** |
| Device and handlers, run here | `cat /proc/bus/input/devices`; `cat /sys/devices/platform/i8042/serio0/{id/type,set,softraw,softrepeat}` | `06 2 1 0` and the handlers listed above. **[observed]** |
| evdev packets | `sudo evtest /dev/input/event3` or `sudo libinput debug-events --device /dev/input/event3` | `EV_MSC MSC_SCAN 1c`, `EV_KEY KEY_ENTER 1`, `SYN_REPORT`, then `9c`/`0`. Holding the key shows value 2 in evtest; libinput hides them. **[illustration]** |
| Raw byte (v7.0 signature) | `sudo bpftrace -e 'kprobe:ps2_interrupt { printf("%02x fl=%x\n", arg1 & 0xff, arg2); }'`, or `kprobe:serio_interrupt` (same arg order). `atkbd_interrupt` **does not exist** in v7.0; `atkbd_receive_byte(ps2dev, u8 data)` also takes the byte in arg1. | `1c`, `9c`. **[illustration]** |
| IRQ timing | `sudo perf record -e irq:irq_handler_entry,irq:irq_handler_exit --filter 'irq == 1' -a -- sleep 10` | Entry/exit pairs on one CPU. **[illustration]** |
| Call graph | `cd /sys/kernel/tracing; echo i8042_interrupt > set_graph_function; echo function_graph > current_tracer; echo 1 > tracing_on` | `serio_interrupt → ps2_interrupt → atkbd_receive_byte → input_event → … evdev_events`, unless inlined. **[illustration]** |
| Compositor | Start the session with `MUTTER_DEBUG=input,input-events,wayland` (parsed at [util.c:216-225](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/core/util.c#L216-L225); topics at [L61-69](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/src/core/util.c#L61-L69); `verbose` defaults to true in [meson.options:169-173](https://gitlab.gnome.org/GNOME/mutter/-/blob/50.1/meson.options#L169-L173)) | "Queuing key press…", "Handling key press event code 28", "Sent event to wayland client". **[code]** |
| Wayland wire | `WAYLAND_DEBUG=client google-chrome --user-data-dir=$(mktemp -d) 2>&1 \| grep -E 'wl_keyboard\|text_input'` | `wl_keyboard#N.repeat_info(0, 0)` at bind, then `wl_keyboard#N.key(serial, ms, 28, 1)`. **[illustration]** |
| Chrome logs | `--enable-logging=stderr --vmodule=wayland_keyboard=1,wayland_event_source=1` only prints anomalies (for example "No focus surface"). Prefer a Perfetto or `chrome://tracing` trace with the `input` category (`WindowTreeHostPlatform::DispatchEvent`). | **[code]** |
| Variables | Layout or variant (keymap fd changes), IBus engine, `wl_keyboard` version (repeat semantics), `--ozone-platform`, a USB keyboard, the VT (revoked fds) | **[code]** |

## Timing magnitudes

- **Matrix scan and debounce in the EC:** vendor firmware, not measurable from the host. **[unknown]**
- **EC to OBF and IRQ:** unknown. On a real PS/2 wire, a byte is 11 bits that must arrive within 2 ms ([Brouwer §11](https://www.win.tue.nl/~aeb/linux/kbd/scancodes-11.html)). An emulated port needs no wire. **[spec]**
- **IRQ entry → `evdev_events` → wakeup:** a few µs, dominated by two port reads over LPC/eSPI (~1 µs each). **[illustration]**
- **evdev wakeup → mutter input thread → main-thread dispatch:** tens of µs to below 1 ms when idle. If the main thread is busy compositing, the wait can approach one frame (16.7 ms at 60 Hz, 8.3 ms at 120 Hz). The Wayland flush is per loop iteration, not per frame (step 18). **[illustration]**
- **IBus round trip (step 17):** one async D-Bus exchange to `ibus-daemon`, around 0.1–2 ms. **[illustration]**
- **Chrome UI thread to `HandleKeyEvent`:** µs when idle, more under load. **[illustration]**
- **Repeat:** 500 ms delay and a 30 ms interval from the GNOME defaults (step 24). **[observed]**
- **No latency was measured on this host.** **[unknown]**

## Unknowns

- EC firmware: scan rate, debounce, ghosting rules, whether it really translates set 2 to set 1, and how it raises IRQ 1 (SERIRQ or eSPI virtual wire). **[unknown]**
- Ubuntu's patches to mutter 50.1 and gnome-shell 50.1: not read. **[unknown]**
- Whether IBus is installed and running on stock Ubuntu 26.04, and whether `xkb:us::eng` passes Enter through: IBus source not read. **[unknown]**
- Whether the shipped Chrome loads the system libwayland and libxkbcommon, and whether its launcher adds Ozone flags. **[unknown]**
- `--ozone-platform-hint` was ruled out only in the files listed above plus a GitHub code search that returned nothing. A full-tree grep at the tag was not possible. **[unknown]**
- Whether xHCI URB giveback runs in hard IRQ or in a BH. **[unknown]**
- Every latency figure. **[unknown]**

## Sources

- **Linux v7.0:**
  - `drivers/input/serio/{i8042.c,i8042-acpipnpio.h,serio.c,libps2.c}`, `include/linux/i8042.h`, `include/uapi/linux/{serio.h,input.h,input-event-codes.h}`
  - `drivers/input/keyboard/atkbd.c`, `drivers/input/{input.c,evdev.c,input-leds.c}`, `drivers/tty/{vt/keyboard.c,sysrq.c}`
  - `arch/x86/kernel/{irq.c,apic/io_apic.c}`, `kernel/irq/{chip.c,handle.c}`
  - `drivers/hid/{usbhid/hid-core.c,hid-core.c,hid-input.c}`, `drivers/usb/host/xhci-ring.c`
  - `Documentation/input/{input.rst,event-codes.rst,input-programming.rst}`
- **systemd v259.9:** `src/login/{logind-session-dbus.c,logind-session-device.c,logind-session.c}`.
- **libinput 1.31.1:** `src/{evdev.c,evdev-fallback.c,libinput.c}`. **libxkbcommon 1.13.1:** `src/{keymap.c,state.c}`. **wayland 1.24.0:** `protocol/wayland.xml`.
- **mutter 50.1:**
  - `src/backends/native/{meta-seat-impl.c,meta-device-pool.c,meta-xkb-utils.c}`, `src/backends/meta-backend.c`
  - `clutter/clutter/{clutter-event.c,clutter-main.c,clutter-input-focus.c,clutter-input-method.c}`
  - `src/core/{events.c,keybindings.c,util.c}`, `src/wayland/{meta-wayland.c,meta-wayland-seat.c,meta-wayland-keyboard.c,meta-wayland-text-input.c,meta-wayland-versions.h}`, `meson.options`
- **gnome-shell 50.1:** `js/ui/main.js`, `js/ui/status/keyboard.js`, `js/misc/{inputMethod.js,ibusManager.js}`.
- **Chrome 159.0.8154.112:**
  - `chrome/app/chrome_main_delegate.cc`, `ui/linux/display_server_utils.cc`, `ui/ozone/{platform_selection.cc,public/ozone_switches.cc}`
  - `ui/ozone/platform/wayland/{ozone_platform_wayland.cc,host/wayland_seat.cc,host/wayland_keyboard.cc,host/wayland_event_source.cc,host/wayland_window.cc,host/wayland_input_method_context.cc}`, `ui/events/platform/{platform_event_source.cc,wayland/wayland_event_watcher.cc}`
  - `ui/events/ozone/layout/{BUILD.gn,xkb/xkb_keyboard_layout_engine.cc}`, `ui/events/keycodes/{dom/keycode_converter.cc,dom/dom_code_data.inc,dom/dom_key_data.inc,keyboard_code_conversion_xkb.cc,dom_us_layout_data.h}`
  - `ui/base/{ui_base_features.cc,ime/linux/input_method_auralinux.cc}`, `ui/aura/{window_tree_host_platform.cc,window_tree_host.cc,window_event_dispatcher.cc}`
  - `ui/views/{widget/native_widget_aura.cc,widget/widget.cc,view_targeter.cc,view.cc,controls/textfield/textfield.cc}`
  - `chrome/browser/ui/views/omnibox/omnibox_view_views.{h,cc}`, `chrome/browser/ui/omnibox/omnibox_edit_model.cc`
- **8042 interface (secondary transcription):** A. Brouwer, "Keyboard scancodes", §10 (scancode sets and translation) and §11 (the AT keyboard controller), win.tue.nl/~aeb/linux/kbd/.
- **Ubuntu versions:** the Launchpad API `getPublishedSources` for `resolute`, queried 2026-12-26.
