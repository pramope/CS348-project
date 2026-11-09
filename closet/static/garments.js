/* ============================================================
   garments.js — draws a cartoon "sticker" for each clothing item.
   The shape comes from the item's category + keywords in its name,
   the fill colour comes from the Colors table (hex).
   If an item has an image_url, that photo is shown instead.
   ============================================================ */

const INK = "#2a0a24";

// ---- pick a silhouette from category + name ----
function garmentShape(category, name) {
  const c = (category || "").toLowerCase();
  const n = (name || "").toLowerCase();
  const has = (...words) => words.some(w => n.includes(w));

  if (c.includes("shoe")) {
    if (has("boot")) return "boots";
    if (has("heel", "pump", "stiletto")) return "heels";
    return "sneakers";
  }
  if (c.includes("bottom")) {
    if (has("skirt")) return "skirt";
    if (has("short")) return "shorts";
    return "pants";
  }
  if (c.includes("outer")) {
    if (has("coat", "trench", "puffer")) return "coat";
    return "jacket";
  }
  if (c.includes("access")) {
    if (has("beanie", "hat", "cap")) return "beanie";
    if (has("watch", "bracelet")) return "watch";
    if (has("glasses", "sunglass", "shades")) return "shades";
    return "bag";
  }
  if (c.includes("dress")) return "dress";
  // tops (default)
  if (has("tee", "t-shirt", "tank", "cami", "crop")) return "tee";
  return "longsleeve";
}

