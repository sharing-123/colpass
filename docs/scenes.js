// Every scene is a pure function of u in [0, 1), so it loops and can be recorded frame by frame.
// The floor is at y = -2.6 in all of them.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FontLoader } from 'three/addons/loaders/FontLoader.js';
import { TextGeometry } from 'three/addons/geometries/TextGeometry.js';

export const FLOOR = -2.6;
const TAU = Math.PI * 2, V = (x, y, z) => new THREE.Vector3(x, y, z), C = c => new THREE.Color(c);
const clamp = x => Math.min(1, Math.max(0, x)), mix = THREE.MathUtils.lerp;
export const ease = (u, a, b) => { const x = clamp((u - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10); };
const span = (u, a, b, w = 0.05) => ease(u, a, a + w) * (1 - ease(u, b - w, b));
const hash = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
const IVORY = C(0xf6ebe2), ROSE = C(0xe39a82), WAX = C(0xa80f2c), AMBER = C(0xff7a1a), SOOT = C(0x3a2226);

// Marble is drawn once: folded value noise with sharp dark veins.
const marbleMap = (() => {
  const n = 384, c = Object.assign(document.createElement('canvas'), { width: n, height: n }), x = c.getContext('2d'), img = x.createImageData(n, n);
  const noise = (a, b, p) => { const i = Math.floor(a), j = Math.floor(b), f = a - i, g = b - j, s = f * f * (3 - 2 * f), t = g * g * (3 - 2 * g), h = (q, r) => hash(((q % p) + p) % p + (((r % p) + p) % p) * 57); return mix(mix(h(i, j), h(i + 1, j), s), mix(h(i, j + 1), h(i + 1, j + 1), s), t); };
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    let t = 0, a = 0.5; for (let o = 0, p = 4; o < 5; o++, p *= 2, a /= 2) t += a * noise(i / n * p, j / n * p, p);
    const vein = Math.abs(Math.sin((i / n + j / n) * TAU + t * 9)) ** 0.28, l = 0.66 + 0.34 * vein - 0.1 * t, k = (j * n + i) * 4;
    img.data[k] = 255 * Math.min(1, l * 1.03); img.data[k + 1] = 250 * l; img.data[k + 2] = 246 * l; img.data[k + 3] = 255;
  }
  x.putImageData(img, 0, 0);
  const m = new THREE.CanvasTexture(c); m.wrapS = m.wrapT = THREE.RepeatWrapping; m.colorSpace = THREE.SRGBColorSpace; m.anisotropy = 8; return m;
})();
export const marble = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xf2e9e2, map: marbleMap, roughness: 0.32, clearcoat: 0.7, clearcoatRoughness: 0.18, ...o });
export const metal = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xe6a088, metalness: 1, roughness: 0.24, clearcoat: 0.6, envMapIntensity: 1.9, ...o });
const wax = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: 0.34, clearcoat: 0.8, clearcoatRoughness: 0.25, sheen: 0.4, ...o });
const crystal = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xfff3ee, transmission: 1, thickness: 1.1, ior: 1.62, dispersion: 4, roughness: 0.03, clearcoat: 1, iridescence: 1, iridescenceIOR: 1.7, envMapIntensity: 3.4, emissive: 0x5a2a22, emissiveIntensity: 0.5, ...o });
const mesh = (g, m, at) => { const x = new THREE.Mesh(g, m); if (at) x.position.copy(at); x.castShadow = !m.transmission; x.receiveShadow = true; return x; };

// A brilliant cut: flat table, crown, girdle, deep pavilion.
const cutGem = r => new THREE.LatheGeometry([[0, -1.05], [0.52, -0.5], [1, 0.12], [1, 0.2], [0.8, 0.44], [0.5, 0.58], [0, 0.58]].map(([x, y]) => new THREE.Vector2(x * r, y * r)), 14).toNonIndexed();

