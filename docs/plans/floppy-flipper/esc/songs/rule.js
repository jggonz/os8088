/* WHILE A SONG IS CHOSEN THE VIEW STANDS HIGHER: the music box, its three lamps, and the top of the lower display with the song's
 * name on it. A TRIAL, laid over the page's game (../../web/tables/escapement/table.js), which is not changed.
 *
 * THE RULE, one test an image: the state is ST_BOX (not a freeze in it), no clip is up, and the page is one made for this
 * (PAGES): then the view's top is the lower display's first line + 2 x `rows` - the view's lines. In every other image all is as it was.
 * `rows` is how many of the display's 24 rows of dots are seen: 12. When the hold is nearly over the view leaves for the ball, by
 * the test there is already (clipLine's `left`). */
(function (root) {
  "use strict";
  const PAGES = ["song1", "song2", "song3", "awake", "begun"], ST_BOX = 6, VIEW = 200;
  /* `now()` says which option is on: {rows, pages}, or rows 0 for the table as it is */
  root.SongView = function (g, now) {
    const look = g.look_, words = g.D.pages.pages, mine = {};
    const page = () => { const p = g.pageNow(); return typeof p === "string" ? p : p.page; };
    g.look_ = function () {
      const S = this.S, o = now();
      if (o.rows && S.state === ST_BOX && !this.clip() && PAGES.includes(page())) {
        const p = this.S.T.drawer[1] / 307.2 | 0, q = this.D.table.displays[1][1] + 2 * o.rows - VIEW, on = p - q, off = on < 50 ? 50 - on : on > 150 ? on - 150 : 0;
        if (S.timer > 4 * (off / 24 + 6)) return this.cam.to(q);
      }
      return look.call(this);
    };
    const draw = g.drawDots;
    for (const n of PAGES) mine[n] = words[n];
    g.drawDots = function () { const o = now(); for (const n of PAGES) words[n] = o.pages && o.pages[n] || mine[n]; draw.call(this); };
  };
})(typeof window !== "undefined" ? window : globalThis);
