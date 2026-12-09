# LZ codecs: a handoff

Written 2026-12-09. This is a handoff for another session, not a decision
and not Regulus Run work: it came out of a Regulus size inventory, but
everything here is about the OS's compression as a whole.

The owner's question was whether a codec exists at "LZ4-ish or slightly
slower decode, with better compression". The answer was measured, and it
produced three separate findings. The first is the one to pick up.

The full proof, with every table, the format notes, the encoder and the
8086 decoders, is in [lz-codec/LZSA-PROOF.md](lz-codec/LZSA-PROOF.md) and
the files beside it. Nothing here has been merged into `kernel/lz.inc` or
`tools/os88lz.py`.

## How it was measured

- **Corpus:** everything the OS ships compressed. The 16 shipped images
  were built in a private tree with `os88lz` logging every compress call;
  a stream counts only if its exact bytes appear on a shipped image. That
  is 291 distinct streams, 4,259,636 raw bytes.
- **Parsers:** every format got an optimal parse, so the comparison is
  between formats. The tree's LZ4 parse (`lz4_compress(tight=True)`) is
  already optimal for size.
- **Speed:** MartyPC, a 5150 with GLaBIOS, cycles between the call into
  and the return from `lz_decomp_x`. Every decode was compared byte for
  byte with the host's.

## Finding 1: a token-priced LZ4 parse (take this one)

The LZ4 parse today minimises bytes. Decode time on the 8088 is mostly a
fixed cost per token (about 330 cycles, counted), so the size-optimal
parse spends time on many short tokens that save a byte or less each.
Charging each token one extra byte in the parser's cost function ("lam1")
makes fewer, longer tokens.

| | size | decode, code with E8 | kernel image | MOD data |
|---|---:|---:|---:|---:|
| LZ4 as shipped | 0 | 1.00 | 1.00 | 1.00 |
| LZ4, token priced at 1 byte | +0.1% | 0.97 | 0.89 | 0.94 |

- It is an **encoder-only** change: the format, the decoder, the package
  header and the ABI are untouched. Old kernels read the new streams.
- Corpus-wide it costs 2,783 bytes, 0 to 4 clusters a disk.
- It decodes 3 to 11% faster.
- What it touches: `tools/os88lz.py`'s LZ4 parser (a price knob; price 0
  reproduces today's output byte for byte), and whichever rows pin exact
  packed sizes or image hashes. The in-place margin walk is unchanged in
  kind but must be re-run, as it is on every build.
- `lz-codec/lzsa.py` holds the parser with the knob.

Not measured: the effect on a whole boot or a whole door. The decode
figures are per stream.

## Finding 2: LZSA1 exists in the band, and the gain is small

LZSA1 is Emmanuel Marty's byte-aligned format. Used unchanged, except that
the tree's raw tail ends the stream so the in-place guarantee holds, and
parsed with the same token price:

| | size against LZ4 | decode, code with E8 | kernel image | decoder bytes |
|---|---:|---:|---:|---:|
| LZSA1, size-optimal parse | −6.3% | 1.25 to 1.31 | 1.72 | 221 |
| LZSA1, token priced at 1 byte | −5.6% | 1.07 to 1.10 | 0.96 | 221 |
| LZSA1 plus a rep offset ("LZT") | −8.3% | not measured | | not written |

- So the earlier answer "no such codec exists" was wrong, but not by
  much: 5.6% is 6 to 20 clusters on a 360KB disk.
- Nothing within 25% of LZ4's decode time gets near LZB's ratio.
- **Cost to adopt:** LZ4 must stay, because disks already written hold
  LZ4 files. So it is add-only: about 231 resident bytes of `.cold` on
  kern_big and kern_mega, an estimated 150 to 170 on kern_small, and the
  same growth in `OS88CZ.COM`.
- **The package header is the obstacle.** All eight flag bits are taken
  (bit 3 compressed, bit 4 LZ4 or LZB), so a third whole-image format
  needs a new header field: an `os88api.inc` change through `abilock.py`
  and a `PKG_FMT` bump. `OSAPI_DECOMP`'s format byte, the CZ header and
  the parts table's `OP_T_FMT` all extend cleanly.
- The decoder arm (`lz-codec/lzsa_arms.inc`) reuses `lz.inc`'s bounds,
  64KB crossing, tail and dictionary paths. The 107KB and 116KB payloads
  cross 64KB on both sides and decode correctly.

## Finding 3: LZSA2 against LZB

| | size against LZ4 | decode, code with E8 | decoder bytes |
|---|---:|---:|---:|
| LZSA2 | −13.6% | 2.20 to 2.34 | 342 |
| LZB as shipped | −12.8% | 3.00 to 3.14 | 156 |

On the 51 packages that ship LZB today, LZSA2 is the same size (415,525
against 415,990 bytes) at 0.68 to 0.75 of LZB's decode time.

**The owner's decision, 2026-12-09: not today.** LZB cannot be removed,
because user disks already hold LZB files, so LZSA2 would be add-only in
the kernel and that is not being paid for now. The only other place for it
is inside one package that carries its own decoder (Regulus Run was the
candidate), which pays disk bytes for time. Also not today.

## Other things the measurement showed

- The E8 inverse costs 17 cycles a byte, about 30% of every code
  payload's LZ4 decode, whatever the format.
- An unbounded LZSA1 `kz_expand` for the boot blob is 82 bytes against 66
  for LZ4. It assembles; it was never run.

## Files

`docs/plans/lz-codec/`:

| file | what |
|---|---|
| `LZSA-PROOF.md` | the full report |
| `lzsa.py` | host encoders and decoders, with the token-price knob |
| `lzsa_arms.inc`, `lzx.inc`, `lzfilt.inc` | the 8086 decoder arms and the copy of `lz.inc` they were tested in |
| `kz4.inc`, `kzs1.inc`, `kzsz.asm` | the boot-blob expanders, for size |
| `bench.asm`, `mbench.py` | the MartyPC timing harness |
| `corpus.py`, `run_corpus.py`, `classes.py`, `disks.py`, `stats.py` | the corpus capture and the tables |
| `tables.txt`, `payloads.txt` | the raw results |

The corpus itself (7MB) is not committed; `corpus.py` rebuilds it.