function fluted(r, h, flutes = 16) {
  const g = new THREE.CylinderGeometry(r * 0.88, r, h, flutes * 8, 1, false), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const a = Math.atan2(p.getZ(i), p.getX(i)), d = 1 - 0.09 * Math.abs(Math.cos(a * flutes / 2)) ** 0.7; p.setX(i, p.getX(i) * d); p.setZ(i, p.getZ(i) * d); }
  g.computeVertexNormals(); return g;
}
// A column whose shaft can be scaled; the foot sits at y = 0 of the group.
export function pillar(r, h, { cap = metal(), stone = marble() } = {}) {
  const g = new THREE.Group(), shaft = mesh(fluted(r, 1), stone), base = mesh(new RoundedBoxGeometry(r * 2.7, 0.16, r * 2.7, 3, 0.03), stone, V(0, 0.08, 0));
  const foot = mesh(new THREE.TorusGeometry(r * 1.06, r * 0.14, 14, 56), cap, V(0, 0.2, 0)), neck = mesh(new THREE.TorusGeometry(r * 0.92, r * 0.11, 14, 56), cap), top = mesh(new RoundedBoxGeometry(r * 2.4, 0.13, r * 2.4, 3, 0.03), stone);
  foot.rotation.x = neck.rotation.x = Math.PI / 2; g.add(shaft, base, foot, neck, top);
  g.tall = t => { const s = Math.max(0.02, t - 0.33); shaft.scale.y = s; shaft.position.y = 0.2 + s / 2; neck.position.y = 0.2 + s; top.position.y = 0.265 + s; g.top = 0.33 + s; };
  g.tall(h); return g;
}
const sealGeometry = (() => {
  const blob = new THREE.CylinderGeometry(1, 1.04, 0.26, 72, 1), p = blob.attributes.position;
  for (let i = 0; i < p.count; i++) { const a = Math.atan2(p.getZ(i), p.getX(i)), d = 1 + 0.045 * Math.sin(a * 5 + 1) + 0.03 * Math.sin(a * 9); p.setX(i, p.getX(i) * d); p.setZ(i, p.getZ(i) * d); }
  blob.computeVertexNormals();
  const rim = new THREE.TorusGeometry(0.74, 0.075, 10, 56).rotateX(Math.PI / 2).translate(0, 0.14, 0), c = new THREE.TorusGeometry(0.36, 0.1, 10, 36, TAU * 0.76).rotateZ(TAU * 0.12).rotateX(-Math.PI / 2).translate(0, 0.14, 0);
  return mergeGeometries([blob, rim, c]).rotateX(Math.PI / 2); // faces +z
})();
export const seal = (r, color = WAX, o) => { const s = mesh(sealGeometry, wax({ color, ...o })); s.scale.setScalar(r); return s; };

function many(count, geometry, material) {
  const it = new THREE.InstancedMesh(geometry, material, count), o = new THREE.Object3D();
  it.frustumCulled = false; it.castShadow = it.receiveShadow = true;
  for (let i = 0; i < count; i++) it.setColorAt(i, IVORY);
  it.put = (i, p, s, c, r) => { o.position.copy(p); if (s.isVector3) o.scale.copy(s); else o.scale.setScalar(Math.max(s, 1e-4)); o.rotation.set(r?.x || 0, r?.y || 0, r?.z || 0); o.updateMatrix(); it.setMatrixAt(i, o.matrix); if (c) it.setColorAt(i, c); };
  it.done = () => { it.instanceMatrix.needsUpdate = true; it.instanceColor.needsUpdate = true; };
  return it;
}
function glyph(text, color, size, font = '"IBM Plex Mono"', w = 128, h = 128) {
  const c = Object.assign(document.createElement('canvas'), { width: w, height: h }), x = c.getContext('2d');
  x.font = `500 ${size}px ${font}`; x.fillStyle = color; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, w / 2, h * 0.52);
  const t = new THREE.CanvasTexture(c); t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false });
}

