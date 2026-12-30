# Changelog

Notable changes per release. Versions follow [semantic versioning](https://semver.org):
the major number changes when an existing installation needs manual work to keep
running.

## 1.8.3 — 2026-12-30

### Fixed

- **A stalled volume no longer takes the dashboard down with it.** History was
  written and read on the event loop, so when an NFS server stopped answering
  for a few minutes everything else stopped too — `/login` included, which is
  what the liveness probe asks for, and Kubernetes killed a healthy process
  with exit code 137. The store now has a thread of its own. Samples taken
  during a stall wait in memory, up to a limit, and are filed under the minutes
  they belong to once the volume is back; a chart asked for meanwhile is refused
  after ten seconds and the page keeps the one it has.

### Changed

- The chart's probes allow five seconds for an answer rather than the
  Kubernetes default of one.

## 1.8.2 — 2026-09-01

### Fixed

- **Two high and ten medium advisories against the image, all of them somebody
  else's code.** Eight were OpenSSL — `libcrypto3` and `libssl3` at 3.5.7-r0,
  fixed in 3.5.8-r0 — and closed by nothing more than a rebuild: the base is
  pinned to an Alpine minor, not to a patch level, precisely so a rebuild picks
  these up. The other four were `pip`, which the runtime image had no use for.
  Dependencies are installed in the build stage and arrive as `/deps` on
  `PYTHONPATH`, so pip is now deleted from the final image: four advisories
  gone, and one fewer way to pull code into a container that should not be
  fetching any. Scanned before and after with Trivy — 2 high and 10 medium
  become none.

## 1.8.0 — 2026-08-29

### Added

- **History that outlives the container.** Rates used to live in memory and die
  with the process; a quarter of an hour was as far back as anything looked.
  They now go to a SQLite file beside `settings.json`, and a new **History**
  section draws them over any period from five minutes to a month — throughput
  per interface, the firewall's own readings, the disk, and one device at a
  time. `HISTORY_PATH` says where the file lives; the Helm chart's volume grew
  from 64 MB to 128 MB, which a month on a busy network fills to under 15.

  Samples are folded into fixed buckets as they arrive and written when a bucket
  closes, so nothing is stored at the rate it was polled. Two shelves: one point
  a minute kept a week, one an hour kept five weeks, and per device two days of
  minutes beside the same five weeks of hours. Which one answers is decided by
  what it actually holds for the window asked about, so a store running ten
  minutes still draws a month-long view from the points it has. Every point
  carries the average over its bucket and the peak within it — an hour of
  averages hides the burst that made the hour interesting, so the line draws the
  average and the tooltip names the peak.

  The store is a convenience and behaves like one. With nowhere writable it
  switches itself off, the section leaves the menu, and the dashboard goes on:
  a read-only volume is not an error. A file that cannot be opened is moved
  aside as `.broken` and a fresh one started. Three failed writes — or three
  failed reads, counted separately, because a commit every two seconds would
  otherwise keep clearing the count on a file that had gone bad for reading —
  retire the store rather than let a database error reach a screen that was
  asking about a firewall.

- **A searchable device picker.** Five weeks of history on a real firewall is
  not a list of your devices: one held 466 addresses for 19 live hosts, the rest
  being the far ends of connections that passed through once. The picker now has
  a filter that matches names and addresses, and lists peers first, then what is
  on the network now, then everything else. Bare addresses sort by their octets
  as numbers, so 10.244.2.221 no longer lands between 1.1.1.1 and 100.4.56.134.

### Changed

- **Every chart in the section shares one axis and one period.** Each used to
  stretch its own data across the full width, so a device with twenty minutes of
  history filled the same space as a day of throughput and only the labels said
  otherwise. The axis is now the period chosen, the line runs edge to edge, and
  where there is no history there is blank space — which is the honest answer.

- **The disk gets an axis fitted to its own range.** Filling up is measured in
  per cent a month; on a nought-to-twenty scale a month of it rose three pixels.
  It now rises fifty.

- **A seven-day view costs 239 KB instead of 1199.** The store folds an answer
  to at most a thousand points per series — a chart is about that wide in pixels
  and was discarding nine in ten of them after they crossed the network.

### Fixed

- **Changing the period while the page was loading left two charts on the old
  one.** The fetches read the period each in turn, and one round could straddle
  a change; the newer request was then dropped rather than superseding it, so
  the mix stayed on screen for up to a minute. A round now fixes its period at
  the start, and a period chosen mid-flight gets a round of its own.

- **The first minute of a new install showed four blank cards.** A line needs
  two points and the note that says so was hidden as soon as one existed.

## 1.7.3 — 2026-08-19

### Fixed

- **The CPU tile showed the same figure every time.** The reading comes from a
  Server-Sent Events stream, and Statedash took its first event. That event is
  not a reading of now: it came back identical on every connection — 9, across
  five connections spanning a minute — because it is the average since boot. The
  first event is now discarded and the three that follow are averaged. Those are
  one-second samples and jump about, 0 to 43 on an otherwise idle firewall, so
  averaging three halves the scatter; a fourth barely improves on it.

  The other six readings were checked against the raw API at the same time and
  agree with it: memory against `used`/`total`, network buffers against
  `cluster-total`/`cluster-max`, pf states against `current`/`limit`, and disk
  picks the fullest filesystem. Swap and temperature are absent on that machine
  and correctly show nothing rather than zero.

## 1.7.2 — 2026-08-19

### Fixed

- **Total Rx and Total Tx were the current rate, not a total.** OPNsense reports
  `cumulative_bytes_in`/`_out` per host, and the name promises a lifetime
  counter; the value is the bytes of its own two-second sampling window. Checked
  against a real firewall, the ratio to `rate_bits_in` was exactly 2.0 for every
  host in every sample, and the figure fell whenever traffic did — one host read
  0.50 MB, then 0.38 MB a few seconds later. Statedash took it for a running
  total and overwrote its own figure with it on every poll, so the columns rose
  and fell with the rate.

  The totals are now accumulated here, by integrating each host's rate over the
  time that actually passed between polls, which does not depend on our interval
  matching the firewall's window. They count from when this process first saw
  the host, which is what the column can honestly claim, and a gap longer than
  three poll intervals is skipped rather than filled with the last known rate.
  WireGuard peers are unaffected: their totals come from WireGuard's own
  counters, which are genuine.

- **The mock reported an accumulating counter**, which is friendlier than the
  real API and wrong. It now returns the rate over a two-second window, as a
  firewall does — which is what made this reproducible locally at all.

## 1.7.1 — 2026-08-19

### Fixed

- **Things the code had hidden stayed on screen.** The browser gives the `hidden`
  attribute a display of `none`, and any rule setting a display of its own beats
  it, so a class with `display: flex` turned the attribute into a no-op. The
  "mock data" badge showed against a real firewall, the Blocked entry stayed in
  the menu without the privilege that section needs, and three rows on the
  settings page appeared regardless of whether they applied. One rule now makes
  the attribute win wherever it is used, rather than a patch per element — this
  was the third instance found.

## 1.7.0 — 2026-08-18

### Added

- **How the firewall itself is doing**, as a row of tiles above the traffic
  chart: CPU, memory, swap, temperature, network buffers, pf states and the
  fullest filesystem — so a busy firewall can be told apart from a busy network
  without opening a second tab. Each bar's colour walks from green to red as its
  figure rises, and a reading outside the ordinary range says so in words too,
  since colour alone is no use to every reader. The row hides behind a button,
  like the chart.

  It needs the **Lobby: Dashboard** privilege, the one endpoint group Statedash
  had not asked for; without it the row is absent rather than empty. Tiles the
  hardware cannot report are left out as well — a machine with no swap
  configured, or without temperature sensors, shows neither instead of showing
  zero. The CPU figure covers the whole machine rather than each core: that is
  all the endpoint offers. Readings match what OPNsense shows on its own
  dashboard, network buffers included.

### Changed

- **The "mock data" badge** is a tinted chip with a flask rather than a solid
  orange pill, and it lines up with the controls beside it instead of sitting a
  few pixels short.
- Screenshots reshot for hosts and connections, both languages and themes, since
  the tiles changed what that page looks like.

## 1.6.2 — 2026-08-16

### Fixed

- **The marker on a chart sat away from the pointer.** The sample under the
  cursor was picked by counting along the array, which assumes the samples are
  evenly spaced in time, while the marker is drawn at the sample's actual
  timestamp. They are not always evenly spaced: a poll that fails or an
  interface missing from the API answer leaves a gap, and a host's own history
  stops while it is idle. Where samples bunch up the two disagreed by a third of
  the chart's width. The sample is now found on the time axis, the same scale
  the line is drawn with.

## 1.6.1 — 2026-08-16

### Fixed

- **Rows jumped to their new places instead of travelling.** The reordering
  animation added in 1.5.0 set up every step correctly and then never ran: the
  rows were moved back to where they had been and released within the same
  frame, so the browser recomputed style once, saw the value it had started
  with, and had nothing to interpolate. It appeared to work only when unrelated
  code happened to force a layout in between, which is why it fired every half
  minute or so rather than on every reorder. The old positions are now committed
  before being released.

## 1.6.0 — 2026-08-15

### Added

- **A demonstration mode**, `DEMO=1` (`demo: true` in the chart). Everything is
  visible and nothing on the server can be changed. It exists because an
  instance with no password set accepts one from anybody — that is how an owner
  sets the first one, and on a public instance it means the first visitor can
  lock out everyone else. Settings kept in the browser — theme, language, units,
  column layout — stay usable, since trying them is half the point.
- **`MOCK_HOSTS`** sizes the invented network in mock mode. The fixed set of a
  dozen devices stays the default; a demonstration wants a crowd, because paging
  and the spread on the chart only show up once there is one.
- **The mock serves a firewall log**, so the Blocked section works without a
  firewall. Attempts arrive from outside as a lone SYN, late packets carry other
  flags, and the rest is broadcast chatter — the same fields the classifier
  reads, rather than a label saying which is which.

### Fixed

- **The mock's traffic no longer climbs to the ceiling.** The random walk was
  multiplicative with occasional bursts and nothing to bring it back, so after a
  few minutes every host sat pinned at the maximum and the totals read in
  gigabits. Rates are now pulled towards each host's own base.

### Documentation

- Screenshots reshot for hosts and connections, and added for Blocked, which had
  been described since 1.3.0 without a picture. Both languages, both themes.

## 1.5.0 — 2026-08-15

### Added

- **Long lists are paged.** The hosts, connections and blocked tables keep fifty
  rows in the page at a time (a hundred for connections) instead of everything
  at once. Filtering and sorting still run across the whole list, so the pages
  hold what you asked for and not merely what happened to arrive.
- **Rows slide to their new places instead of jumping.** A table that resorts
  itself every couple of seconds used to flicker; now a row that changes
  position travels there, and one that has just appeared fades in. Honours
  `prefers-reduced-motion`.

### Changed

- **The sparkline is sent only for the rows on screen.** It is four fifths of
  what a host weighs, and only a visible row can show one. On a network of five
  hundred hosts a poll drops from about 1.1 MB to 310 kB, every two seconds.
  `GET /api/hosts` without the new `spark` parameter still returns every line,
  so anything reading the API directly is unaffected.
- **Peak rates are computed by the backend** and sent as two numbers. They used
  to be derived on the client from the sparkline, which would have limited
  sorting by them to the hosts whose line had been sent.

### Fixed

- The sparkline column is measured once per table rather than once per row.
  Measuring forces the browser to recompute layout, and doing it between writes
  was by a wide margin the most expensive thing on the page: drawing five
  hundred rows fell from 1.6 s to 0.1 s, and the fifty of a page from 28 ms
  to 17 ms.

## 1.4.0 — 2026-08-13

### Changed

- **The rate columns on Hosts name their unit.** Receive, Transmit and both peak
  columns now read "Receive kbit/s" rather than "Receive", so a figure is no
  longer a bare number whose meaning lives in a dropdown elsewhere on the page.
  The unit sits in the header rather than beside every figure: repeated in the
  cells it breaks the right alignment those columns exist for, since the numbers
  then end at different places depending on the label. It follows both the
  Speed selector and the interface language.

## 1.3.0 — 2026-08-10

### Added

- **A Blocked section**, showing what the firewall turned away. It reads the
  firewall log rather than the state table, since a blocked packet never creates
  a state, and folds identical events into groups — a default deny rule writes a
  line for every stray packet, and a raw list scrolls faster than it reads.
- Blocks are split into three kinds, derived from the record itself rather than
  from the name of the rule that caught them: **connection attempts** that were
  refused, **late packets** whose connection state had already expired, and
  **broadcast noise** from neighbouring segments, which is folded away by
  default.
- The section needs the **Diagnostics: Logs: Firewall: Live View** privilege and
  appears only when it is granted. Without it there is no error and no empty
  page — the entry simply is not in the menu.
- Columns in the new table can be resized and the widths are remembered, using
  the same mechanism the other tables share.

## 1.2.0 — 2026-08-08

### Added

- **Each line on the throughput chart has its own colour.** Colour used to mark
  the direction and the dash the interface, so two lines shared a hue. Every
  series now takes its own slot from the categorical palette, assigned in fixed
  order so a line keeps its colour as others are filtered out. The dash stays as
  a second cue and to group the pair belonging to one interface.
- **The legend filters the chart.** Clicking an entry shows only that line,
  clicking another adds it, and clearing the last selection brings them all
  back — so one, two, three or all of them can be shown. Picks are keyed by
  interface and direction, so they survive a redraw.
- Tooltip rows are ordered by the value under the cursor, busiest first, which
  matches how the lines sit on screen at that point.

### Fixed

- **The WireGuard line read a flat zero.** Traffic top reports nothing on a wg
  interface, so the per-interface series has to be fed from the peer data the
  poller already collects — which the 1.1.0 split did not do.

## 1.1.0 — 2026-08-08

### Changed

- **The throughput chart is split per interface.** It used to sum per-host rates
  across every watched interface into one pair of lines, which hid a host
  reachable on two of them being counted in both — a WireGuard client talking to
  a LAN machine counted twice. There is now a line per interface per direction:
  colour marks the direction, dash marks the interface. With a single interface
  nothing changes.
- The rates behind it are accumulated from the raw records before hosts are
  merged, so each interface is counted once.

### Added

- A note by the chart title explaining what the numbers are: the sum of host
  rates on the watched interfaces, not WAN throughput. It also covers the part
  no split can fix — traffic between two local hosts lands in both the download
  and the upload line, being the same bytes counted from each end. The same
  explanation is in both READMEs.

## 1.0.2 — 2026-08-08

### Fixed

- **Unticking every interface no longer leaves the picker showing something
  untrue.** With no boxes ticked the empty value was never sent, so the poller
  carried on with the previous set while the interface claimed nothing was being
  watched — and traffic kept arriving from interfaces it said it was ignoring.
  Watching nothing has no use, so the last box now refuses to be unticked and
  says why.

## 1.0.1 — 2026-08-08

### Fixed

- **The interface picker in the top bar now takes effect.** It saved the setting
  correctly all along, but the result was invisible for three separate reasons:
  a host already listed kept its entry until it went idle ten minutes later;
  WireGuard peers are added from the peer list rather than from traffic top and
  that path ignored the watch list entirely, so unticking WireGuard could never
  remove them; and in demo mode the generator returned the same hosts under
  every interface, which made the picker purely decorative. Unticking an
  interface now drops its hosts on the next poll.

## 1.0.0 — 2026-08-08

First public release.

### Sections

- **Active hosts** — per-host download and upload rates on the watched
  interfaces, with a throughput chart, connection counts, MAC, vendor, address
  type, uptime and idle time. Columns can be reordered, resized and hidden.
- **Host details** — every connection of one host with the firewall rule that
  passed it, protocol, service, both countries, gateway, state and age.
  Connections can be dropped from the interface.
- **Rules** — a map of how traffic actually flows: source network → port
  forward → rule → outbound NAT → destination. Subnets belonging to OPNsense
  are grouped automatically, WAN networks separately, and new subnets join on
  their own.
- **VPN · WireGuard** — peers with handshake age, endpoint, allowed IPs, live
  rates and per-peer history.
- **Settings** — polling intervals, interfaces, units, theme, language, time
  format and the listen address, all applied without a restart.

### Details worth knowing

- Nothing is installed on the firewall: the app polls the OPNsense REST API and
  runs in Docker on any machine that can reach it.
- Both a Russian and an English interface, switchable at runtime and on the
  login page.
- Optional password protection; the hash and the API keys never leave the
  server.
- IPv4-to-country lookups work offline — the database is built into the image.
- The container runs as an unprivileged user (uid 1000). Where the host account
  has a different id, set `PUID`/`PGID` in `.env`.
- Published for `linux/amd64` and `linux/arm64` as
  `ghcr.io/gera-corp-org/statedash`.

### Known limitations

Only permitted traffic is visible, since it comes from the pf state table — a
blocked packet never creates a state. Rate history lives in memory and is lost
when the container restarts. Both, and what may be done about them, are in
[ROADMAP.md](ROADMAP.md).
