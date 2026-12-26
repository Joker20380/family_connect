> 2026-12-26: Windows and Linux have one window of 380×715 (380×660 on a low screen) that cannot be stretched, with a new look: [description](design/desktop-terminal.ru.md), reports for [Windows](releases/2026-12-26-windows-look.ru.md) and [Linux](releases/2026-12-26-linux-look.ru.md) (all in Russian). What is said below about window sizes and the number of tested combinations is history.

> Linux UI: GTK 4/libadwaita from 0.2.7. See [native UI report](releases/0.2.7.en.md) and [STATUS](STATUS.md). The Tk layout notes below are historical.

> Update 2026-09-10: Windows CI 34469456791 passed runtime layout checks (144 cases); Linux installed 0.2.1. Hardware DPI testing remains pending. Earlier local-only results below are historical.

# Linux and Windows application layout

2026-09-10. Source fixes; installed user applications have not been replaced.

Linux clipping came from a fixed vertical pack layout without scrolling, fixed label
wrap widths and a two-button row regardless of text size. Windows used an implicit
TableLayoutPanel row distribution and unconstrained localized labels. Larger fonts
and errors could push actions out of view.

Linux now wraps labels to the viewport, stacks secondary actions when needed, uses a
smaller header, scrollable content and a separate language footer. Keyboard focus
scrolls actions into view; wheel scrolling is supported. The minimum width accounts
for actual button text/font size at HiDPI. Dark button/profile styles match the window,
disabled text remains legible, and the empty selector explains the next step. Closing
cancels the polling timer.

Windows now uses explicit AutoSize rows, bounded wrapping labels, a scrolling viewport
and a separate footer. Default client area is 480×620; minimum 360×420 scales with DPI.
PerMonitorV2 and resize/DPI recalculation are enabled. The device-code dialog uses a
responsive table, multiline code and a persistent copy button. Activation behavior and
primary actions remain the same.

Linux display tests passed 18 RU/EN × size × 100/150/200% font-scale combinations,
including long errors, horizontal bounds, full button widths and focused action
visibility. At high scale, the physical minimum width may exceed a requested 360px to
fit the enlarged text. Run `xvfb-run -a python3 clients/desktop/layout_check.py`.

![Linux 480×620 RU error state](images/linux-layout.png)

The Windows .NET 10 cross-build passed with no warnings/errors. `/layout-test` covers
144 language/state/size/programmatic-scale combinations without broker calls and is
wired into Windows CI. **The WinForms runtime test was not run on this Linux host.**
It also does not replace manual Windows checks at real 100/150/200% display scaling,
moving between monitors, and opening the code dialog before installer release.