// ---- helpers ----
function shade(hex, amt) {             // amt < 0 darkens, > 0 lightens
  let h = (hex || "#cccccc").replace("#", "");
  if (h.length === 3) h = h.split("").map(x => x + x).join("");
  const num = parseInt(h, 16);
  let r = (num >> 16) + amt, g = ((num >> 8) & 255) + amt, b = (num & 255) + amt;
  r = Math.max(0, Math.min(255, r)); g = Math.max(0, Math.min(255, g)); b = Math.max(0, Math.min(255, b));
  return "#" + ((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1);
}
let _uid = 0;

// ---- the drawings (viewBox 0 0 200 200) ----
const SHAPES = {
  tee: (f, d) => `
    <path d="M62 34 L84 24 Q100 38 116 24 L138 34 L176 62 L156 88 L140 76 L140 178 L60 178 L60 76 L44 88 L24 62 Z" fill="${f}"/>
    <path d="M84 24 Q100 44 116 24" fill="none" stroke="${d}" stroke-width="4"/>`,

  longsleeve: (f, d) => `
    <path d="M62 30 L84 22 Q100 36 116 22 L138 30 L162 52 L184 162 L162 168 L142 84 L142 180 L58 180 L58 84 L38 168 L16 162 L38 52 Z" fill="${f}"/>
    <path d="M84 22 Q100 42 116 22" fill="none" stroke="${d}" stroke-width="4"/>
    <path d="M58 170 L142 170" stroke="${d}" stroke-width="5"/>`,

  jacket: (f, d) => `
    <path d="M60 28 L86 20 L100 40 L114 20 L140 28 L164 52 L186 164 L164 170 L144 86 L144 182 L56 182 L56 86 L36 170 L14 164 L36 52 Z" fill="${f}"/>
    <path d="M100 40 L100 182" stroke="${d}" stroke-width="4"/>
    <rect x="66" y="120" width="24" height="20" rx="3" fill="none" stroke="${d}" stroke-width="3"/>
    <rect x="110" y="120" width="24" height="20" rx="3" fill="none" stroke="${d}" stroke-width="3"/>
    <path d="M86 20 L100 40 L114 20" fill="none" stroke="${d}" stroke-width="4"/>`,

  coat: (f, d) => `
    <path d="M60 18 L86 12 L100 36 L114 12 L140 18 L164 44 L186 160 L164 166 L148 82 L152 194 L48 194 L52 82 L36 166 L14 160 L36 44 Z" fill="${f}"/>
    <path d="M86 12 L96 70 L100 36 L104 70 L114 12" fill="${d}" opacity=".55"/>
    <path d="M100 70 L100 194" stroke="${d}" stroke-width="3"/>
    <circle cx="92" cy="100" r="4" fill="${d}"/><circle cx="92" cy="130" r="4" fill="${d}"/>
    <circle cx="108" cy="100" r="4" fill="${d}"/><circle cx="108" cy="130" r="4" fill="${d}"/>`,

  pants: (f, d) => `
    <path d="M56 14 L144 14 L154 192 L112 192 L100 72 L88 192 L46 192 Z" fill="${f}"/>
    <rect x="56" y="14" width="88" height="14" fill="${d}" opacity=".5"/>
    <path d="M100 28 L100 60" stroke="${d}" stroke-width="3"/>
    <path d="M64 34 Q74 50 88 36 M136 34 Q126 50 112 36" fill="none" stroke="${d}" stroke-width="3"/>`,

  shorts: (f, d) => `
    <path d="M52 44 L148 44 L160 140 L110 140 L100 92 L90 140 L40 140 Z" fill="${f}"/>
    <rect x="52" y="44" width="96" height="13" fill="${d}" opacity=".5"/>`,

  skirt: (f, d) => `
    <path d="M68 40 L132 40 L166 162 Q100 176 34 162 Z" fill="${f}"/>
    <rect x="68" y="40" width="64" height="12" fill="${d}" opacity=".5"/>
    <path d="M84 56 L70 160 M100 56 L100 166 M116 56 L130 160" stroke="${d}" stroke-width="3" opacity=".6"/>`,

  dress: (f, d) => `
    <path d="M78 16 L90 16 L100 34 L110 16 L122 16 L128 70 L170 186 Q100 198 30 186 L72 70 Z" fill="${f}"/>
    <path d="M72 70 L128 70" stroke="${d}" stroke-width="5"/>`,

  sneakers: (f, d) => {
    const one = (dx, dy) => `
      <g transform="translate(${dx} ${dy})">
        <path d="M14 118 Q14 86 44 84 L74 82 Q88 66 104 84 L150 98 Q178 106 176 126 L176 132 L14 132 Z" fill="${f}"/>
        <rect x="12" y="128" width="166" height="14" rx="7" fill="#ffffff"/>
        <path d="M70 92 L88 104 M80 86 L98 98" stroke="${d}" stroke-width="4" stroke-linecap="round"/>
      </g>`;
    return one(10, -26) + one(-4, 26);
  },

  boots: (f, d) => {
    const one = (dx) => `
      <g transform="translate(${dx} 0)">
        <path d="M30 26 L72 26 L76 124 L118 134 Q136 140 134 160 L134 168 L28 168 Z" fill="${f}"/>
        <rect x="26" y="164" width="110" height="14" rx="4" fill="${d}"/>
        <path d="M30 40 L72 40" stroke="${d}" stroke-width="4"/>
      </g>`;
    return one(46) + one(-4);
  },

  heels: (f, d) => `
    <path d="M30 120 Q60 70 110 118 L170 120 Q182 122 180 134 L118 134 Q80 134 48 150 Z" fill="${f}"/>
    <path d="M40 140 L36 186" stroke="${f}" stroke-width="10" stroke-linecap="round"/>`,

  beanie: (f, d) => `
    <circle cx="100" cy="40" r="16" fill="${shade(f, 30)}"/>
    <path d="M40 140 Q40 50 100 50 Q160 50 160 140 Z" fill="${f}"/>
    <rect x="34" y="128" width="132" height="34" rx="10" fill="${shade(f, -25)}"/>
    <path d="M56 132 L56 158 M78 132 L78 158 M100 132 L100 158 M122 132 L122 158 M144 132 L144 158" stroke="${d}" stroke-width="3" opacity=".5"/>`,

  watch: (f, d) => `
    <rect x="80" y="14" width="40" height="172" rx="14" fill="${shade(f, -20)}"/>
    <circle cx="100" cy="100" r="42" fill="${f}"/>
    <circle cx="100" cy="100" r="31" fill="#ffffff"/>
    <path d="M100 100 L100 78 M100 100 L116 108" stroke="${INK}" stroke-width="4" stroke-linecap="round"/>`,

  shades: (f, d) => `
    <circle cx="62" cy="104" r="34" fill="${f}"/><circle cx="138" cy="104" r="34" fill="${f}"/>
    <path d="M96 100 Q100 92 104 100" fill="none" stroke="${INK}" stroke-width="6"/>
    <path d="M28 96 L8 82 M172 96 L192 82" stroke="${INK}" stroke-width="6" stroke-linecap="round"/>`,

  bag: (f, d) => `
    <path d="M66 74 Q66 26 100 26 Q134 26 134 74" fill="none" stroke="${shade(f, -30)}" stroke-width="10"/>
    <path d="M36 72 L164 72 L176 176 L24 176 Z" fill="${f}"/>
    <rect x="88" y="96" width="24" height="16" rx="4" fill="#ffd94d"/>`,
};

// plaid overlay for flannel / plaid items, stitching for jeans
function extras(shape, name, fillDark, clipId) {
  const n = (name || "").toLowerCase();
  if (n.includes("flannel") || n.includes("plaid")) {
    let lines = "";
    for (let i = 0; i < 200; i += 22) {
      lines += `<rect x="${i}" y="0" width="7" height="200" fill="${fillDark}" opacity=".45"/>`;
      lines += `<rect x="0" y="${i}" width="200" height="7" fill="${fillDark}" opacity=".45"/>`;
    }
    return `<g clip-path="url(#${clipId})">${lines}</g>`;
  }
  if (shape === "pants" && (n.includes("jean") || n.includes("denim"))) {
    return `<g clip-path="url(#${clipId})"><path d="M60 40 L52 190 M140 40 L148 190" stroke="#ffcc66" stroke-width="2" stroke-dasharray="5 4"/></g>`;
  }
  return "";
}

// ---- public: build the SVG (or <img>) markup for one item ----
function garmentSVG(item) {
  if (item.image_url) {
    return `<img class="garment-img" src="${item.image_url}" alt="${item.name}">`;
  }
  const shape = garmentShape(item.category, item.name);
  const fill = item.color_hex || "#cccccc";
  // detail lines: darker version of the colour, or lighter if the colour is already dark
  const rgb = parseInt(fill.replace("#", "").padEnd(6, "0").slice(0, 6), 16);
  const lum = 0.299 * (rgb >> 16) + 0.587 * ((rgb >> 8) & 255) + 0.114 * (rgb & 255);
  const dark = lum < 70 ? shade(fill, 70) : shade(fill, -55);
  const id = "g" + (++_uid);
  const body = SHAPES[shape](fill, dark);
  return `
  <svg class="garment" viewBox="0 0 200 200" role="img" aria-label="${item.name}">
    <defs>
      <clipPath id="${id}c">${body}</clipPath>
      <linearGradient id="${id}s" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fff" stop-opacity=".55"/>
        <stop offset=".45" stop-color="#fff" stop-opacity="0"/>
      </linearGradient>
    </defs>
    <g stroke="#fff" stroke-width="13" stroke-linejoin="round">${body}</g>
    <g stroke="${INK}" stroke-width="5" stroke-linejoin="round">${body}</g>
    <g>${body}</g>
    ${extras(shape, item.name, dark, id + "c")}
    <g clip-path="url(#${id}c)"><rect width="200" height="200" fill="url(#${id}s)"/></g>
  </svg>`;
}

// Render every element with data-garment='{"name":..,"category":..,"color_hex":..}'
function renderGarments(root = document) {
  root.querySelectorAll("[data-garment]").forEach(el => {
    try { el.innerHTML = garmentSVG(JSON.parse(el.dataset.garment)); } catch (e) { /* bad JSON: leave empty */ }
  });
}
document.addEventListener("DOMContentLoaded", () => renderGarments());