// Eight parcels. Heights are the weights in evidence.json.
export function stack({ evidence }) {
  const g = new THREE.Group(), d = evidence.demo, tags = [], k = 0.148, lb = 0.45359237, raw = [...d.rotterdam, ...d.memphis];
  const ps = raw.map((w, i) => {
    const p = pillar(0.3, 1); p.position.set((i - 3.5) * 1.02 + (i > 3 ? 0.22 : -0.22), FLOOR, 0); g.add(p);
    const s = seal(0.27, i > 3 ? ROSE : WAX); s.position.set(0, 0.62, 0.36); p.add(s);
    const at = V(p.position.x, 0, 0);
    at.y = FLOOR - 0.24; at.z = 0.7; tags.push({ at, text: u => i > 3 && u > 0.57 ? (w * lb).toFixed(1) : w.toFixed(1), show: u => span(u, 0.1, 0.96), cls: i > 3 ? 'rose' : '' });
    return p;
  });
  const bar = mesh(new RoundedBoxGeometry(9, 0.045, 0.045, 2, 0.02), new THREE.MeshBasicMaterial({ color: 0xffb08c })); bar.castShadow = false; bar.position.z = 0.62; g.add(bar);
  tags.push({ at: V(-1.75, FLOOR - 0.72, 0.9), text: 'rotterdam, kg', show: u => span(u, 0.05, 0.97) }, { at: V(1.75, FLOOR - 0.72, 0.9), text: u => u > 0.57 ? 'memphis, now kg' : 'memphis, lb', cls: 'rose', show: u => span(u, 0.05, 0.97) });
  const mean = { at: V(-1.9, 0, 0.62), cls: 'big', text: u => u > 0.57 ? `mean ${d.fixed.toFixed(2)} kg` : `mean ${d.naive.toFixed(2)}`, show: u => span(u, 0.2, 0.52, 0.04) + span(u, 0.6, 0.95, 0.04) };
  tags.push(mean);
  return { group: g, tags, look: [0, 0.1, 13.6], focus: 0, update(u) {
    const grow = i => ease(u, 0.01 + i * 0.008, 0.12 + i * 0.008) * (1 - ease(u, 0.95, 1)), turn = ease(u, 0.5, 0.64);
    raw.forEach((w, i) => { const v = i > 3 ? mix(w, w * lb, turn) : w; ps[i].tall(0.34 + (v * k * 1.0 - 0.0) * grow(i)); });
    const level = mix(d.naive, d.fixed, turn) * k; bar.position.y = FLOOR + 0.34 + level; bar.scale.x = Math.max(0.001, ease(u, 0.13, 0.24) * (1 - ease(u, 0.93, 0.98))); mean.at.y = bar.position.y + mix(0.42, 1.0, turn);
  } };
}

// One frame passes the four gates; a seal is set for every crossing that was tested.
export function borders({ evidence }) {
  const g = new THREE.Group(), tags = [], names = ['pandas', 'Polars', 'DuckDB', 'PyArrow'], n = evidence.tours.borders, R = 2.75;
  const table = mesh(new THREE.CylinderGeometry(3.7, 3.85, 0.22, 96), marble({ color: 0xcbb4ad }), V(0, FLOOR + 0.11, 0)), lip = mesh(new THREE.TorusGeometry(3.74, 0.05, 14, 160), metal(), V(0, FLOOR + 0.22, 0)); lip.rotation.x = Math.PI / 2; g.add(table, lip);
  const ang = k => Math.PI / 4 + k * Math.PI / 2;
  names.forEach((name, k) => {
    const a = ang(k), gate = new THREE.Group(); gate.position.set(Math.cos(a) * R, FLOOR + 0.22, Math.sin(a) * R); gate.rotation.y = -a;
    for (const s of [-1, 1]) { const p = pillar(0.14, 1.75); p.position.x = s * 0.62; gate.add(p); }
    const arch = mesh(new THREE.TorusGeometry(0.62, 0.1, 16, 60, Math.PI), marble(), V(0, 1.75, 0)), trim = mesh(new THREE.TorusGeometry(0.74, 0.03, 10, 60, Math.PI), metal(), V(0, 1.75, 0)); gate.add(arch, trim); g.add(gate);
    tags.push({ at: k < 2 ? V(Math.cos(a) * 4.3, FLOOR - 0.05, 3.4) : V(Math.cos(a) * R, FLOOR + 3.05, Math.sin(a) * R), text: name, show: () => 1 });
  });
  const rider = new THREE.Group(), jar = mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.95, 10), crystal({ flatShading: true, thickness: 0.6 }), V(0, 0.62, 0));
  const heart = seal(0.19); heart.position.y = 0.62; rider.add(jar, heart);
  for (const y of [0.1, 1.13]) { const c = mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.09, 40), metal(), V(0, y, 0)); rider.add(c); } g.add(rider);
  const it = many(n, sealGeometry, wax()); g.add(it);
  const count = { at: V(0, 3.3, 0), cls: 'big', text: u => `${Math.round(n * ease(u, 0.04, 0.8))} of ${n} borders crossed intact`, show: u => span(u, 0.04, 0.97) }; tags.push(count);
  const p = V(), r = {};
  return { group: g, tags, look: [0, -0.32, 14.7, 2.3], focus: 0.8, update(u) {
    const a = u * TAU * 2 + ang(0) - 0.35; rider.position.set(Math.cos(a) * R, FLOOR + 0.22, Math.sin(a) * R); rider.rotation.y = -a * 2; rider.scale.setScalar(1.25); heart.rotation.y = a * 3;
    const lit = n * ease(u, 0.04, 0.8), out = 1 - ease(u, 0.94, 1);
    for (let i = 0; i < n; i++) { const col = Math.floor(i / 4), row = i % 4, b = (col / 23 - 0.5) * 2.05, e = clamp(lit - i); p.set(Math.sin(b) * 4.9, 1.0 + row * 0.52 , -Math.cos(b) * 4.9 + 1.4 + (1 - e) * 1.2); r.y = -b; it.put(i, p, 0.2 * ease(e, 0, 1) * out, row % 2 ? ROSE : WAX, r); }
    it.done();
  } };
}

