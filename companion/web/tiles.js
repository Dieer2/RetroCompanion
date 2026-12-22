// Maps drawn with the game's own squares, read from the player's ROM. A sheet is what nes.blocks() makes:
// {chars, rows, palette}, 16 pixel rows with one 16 x 16 square for every character of chars, side by side.
"use strict";
const ART_Z = 8;                  // below this many pixels a square a map is drawn in plain colours

function tileSheet(d) {
  if (!d || !d.chars) return null;
  const n = d.chars.length, one = document.createElement("canvas");
  one.width = 16 * n; one.height = 16;
  const g = one.getContext("2d"), img = g.createImageData(16 * n, 16), rgb = {};
  for (const [ch, col] of Object.entries(d.palette)) rgb[ch] = [1, 3, 5].map(i => parseInt(col.slice(i, i + 2), 16));
  for (let y = 0; y < 16; y++) for (let x = 0; x < 16 * n; x++) {
    const v = rgb[d.rows[y][x]], o = (y * 16 * n + x) * 4;
    img.data[o] = v[0]; img.data[o + 1] = v[1]; img.data[o + 2] = v[2]; img.data[o + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const at = {}, sizes = {};
  [...d.chars].forEach((c, i) => { at[c] = i; });
  return {
    has: c => c in at,
    // the squares at z pixels: larger ones first grow in whole steps, so that their pixels stay even and sharp
    sized(z) {
      if (sizes[z]) return sizes[z];
      const up = z > 16 && z % 16 ? Math.ceil(z / 16) * 16 : 16, c = document.createElement("canvas");
      c.width = z * n; c.height = z;
      const t = document.createElement("canvas"), tg = t.getContext("2d"), cg = c.getContext("2d");
      t.width = t.height = up;
      tg.imageSmoothingEnabled = false;
      cg.imageSmoothingEnabled = z % 16 !== 0; cg.imageSmoothingQuality = "high";
      for (let i = 0; i < n; i++) { tg.drawImage(one, i * 16, 0, 16, 16, 0, 0, up, up); cg.drawImage(t, 0, 0, up, up, i * z, 0, z, z); }
      return (sizes[z] = c);
    },
    one(g2, c, px, py, z) { g2.drawImage(this.sized(z), at[c] * z, 0, z, z, px, py, z, z); },
    // the squares sx.. / sy.. of a map (rows of characters) at px, py
    area(g2, rows, sx, sy, nw, nh, px, py, z) {
      const c = this.sized(z);
      for (let y = 0; y < nh; y++) for (let x = 0; x < nw; x++) {
        const i = at[rows[sy + y][sx + x]];
        if (i !== undefined) g2.drawImage(c, i * z, 0, z, z, px + x * z, py + y * z, z, z);
      }
    },
  };
}

// A changed square: [x, y, colour] or [x, y, colour, character of the square to show]. Without a character the
// colour lies thinly over the square, so that it stays recognisable.
function tileChange(g, sheet, ch, colour, px, py, z) {
  if (sheet && ch && sheet.has(ch)) { sheet.one(g, ch, px, py, z); return; }
  g.save();
  if (sheet) g.globalAlpha = .6;
  g.fillStyle = colour; g.fillRect(px, py, z, z);
  g.restore();
}
