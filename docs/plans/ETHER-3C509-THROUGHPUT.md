# ETHER-3C509-THROUGHPUT: why an upload to the 3c509B runs at 30 KB/s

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

- [ ] **T1. Measure**: the field run above, analysed with
  `os88tcptrace.py`.
- [ ] **T2. Fix what it shows**: candidates, in order of cost - the
  announced segment size fitted to the ring; the window update sent sooner
  (on the 1176 crossing rather than half); the drain cadence; a receive ISR
  that moves frames off the card into host memory (lifts the 4K cap the
  card's 6KB FIFO sets, but departs from SPEC.md 72.2.1's "polls and hooks
  nothing" and needs the owner's decision).