// The survival matrix, one seal per test. Left without colpass, right with it.
export function survival({ evidence }) {
  const g = new THREE.Group(), tags = [], { raw, colpass, operations } = evidence.survival, libs = [['pandas', 'pandas'], ['polars', 'Polars'], ['duckdb', 'DuckDB'], ['pyarrow', 'PyArrow']];
  const words = { file: 'write', select: 'select', rename: 'rename', filter: 'filter', join: 'join', agg: 'sum', product: 'multiply', mixed: 'kg on lb' }, dx = 0.78, dy = 0.62, X = 2.62;
  const y = j => 2.0 - j * dy, items = [];
  [raw, colpass].forEach((m, side) => {
    const cx = side ? X : -X, frame = mesh(new RoundedBoxGeometry(3.42, 5.3, 0.16, 4, 0.06), marble({ color: side ? 0xf5e9e2 : 0x6d5054 }), V(cx, -0.14, -0.2)); g.add(frame);
    const e = new THREE.Group(); for (const [w, h, px, py] of [[3.52, 0.05, 0, 2.68], [3.52, 0.05, 0, -2.68], [0.05, 5.4, 1.74, 0], [0.05, 5.4, -1.74, 0]]) e.add(mesh(new THREE.BoxGeometry(w, h, 0.24), metal(), V(cx + px, -0.14 + py, -0.18))); g.add(e);
    libs.forEach(([id, name], i) => { tags.push({ at: V(cx + (i - 1.5) * dx, 2.9 + (i % 2) * 0.36, 0), text: name, show: () => 1 }); operations.forEach((op, j) => items.push({ v: m[id][op], p: V(cx + (i - 1.5) * dx, y(j), 0.02), side, i, j })); });
  });
  operations.forEach((op, j) => tags.push({ at: V(0, y(j), 0.1), text: words[op], show: () => 1 }));
  const it = many(items.length, sealGeometry, wax()), q = V(), look = { kept: [0.27, ROSE], refused: [0.27, WAX], lost: [0.12, SOOT], wrong: [0.27, AMBER] }; g.add(it);
  return { group: g, tags, look: [0, 0.2, 13.8], focus: 0, update(u) {
    items.forEach((t, n) => { const at = 0.05 + t.side * 0.36 + (t.j * 4 + t.i) * 0.0085, e = ease(u, at, at + 0.07), out = 1 - ease(u, 0.94, 1), [s, c] = look[t.v]; q.copy(t.p); q.z += (1 - e) * 1.6; it.put(n, q, s * e * out * (t.v === 'wrong' ? 1 + 0.12 * Math.sin(u * TAU * 8) : 1), c, { z: (1 - e) * 2 }); }); it.done();
  } };
}

