# PR media

Screenshots, GIFs and videos that a pull request's description shows, one
folder per PR subject: `docs/pr-media/<subject>/` (`regulus/` is the first).

- **Why in the tree.** A PR description is a page other people read, and its
  pictures should outlive the browser upload that made them. A file here is
  linked from the PR by a URL pinned to a commit, so the description keeps
  showing exactly what it showed when it was written.
- **How a PR links them.** Images and GIFs inline, as
  `https://raw.githubusercontent.com/<owner>/os8088/<commit>/docs/pr-media/<subject>/<file>`.
  GitHub shows an animated GIF inline but does not play a video from the
  tree, so a video is a poster image linking to the file's page on GitHub
  (`https://github.com/<owner>/os8088/blob/<commit>/docs/pr-media/<subject>/<file>.mp4`),
  usually beside a short GIF of its best moment.
- **What a file must be.** A video is H.264 with AAC sound in an `.mp4`, at
  most 8 MB. A GIF is a loop of a few seconds, at most 2.5 MB. Pictures are
  PNGs scaled up nearest-neighbour, so a pixel of the machine is a block of
  pixels here (by whole numbers, or to a CRT's 4:3 where the PR says so).
- **Where it came from.** Footage is recorded on an emulator. The PR says
  which one, which machine, and every staged step (a poke, a scripted pilot)
  next to the pictures it affects.
- **It is not documentation.** Nothing outside a PR description links to the
  media, and `docs/INDEX.md` lists only this README; a feature's own document
  keeps its own pictures beside it (`docs/README.md`).
