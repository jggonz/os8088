/* Floppy Flipper: the HELP SCREENS in the browser build (sim/HELP.md is the format, for the engine).
 *
 * H opens them from a game or from attract and the game stands still; the flipper keys or the
 * arrow keys turn the page; H or Esc closes them and the game goes on from where it stood.
 *
 * A page is drawn from the same BYTES the engine gets (DATA.help.chunk, sim/ffhelp.py
 * compile_chunk): this file is a reader of that chunk and nothing else, so a page that looks
 * right here is a chunk that says enough. A PICT is copied out of the table's plate as the
 * page holds it - with the flippers and the moon where they stand, and no ball; the lamps a
 * page lists are lit by the palette, as on the VGA. The 8 x 8 letters are DATA.help.font
 * (fonts/tallx.f8, the repository's own face: the machine draws with its ROM's set).
 *
 * Loaded BEFORE ffui.js in the page's one script; ffui.js calls FFHelp at marked places.
 * A Game is `g`; its help state is g.help (null when shut): {page}.
 */
(function (root) {
  "use strict";
  var H = {};
  var COLS = 40, ROWS = 24, Y0 = 4;            // the grid on the VGA: 24 rows of 8 lines, centred in 200
  var DAC0 = 240;                              // the four colours: ground, text, accent, mark
  var GROUND = 0, TEXT = 1, MARK = 3, CHIP = 4;
  var PICT = 1, BOX = 2, TAG = 3, WORDS = 4;

  function bytes(s) {
    if (typeof atob === "function") {
      var bin = atob(s), n = bin.length, out = new Uint8Array(n), i;
      for (i = 0; i < n; i++) out[i] = bin.charCodeAt(i);
      return out;
    }
    return new Uint8Array(Buffer.from(s, "base64"));
  }

  /* THE CHUNK (HELP.md, "The bytes") */
  H.parse = function (b64) {
    var b = bytes(b64), n = b[1], ng = b[2], i, o, k, d, pages = [], items, lit;
    function word(p) { return b[p] | (b[p + 1] << 8); }
    function str(p) { var s = []; while (b[p]) s.push(b[p++]); return [s, p + 1]; }
    if (b[0] !== 1) throw new Error("help chunk version " + b[0]);
    d = {colours: [], glyphs: b.subarray(18 + 2 * n, 18 + 2 * n + 8 * ng), foot: str(word(16))[0], pages: pages};
    for (i = 0; i < 4; i++) d.colours.push([b[4 + 3 * i], b[5 + 3 * i], b[6 + 3 * i]]);
    for (i = 0; i < n; i++) {
      o = word(18 + 2 * i);
      lit = [];
      for (k = 0; k < b[o]; k++) lit.push(b[o + 1 + k]);
      o += 1 + b[o];
      items = [];
      while (b[o]) {
        k = b[o];
        if (k === PICT) { items.push({k: k, col: b[o + 1], row: b[o + 2], x: b[o + 3] * 8, y: word(o + 4), w: b[o + 6], h: b[o + 7]}); o += 8; }
        else if (k === BOX) { items.push({k: k, x0: b[o + 1] * 4, y0: word(o + 2), x1: b[o + 4] * 4, y1: word(o + 5)}); o += 7; }
        else if (k === TAG) { items.push({k: k, x: b[o + 1] * 8, y: word(o + 2), ch: b[o + 4]}); o += 5; }
        else if (k === WORDS) { d.s = str(o + 3); items.push({k: k, col: b[o + 1], row: b[o + 2], s: d.s[0]}); o = d.s[1]; }
        else throw new Error("help item " + k + " at " + o);
      }
      pages.push({lit: lit, items: items});
    }
    return d;
  };

  function data(g) {
    var D = g.DATA.help;
    if (!D._d) { D._d = H.parse(D.chunk); D._font = bytes(D.font); }
    return D;
  }

  H.pages = function (g) { return data(g)._d.pages.length; };

  /* OPEN, SHUT, TURN. Nothing of the game is touched: ffui.js takes no step and moves no camera
   * while g.help stands (FFAttract.frame answers for it), and attract's own clock waits too. */
  H.open = function (g) {
    data(g);
    g.help = {page: g.helpPage || 0};
  };
  H.close = function (g) {
    if (g.help) g.helpPage = g.help.page;          // it opens again at the page it was shut on
    g.help = null;
  };
  H.toggle = function (g) { if (g.help) H.close(g); else H.open(g); };
  H.turn = function (g, by) {
    var n = H.pages(g);
    g.help.page = (g.help.page + by + n) % n;      // past the last page is the first
  };

  /* the lamps a page asks to see lit (ffui.js lampStates) */
  H.lamps = function (g) {
    var lit = [], i, p = data(g)._d.pages[g.help.page];
    for (i = 0; i < g.DATA.lamps.length; i++) lit.push(0);
    for (i = 0; i < p.lit.length; i++) lit[p.lit[i]] = 1;
    return lit;
  };

  H.objective = function (g) {
    return {hud: "HELP " + (g.help.page + 1) + " OF " + H.pages(g) + ": " + (g.DATA.help.titles[g.help.page] || "") +
                 " - LEFT AND RIGHT (OR THE FLIPPER KEYS) TURN THE PAGE, H OR ESC GOES BACK",
            big: ["HELP", ""], small: ["HELP", ""], lamps: []};
  };

  // ------------------------------------------------------------------ drawing --
  /* one character, opaque: its glyph in colour `fg` on `bg`, top left at screen (x, y) */
  function cell(g, D, x, y, code, fg, bg) {
    var f = g.frame, rows = code >= 128 ? D._d.glyphs : D._font, o = (code >= 128 ? code - 128 : code - 32) * 8, r, c, v, p;
    if (o < 0 || o + 8 > rows.length) o = 0;
    for (r = 0; r < 8; r++) {
      if (y + r < 0 || y + r >= 200) continue;
      v = rows[o + r];
      p = (y + r) * 320 + x;
      for (c = 0; c < 8; c++) if (x + c >= 0 && x + c < 320) f[p + c] = DAC0 + ((v & (128 >> c)) ? fg : bg);
    }
  }

  function words(g, D, col, row, s) {
    var role = TEXT, x = col, y = row, i, c;
    for (i = 0; i < s.length; i++) {
      c = s[i];
      if (c === 10) { x = col; y += 1; }
      else if (c < 8) role = c;
      else {
        if (c !== 32) {
          if (role === CHIP) cell(g, D, x * 8, Y0 + y * 8, c, GROUND, MARK);
          else cell(g, D, x * 8, Y0 + y * 8, c, role, GROUND);
        }
        x += 1;
      }
    }
  }

  /* a sprite of the page's (255 is clear) at world (wx, wy), inside the picture `it` alone */
  function sprite(g, s, wx, wy, it, ox, oy) {
    var f = g.frame, i, j, v, x, y;
    for (j = 0; j < s.h; j++) {
      y = wy + j;
      if (y < it.y || y >= it.y + it.h) continue;
      for (i = 0; i < s.w; i++) {
        x = wx + i;
        v = s.px[j * s.w + i];
        if (v !== 255 && x >= it.x && x < it.x + it.w * 8) f[(oy + y) * 320 + ox + x] = v;
      }
    }
  }

  function lineOf(y) { return Math.floor(((y >> 2) * 54613) / 65536) >> 6; }

  /* THE PAGE, into g.frame and g.pal32 (ffui.js render calls this in place of its own) */
  H.render = function (g) {
    var D = data(g), d = D._d, p = d.pages[g.help.page], f = g.frame, S = g.sim, T = g.table;
    var i, k, it, y, ox = 0, oy = 0, x, c, poses, F, s, mp, num;
    for (i = 0; i < f.length; i++) f[i] = DAC0 + GROUND;
    for (k = 0; k < p.items.length; k++) {
      it = p.items[k];
      if (it.k === PICT) {
        ox = it.col * 8 - it.x; oy = Y0 + it.row * 8 - it.y;       // screen = world + this
        for (y = 0; y < it.h; y++) {
          f.set(g.plate.subarray((it.y + y) * 320 + it.x, (it.y + y) * 320 + it.x + it.w * 8), (oy + it.y + y) * 320 + it.col * 8);
        }
        mp = T.moon.pos[S.moon];                                   // the moon and the flippers, where they stand
        sprite(g, g.moonSprite, (mp[0] >> 8) + g.moonSprite.dx, lineOf(mp[1]) + g.moonSprite.dy, it, ox, oy);
        for (i = 0; i < 3; i++) {
          poses = g.flips[i]; F = S.FL[i];
          s = poses[Math.round(S.fp[i] * (poses.length - 1) / F.swing)];
          sprite(g, s, (F.px >> 8) + s.dx, lineOf(F.py) + s.dy, it, ox, oy);
        }
      } else if (it.k === BOX) {                                   // the mark's colour outside, the ground's inside it
        for (c = 0; c < 2; c++) {
          for (x = it.x0 + c; x < it.x1 - c; x++) {
            f[(oy + it.y0 + c) * 320 + ox + x] = DAC0 + (c ? GROUND : MARK);
            f[(oy + it.y1 - 1 - c) * 320 + ox + x] = DAC0 + (c ? GROUND : MARK);
          }
          for (y = it.y0 + c; y < it.y1 - c; y++) {
            f[(oy + y) * 320 + ox + it.x0 + c] = DAC0 + (c ? GROUND : MARK);
            f[(oy + y) * 320 + ox + it.x1 - 1 - c] = DAC0 + (c ? GROUND : MARK);
          }
        }
      } else if (it.k === TAG) {
        cell(g, D, ox + it.x, oy + it.y, it.ch, GROUND, MARK);
      } else {
        words(g, D, it.col, it.row, it.s);
      }
    }
    words(g, D, 0, ROWS - 1, [2].concat(d.foot));                  // the foot line, in the accent's colour
    num = (g.help.page + 1 < 10 ? " " : "") + (g.help.page + 1) + "/" + d.pages.length;
    s = [2];
    for (i = 0; i < num.length; i++) s.push(num.charCodeAt(i));
    words(g, D, 35, ROWS - 1, s);
    // the palette: the table's own, the page's lamps lit, the cycles turning, and the four colours
    g.buildPalette();
    for (i = 0; i < 4; i++) {
      c = d.colours[i];
      g.pal[(DAC0 + i) * 3] = c[0] * 4 + (c[0] >> 4); g.pal[(DAC0 + i) * 3 + 1] = c[1] * 4 + (c[1] >> 4); g.pal[(DAC0 + i) * 3 + 2] = c[2] * 4 + (c[2] >> 4);
      g.pal32[DAC0 + i] = (255 << 24) | (g.pal[(DAC0 + i) * 3 + 2] << 16) | (g.pal[(DAC0 + i) * 3 + 1] << 8) | g.pal[(DAC0 + i) * 3];
    }
  };

  // ------------------------------------------------------------------ keys --
  /* While help is open every key is help's: left and right (or a flipper key) turn the page, H
   * or Esc shuts it, nothing else does anything - and nothing reaches the game. A key's RELEASE
   * is let through, so a flipper held when help opened and let go under it is not left up. */
  var BACK = {ArrowLeft: 1, KeyZ: 1, ShiftLeft: 1};
  var ON = {ArrowRight: 1, Slash: 1, KeyM: 1, ShiftRight: 1};
  H.key = function (g, code, down, repeat) {
    if (!g.help) return false;
    if (!down) return false;
    if (repeat) return true;
    if (code === "Escape" || code === "KeyH") H.close(g);
    else if (BACK[code]) H.turn(g, -1);
    else if (ON[code]) H.turn(g, 1);
    return true;
  };
  /* the on-screen buttons: the flippers' turn the page, the plunger's shuts help */
  H.pad = function (g, bit) {
    if (!g.help) return false;
    if (bit === 1) H.turn(g, -1); else if (bit === 2) H.turn(g, 1); else H.close(g);
    return true;
  };

  root.FFHelp = H;
})(typeof module !== "undefined" && module.exports ? module.exports : this);