// 676 pairs of units. Height and colour are the verdict.
export function verdicts({ evidence }) {
  const g = new THREE.Group(), { grid, units } = evidence.verdicts, n = units.length, d = 0.262, it = many(n * n, new RoundedBoxGeometry(0.225, 1, 0.225, 2, 0.03), new THREE.MeshPhysicalMaterial({ roughness: 0.28, metalness: 0.15, clearcoat: 1, clearcoatRoughness: 0.15 }));
  const h = { never: 0.07, convert: 0.62, rate: 1.15, add: 0.95 }, c = { never: C(0x4a2a30), convert: ROSE, rate: C(0xd0163c), add: C(0xfff6ee) }, at = (i, j, y) => V((j - (n - 1) / 2) * d, y, (i - (n - 1) / 2) * d);
  const slab = mesh(new RoundedBoxGeometry(n * d + 0.4, 0.2, n * d + 0.4, 3, 0.05), metal({ roughness: 0.38 }), V(0, FLOOR + 0.1, 0)); g.add(slab, it);
  const pick = (a, b, dy = 0.42) => { const i = units.indexOf(a), j = units.indexOf(b); return at(i, j, FLOOR + 0.2 + h[grid[i][j]] + dy); };
  const tags = [['kg', 'lb', 'kg + lb', 'rose'], ['USD', 'IDR', 'USD + IDR', 'wax'], ['W', 'W', 'W + W', '']].map(([a, b, text, cls], i) => ({ at: pick(a, b, [0.62, 0.7, 0.5][i]), text, cls, show: u => span(u, 0.4 + i * 0.06, 0.95) }));
  return { group: g, tags, look: [0, -1.2, 13.4, 5.4], focus: 0, update(u) {
    g.scale.setScalar(0.9); g.position.y = FLOOR * 0.1; g.rotation.y = 0.42 + Math.sin(u * TAU) * 0.16; const out = 1 - ease(u, 0.94, 1);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const v = grid[i][j], a = 0.03 + (i + j) / (2 * n) * 0.3, e = ease(u, a, a + 0.1) * out, y = 0.02 + h[v] * e; it.put(i * n + j, at(i, j, FLOOR + 0.2 + y / 2), V(1, y, 1), c[v]); }
    it.done();
  } };
}

// The passport of one column, one marble tile per byte.
export function passport({ evidence }) {
  const g = new THREE.Group(), text = evidence.cost.passport, lines = text.match(/^(\{"v":1,)("unit":"[^"]*",)("source":\[)("[^"]*")(\]\})$/).slice(1), d = 0.405, tiles = [], stone = marble({ roughness: 0.25 }), hot = metal({ roughness: 0.4, metalness: 0.55, color: 0xf2ab92 });
  const mats = {}, box = new RoundedBoxGeometry(0.37, 0.72, 0.2, 4, 0.045), face = new THREE.PlaneGeometry(0.4, 0.4); let n = 0;
  lines.forEach((line, r) => [...line].forEach((ch, i) => {
    const unit = r === 1 && i > 7 && i < 10, t = new THREE.Group(), id = ch + unit; mats[id] ??= glyph(ch, unit ? '#4a0714' : '#5d0f1f', 96);
    t.add(mesh(box, unit ? hot : stone)); const f = new THREE.Mesh(face, mats[id]); f.position.z = 0.106; t.add(f); g.add(t);
    tiles.push({ t, k: n++, p: V((i - 9.5) * d + (r % 4 ? d : 0), 2.55 - r * 0.92, 0) });
  }));
  const stamp = new THREE.Group(), s = seal(0.95); s.position.set(2.7, -1.62, 0.1); g.add(s);
  stamp.add(mesh(new THREE.CylinderGeometry(0.72, 0.78, 0.3, 64), metal()), mesh(new THREE.CylinderGeometry(0.2, 0.42, 0.7, 48), metal(), V(0, 0.5, 0)), mesh(new THREE.SphereGeometry(0.46, 48, 32), crystal({ thickness: 0.9 }), V(0, 1.2, 0))); stamp.rotation.x = Math.PI / 2; g.add(stamp);
  return { group: g, tags: [], look: [0, 0.3, 13.6], focus: 0, update(u) {
    const out = ease(u, 0.93, 1);
    for (const { t, k, p } of tiles) { const e = ease(u, 0.02 + k * 0.008, 0.16 + k * 0.008) * (1 - out); t.position.set(p.x + (1 - e) * (hash(k, 1) - 0.5) * 5, p.y + (1 - e) * (3.4 + hash(k, 2) * 2), p.z + (1 - e) * 3 * hash(k, 3)); t.rotation.set((1 - e) * 4 * (hash(k, 4) - 0.5), (1 - e) * 5 * (hash(k, 5) - 0.5), 0); t.scale.setScalar(Math.max(0.001, ease(e, 0, 0.35))); }
    const hit = ease(u, 0.6, 0.68), lift = ease(u, 0.72, 0.84); stamp.position.set(2.7 + lift * 0.4, -1.62 + lift * 5.5, mix(3.4, 0.42, hit) + lift * 1.2); stamp.visible = u > 0.58 && u < 0.86; s.scale.setScalar(Math.max(0.001, 0.95 * ease(u, 0.665, 0.7) * (1 - out)));
  } };
}

