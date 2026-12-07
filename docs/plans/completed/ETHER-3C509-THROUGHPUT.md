# ETHER-3C509-THROUGHPUT: why an upload to the 3c509B runs at 30 KB/s

*COMPLETED 2026-12-04: ~330 KB/s, merged to `elendilon`. Open, and
minor: an upload on the PicoMEM's NE2000 with the FTPD fix (T4 applies to
every card), and the ~2% retransmits the second capture showed (ETHDIAG's
`O` says whether the card's FIFO refused them).*

*Opened 2026-12-04 at the owner's request. Follows
[ETHER-3COM-PLAN](completed/ETHER-3COM-PLAN.md).*

## What was seen

WinSCP uploading to FTPD on the owner's 386 (kern_mega, 3C509B-TPO, a 1.6GB
IDE disk): **~30 KB/s**, `Buf 4K`. The 286 with a PicoMEM v2 (an NE2000,
`Buf 8K`) on the same driver: ~130-145 KB/s, limited by its WiFi - so the
combined driver is not the cause on its own.

## The suspect, not yet measured

30 KB/s is SPEC.md 72.13's prediction for the 4K rung, but the arithmetic
says the rung is only half of it: 145 KB/s at 8K is one window a tick, and
the same at 4K would be ~65 KB/s. 30 KB/s is about **2920 bytes every two
ticks**:

- Every in-order segment is ACKed with the ring's free space. A 4096 ring
  takes two 1460-byte segments and advertises **1176**, which a sender's
  silly-window rule (RFC 1122 4.2.3.4: less than an MSS and less than half
  the largest window seen) will not fill. So a burst is 2920 bytes, not
  4096, and the sender waits for the window update `eth_v_recv` sends when
  the drain crosses half the ring.
- Where the second tick goes is the open question: the drain cadence, the
  FTPD worker's staging and commit (SPEC.md 77), or the card.

## Instruments (this branch)

| | where | what it answers |
|---|---|---|
| `tools/os88tcptrace.py` | any machine with Python 3 | from a capture on the Windows side: bytes per burst, the windows os8088 advertised, retransmits, and every gap split into "waiting on os8088" and "waiting on the sender", in 55 ms ticks |
| `make ETHPROF=1` + NETBENCH.O88 | the 386 | SPEC.md 72.15's stage profiler; its `card` and `tx` stages now bracket `nic_rx`/`nic_tx`, so they measure a 3c509 too |
| `make ETHDIAG=1` | the 386 | the page's readout, now with `O`: the card's own receive overruns (window 6), which no counter of ours sees |
| `make ETHRMSS=1024` | the 386 | the A/B: a 1024-byte segment size announced, so a 4K ring takes four whole segments |

## The field run

1. Boot `mega-prof.img` (profiler + readout) with `megaapps.img`; open
   FTPD and NETBENCH (on A:) side by side.
2. On Windows, in an administrator prompt:
   ```
   pktmon filter remove
   pktmon filter add -i <386's IP>
   pktmon start --capture --comp nics --pkt-size 128 -f C:\cap.etl
   ```
   then press S in NETBENCH, upload a file of a few MB with WinSCP, press
   X then R in NETBENCH, and on Windows `pktmon stop` and
   `pktmon etl2pcap C:\cap.etl -o C:\cap.pcapng`.
3. Photograph NETBENCH's report and the Ethernet page; send `cap.pcapng`.
4. The same with `mega-prof-mss1024.img`.

## Stories

- [x] **T1. Measure** (2026-12-04, the owner's 386, `cap.pcapng` and two
  NETBENCH reports). The profiler build ran **72.6 KB/s** (the 30 KB/s
  before it is unexplained; it was not captured), the receiver's for 100%
  of the time between bursts, 48.5 ms median - one tick. Windows got 1176
  and 2636 windows, and FTPD drained before the ring reached half, so the
  half-crossing update never fired. `ETHRMSS=1024`: **360 KB/s**, no
  retransmits, every ACK leaving room for a whole segment. NETBENCH: the
  driver is 11% (72 KB/s run) and 28% (360 KB/s run) of ACTIVE; the
  3c509's `card` stage ~0.67 ms/KB, so the card is not the ceiling.
  `os88tcptrace.py` learned two things from the capture: pktmon snaps at
  128 bytes (lengths come from the IP header) and records Windows' Large
  Send Offload packets before the card cuts them (IP length 0; the size
  comes from the next sequence number).
- [x] **T2. The window update** (SPEC.md 72.4.4): the drain also updates
  when the last advertised window (`SKO_AWND`, new) was below min(MSS,
  half the ring) and there is room for a segment now - RFC 1122's receiver
  rule, beside the crossing. Rows: `ethernet`, `telnet`, `ftpd`,
  `ftpkeep`, `pcibig`, `pciether`, `box-ethernet-3c509` - all ok. Field:
  `mega-prof-wndfix.img` with the default MSS should now run near the
  1024 run's 360 KB/s; the PicoMEM's 8K ring may gain too.
  Field (2026-12-04): **82 KB/s** - T2 is correct but was not the cause.
  The second capture, read packet by packet: Windows sends ONE segment per
  ACK (2636 then 1176), os8088 ACKs each 3.2 ms later - but only for the
  first 5-10 ms after each tick, then nothing until the next tick. FTPD's
  worker napped a tick on any pass that found the card empty, and the next
  segment is always ~1.3 ms behind our ACK.
- [x] **T4. FTPD's STOR polls** (SPEC.md 77.55): a quiet pass during a
  STOR yields rather than naps until `FD_RXHOLD` (2) ticks pass with
  nothing moved. Rows: `ftpd`, `ftpdflick`, `ftpdfocus`, `ftpdpix`,
  `ftpkeep` - ok. **Field: ~330 KB/s** on the 386 (the owner, 2026-12-04),
  from 30 KB/s at the start - eleven times. The owner also confirmed the
  timing reading: before T4 the same build ran 30 KB/s alone and 70-80
  with NETBENCH open, an extra runnable task making the scheduler's round
  long enough for the next segment to arrive before the worker looked.
- [ ] **T3. NOT TAKEN** (T4 reached 330 KB/s against the 1024-MSS
  run's 360): only if T2 and T4 fall short: the announced segment size fitted to
  the ring (`ETHRMSS`'s A/B made a default).