// A chandelier with one pearl per pint unit and one coin per currency.
export function registry({ evidence }) {
  const g = new THREE.Group(), { units: n, currencies: m } = evidence.registry, tiers = 17, prof = t => 0.42 + 2.35 * Math.sin(Math.PI * (0.08 + 0.8 * t)) ** 1.15, spots = [];
  const weights = Array.from({ length: tiers }, (_, i) => prof(i / (tiers - 1))), sum = weights.reduce((a, b) => a + b); let acc = 0, made = 0;
  weights.forEach((r, i) => { acc += r; const upto = Math.round(n * acc / sum), q = upto - made; made = upto; const y = 3.15 - i * 0.285; for (let k = 0; k < q; k++) spots.push({ a: k / q * TAU + i * 0.21, r, y, i }); const hoop = mesh(new THREE.TorusGeometry(r, 0.014, 8, 120), metal(), V(0, y - 0.075, 0)); hoop.rotation.x = Math.PI / 2; g.add(hoop); });
  const it = many(n, new THREE.SphereGeometry(0.078, 18, 12), new THREE.MeshPhysicalMaterial({ roughness: 0.2, clearcoat: 1, iridescence: 0.9, iridescenceIOR: 1.5, sheen: 1 }));
  const coins = many(m, new THREE.CylinderGeometry(0.105, 0.105, 0.028, 32).rotateX(Math.PI / 2), metal({ color: 0xffffff, roughness: 0.2 })), core = mesh(cutGem(0.72), crystal({ flatShading: true, thickness: 1.4, dispersion: 6 }), V(0, -2.02, 0)); g.add(it, coins, core);
  const lamp = new THREE.PointLight(0xffc9a8, 26, 9, 1.8); lamp.position.y = 0.6; g.add(lamp);
  const p = V(), col = new THREE.Color(), dim = C(0x6e4a48), glow = C(0xfff4ec);
  return { group: g, look: [0, 0.35, 14.4], focus: 1.8, tags: [{ at: V(0, 3.95, 0), cls: 'big', text: u => `${Math.round(n * ease(u, 0.04, 0.55)).toLocaleString('en')} units`, show: u => span(u, 0.04, 0.97) }, { at: V(3.7, -2.15, 1), cls: 'big rose', text: u => `${Math.round(m * ease(u, 0.5, 0.75))} currencies`, show: u => span(u, 0.5, 0.97) }], update(u) {
    const spin = u * TAU / 6, out = 1 - ease(u, 0.94, 1);
    spots.forEach((s, k) => { const e = ease(u, 0.02 + s.i * 0.026, 0.12 + s.i * 0.026) * out, a = s.a + spin; p.set(Math.cos(a) * s.r, s.y + (1 - e) * 0.9, Math.sin(a) * s.r); it.put(k, p, e, col.copy(dim).lerp(s.i % 4 === 3 ? ROSE : glow, e)); }); it.done();
    for (let k = 0; k < m; k++) { const row = k % 3, a = (Math.floor(k / 3) + row / 3) / (m / 3) * TAU - spin, e = ease(u, 0.48 + k / m * 0.2, 0.56 + k / m * 0.2) * out, r = 2.05 - row * 0.32; p.set(Math.cos(a) * r, -1.72 - row * 0.29 - (1 - e) * 0.8, Math.sin(a) * r); coins.put(k, p, e, k % 2 ? ROSE : C(0xf6d9c4), { y: Math.PI / 2 - a }); } coins.done();
    core.rotation.set(0.3, -u * TAU / 3 * 2, 0); lamp.intensity = 4 + 14 * ease(u, 0.1, 0.5) * out;
  } };
}

// One bead for every test that passed in CI, one column per environment.
export function proof({ ci }) {
  const g = new THREE.Group(), envs = ci.environments, tags = [], per = 14, turns = [];
  const it = many(ci.total, new THREE.SphereGeometry(0.094, 18, 12), new THREE.MeshPhysicalMaterial({ roughness: 0.18, clearcoat: 1, metalness: 0.2, iridescence: 0.5 })), hue = [C(0xfff0e6), ROSE, C(0xb3122f)]; g.add(it);
  envs.forEach((e, k) => {
    const x = (k - (envs.length - 1) / 2) * 1.22, z = -Math.abs(k - (envs.length - 1) / 2) * 0.35, plinth = mesh(new RoundedBoxGeometry(1.04, 0.42, 1.04, 4, 0.05), marble(), V(x, FLOOR + 0.21, z)), band = mesh(new THREE.TorusGeometry(0.46, 0.03, 10, 60), metal(), V(x, FLOOR + 0.44, z)); band.rotation.x = Math.PI / 2; g.add(plinth, band);
    const c = e.name.startsWith('win') ? hue[1] : e.name.startsWith('mac') ? hue[2] : hue[0]; for (let i = 0; i < e.passed; i++) turns.push({ x, z, k, i, c, top: e.passed });
    tags.push({ at: V(x, FLOOR + 0.56 + e.passed / per * 0.232 + 0.42, z), text: String(e.passed), show: u => span(u, 0.55 + k * 0.03, 0.96) });
  });
  const p = V();
  return { group: g, tags, look: [0, 0.0, 13.8], focus: 0, update(u) {
    const out = ease(u, 0.94, 1);
    turns.forEach((t, n) => { const a = t.i / per * TAU + u * TAU / 2 * (t.k % 2 ? 1 : -1), s = 0.03 + t.k * 0.03 + t.i / t.top * 0.34, e = ease(u, s, s + 0.13); p.set(t.x + Math.cos(a) * 0.4, FLOOR + 0.56 + t.i / per * 0.232 + (1 - e) * 4.5, t.z + Math.sin(a) * 0.4); it.put(n, p, e * (1 - out), t.c); }); it.done();
  } };
}

const font = await new FontLoader().loadAsync('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/fonts/gentilis_bold.typeface.json');
export function banner() {
  const g = new THREE.Group(), geo = new TextGeometry('colpass', { font, size: 2.1, depth: 0.5, curveSegments: 14, bevelEnabled: true, bevelThickness: 0.07, bevelSize: 0.045, bevelSegments: 6 }); geo.computeBoundingBox();
  const b = geo.boundingBox, word = mesh(geo, metal({ roughness: 0.2, color: 0xffc4ab, metalness: 0.82, envMapIntensity: 2.6, emissive: 0x6b2a1c, emissiveIntensity: 0.3 }), V(-(b.max.x + b.min.x) / 2, FLOOR + 1.12 - b.min.y - 0.5, 0)); g.add(word);
  const step = mesh(new RoundedBoxGeometry(11.6, 0.36, 2.6, 4, 0.05), marble(), V(0, FLOOR + 0.18, 0.2)), trim = mesh(new THREE.BoxGeometry(11.64, 0.04, 2.64), metal(), V(0, FLOOR + 0.38, 0.2)); word.position.y = FLOOR + 0.42 - b.min.y; g.add(step, trim);
  const lamp = new THREE.PointLight(0xffe0cc, 90, 14, 1.8); lamp.position.set(-2.5, 3.2, 5); g.add(lamp);
  const seals = []; for (const s of [-1, 1]) for (let i = 0; i < 3; i++) { const p = pillar(0.44, 4.6 - i * 0.55); p.position.set(s * (6.5 + i * 1.55), FLOOR, -0.4 - i * 0.9); g.add(p); const w = seal(0.42, i % 2 ? ROSE : WAX); w.position.set(p.position.x, FLOOR + 2.5 - i * 0.25, p.position.z + 0.52); g.add(w); seals.push(w); }
  const gem = mesh(cutGem(0.66), crystal({ flatShading: true, dispersion: 7, thickness: 1.3 }), V(0, 2.35, 0.6)); g.add(gem);
  return { group: g, tags: [], look: [0, -0.45, 14.2, 0.5], focus: 0.5, update(u) { gem.rotation.y = u * TAU / 2; gem.position.y = 2.2 + Math.sin(u * TAU) * 0.1; seals.forEach((s, i) => { s.rotation.z = Math.sin(u * TAU + i) * 0.12; }); } };
}
