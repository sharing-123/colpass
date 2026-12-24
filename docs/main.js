import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const $ = s => document.querySelector(s), capture = location.search.includes('capture');
const [evidence, ci] = await Promise.all(['evidence.json', 'ci.json'].map(f => fetch(f).then(r => r.json())));
const pair = (a, la, ca, b, lb, cb) => `<div class="pair"><div><b class="${ca}">${a}</b><span>${la}</span></div><div><b class="${cb}">${b}</b><span>${lb}</span></div></div>`;
const key = rows => `<ul class="key">${rows.map(([c, n, t]) => `<li><i style="background:${c}"></i><b>${n}</b> ${t}</li>`).join('')}</ul>`;
const all = m => Object.values(m).flatMap(o => Object.values(o)), raw = all(evidence.survival.raw), d = evidence.demo, v = evidence.verdicts.counts;
const tally = w => raw.filter(x => x === w).length, linux = ci.environments.filter(e => e.name.startsWith('ubuntu')).length;

const CHAPTERS = [
  { id: 'stack', seconds: 8, html: `<h2>Two warehouses, one <em>weight</em> column</h2><p>Rotterdam weighs in kilograms and Memphis in pounds. Stack the files and the mean looks reasonable. It is ${Math.round(d.too_high_percent)}% too high.</p>${pair(d.naive.toFixed(2), 'stacked as they are', 'amber', d.fixed.toFixed(2), 'kg, once converted', 'rose')}` },
  { id: 'borders', seconds: 8, html: `<h2>The unit survives the <em>crossing</em></h2><p>One table went through four engines in all ${evidence.tours.tours} orders, with a Parquet file at each border. Units, sources and values came back the same every time.</p>` },
  { id: 'survival', seconds: 8, html: `<h2>Who keeps a <em>label</em></h2><p>Eight operations on four libraries. Left to themselves they kept the unit in ${tally('kept')} of ${raw.length} cases.</p>${key([['#e39a82', tally('kept'), 'kept'], ['#5a3a3e', tally('lost'), 'lost'], ['#ff7a1a', tally('wrong'), 'wrong, pounds labelled kg'], ['#c0193a', 4, 'refused by colpass']])}` },
  { id: 'verdicts', seconds: 8, html: `<h2>${evidence.verdicts.pairs} pairs of units, <em>added</em></h2><p>Each verdict was checked against pint. ${evidence.verdicts.disagreements ? `They disagreed on ${evidence.verdicts.disagreements}.` : 'The two agreed on every one.'}</p>${key([['#fff6ee', v.add, 'may be added'], ['#e39a82', v.convert, 'must be converted first'], ['#d0163c', v.rate, 'need an exchange rate'], ['#5a3a3e', v.never, 'make no sense']])}` },
  { id: 'passport', seconds: 8, html: `<h2>A passport is <em>${new TextEncoder().encode(evidence.cost.passport).length} bytes</em></h2><p>It is plain JSON in the metadata of an Arrow field. Any tool can read it, and the format fits on one page.</p>` },
  { id: 'registry', seconds: 8, html: `<h2>Every unit pint <em>knows</em></h2><p>All ${evidence.registry.units.toLocaleString('en')} keep their meaning when stored and read back. Each currency is its own dimension, so dollars never slide into rupiah.</p>` },
  { id: 'proof', seconds: 8, html: `<h2>${ci.total.toLocaleString('en')} tests, <em>one bead</em> each</h2><p>The suite runs on Python 3.11 to 3.14, and once on the oldest dependencies it accepts.</p>${key([['#fff0e6', linux, 'Linux environments'], ['#e39a82', 1, 'Windows'], ['#b3122f', 1, 'macOS']])}` },
];

const panel = $('#panel');
function flat() { document.body.className = 'flat'; panel.innerHTML = CHAPTERS.map(c => `<section>${c.html}</section>`).join(''); window.ready = true; }
let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: $('#gl'), antialias: false, preserveDrawingBuffer: capture, powerPreference: 'high-performance' }); } catch { flat(); }
if (renderer) await start();

async function start() {
  await Promise.all(['500 40px "IBM Plex Mono"', '400 40px "Cormorant Garamond"', 'italic 400 40px "Cormorant Garamond"', '600 18px "Hanken Grotesk"'].map(f => document.fonts.load(f)));
  const build = await import('./scenes.js'), { ease, FLOOR } = build, GAP = 36;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(32, 1, 0.5, 90);
  scene.background = new THREE.Color(0x0d0306); scene.fog = new THREE.Fog(0x0d0306, 22, 48);
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.42;
  const sun = new THREE.DirectionalLight(0xffe2d0, 2.7), rim = new THREE.DirectionalLight(0xff6f86, 1.5); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 7; sun.shadow.blurSamples = 16; sun.shadow.normalBias = 0.03; sun.shadow.bias = -0.0004;
  Object.assign(sun.shadow.camera, { left: -11, right: 11, top: 9, bottom: -9, near: 1, far: 40 }); scene.add(sun, sun.target, rim, rim.target);

  // One hall, 36 units per chapter. The camera walks along it and never cuts.
  const length = GAP * (CHAPTERS.length + 1), middle = GAP * (CHAPTERS.length - 1) / 2;
  const cloth = new THREE.PlaneGeometry(length + 90, 20, 4200, 6), q = cloth.attributes.position;
  for (let i = 0; i < q.count; i++) { const x = q.getX(i), y = q.getY(i); q.setZ(i, 0.42 * Math.sin(x * 2.1 + 0.5 * Math.sin(x * 0.31)) + 0.16 * Math.sin(x * 4.7 + 1.3) + 0.03 * y * Math.sin(x * 0.8)); }
  cloth.computeVertexNormals();
  const curtain = new THREE.Mesh(cloth, new THREE.MeshPhysicalMaterial({ color: 0x3b0511, roughness: 0.86, sheen: 0.8, sheenColor: new THREE.Color(0x9c2039), sheenRoughness: 0.42, envMapIntensity: 0.5 })); curtain.position.set(middle, FLOOR + 9.6, -8.5); curtain.receiveShadow = true; scene.add(curtain);
  const floor = new Reflector(new THREE.PlaneGeometry(length + 90, 40), { textureWidth: 1024, textureHeight: 512, clipBias: 0.002, multisample: 4 });
  floor.material.fragmentShader = `uniform sampler2D tDiffuse; varying vec4 vUv;
    void main(){ vec2 p = vUv.xy / vUv.w; vec3 c = vec3(0.0); float w = 0.0;
      for (int i = -3; i <= 3; i++) for (int j = -3; j <= 3; j++) { float k = exp(-float(i * i + j * j) * 0.16); c += k * texture2D(tDiffuse, p + vec2(float(i) * 0.0021, float(j) * 0.0042)).rgb; w += k; }
      gl_FragColor = vec4(vec3(0.011, 0.0032, 0.0048) + c / w * 0.34, 1.0); }`;
  floor.rotation.x = -Math.PI / 2; floor.position.set(middle, FLOOR, 8); scene.add(floor);
  const shade = new THREE.Mesh(new THREE.PlaneGeometry(length + 90, 40), new THREE.ShadowMaterial({ opacity: 0.55 })); shade.rotation.x = -Math.PI / 2; shade.position.set(middle, FLOOR + 0.004, 8); shade.receiveShadow = true; scene.add(shade);
  const rail = new THREE.Mesh(new THREE.BoxGeometry(length + 90, 0.05, 0.05), build.metal()); rail.position.set(middle, FLOOR + 0.03, -6.6); scene.add(rail);
  for (let i = 0; i < CHAPTERS.length - 1; i++) for (const [dx, z, r] of [[0, 3.6, 0.62], [-1.5, -6, 0.6], [1.5, -6, 0.6]]) { const p = build.pillar(r, 11); p.position.set((i + 0.5) * GAP + dx, FLOOR, z); scene.add(p); }

  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }));
  const bokeh = new BokehPass(scene, camera, { focus: 14, aperture: 0.0011, maxblur: 0.0085 }), bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.26, 0.5, 0.9);
  for (const p of [new RenderPass(scene, camera), bokeh, bloom, new OutputPass()]) composer.addPass(p);
  const small = () => innerWidth <= 820;
  function size() { const r = Math.min(devicePixelRatio, small() ? 1.5 : 1.75); renderer.setPixelRatio(r); composer.setPixelRatio(r); renderer.setSize(innerWidth, innerHeight, false); composer.setSize(innerWidth, innerHeight); }
  addEventListener('resize', size); size();

  const data = { evidence, ci }, sets = CHAPTERS.map((c, i) => { const s = build[c.id](data); s.group.position.x = i * GAP; scene.add(s.group); return s; });
  let title = null;
  const box = $('#tags'), at = new THREE.Vector3(), pointer = { x: 0, y: 0 };
  let owner = null;
  function tags(set, u, alpha) {
    if (owner !== set) { box.innerHTML = ''; owner = set; set.nodes = set.tags.map(t => { const n = document.createElement('div'); n.className = 't ' + (t.cls || ''); return box.appendChild(n); }); }
    set.group.updateWorldMatrix(true, false);
    set.tags.forEach((t, i) => {
      const text = typeof t.text === 'function' ? t.text(u) : t.text, n = set.nodes[i]; if (n.textContent !== text) n.textContent = text;
      at.copy(t.at).applyMatrix4(set.group.matrixWorld).project(camera); n.style.opacity = Math.min(1, t.show(u)) * alpha;
      let x = (at.x + 1) / 2 * innerWidth;
      const half = n.offsetWidth / 2 + 10;
      if (small() && x > 0 && x < innerWidth) x = Math.min(Math.max(x, half), innerWidth - half);  // keep the whole label on a phone
      n.style.transform = `translate(${x.toFixed(1)}px, ${((1 - at.y) / 2 * innerHeight).toFixed(1)}px) translate(-50%, -50%)`;
    });
  }
  const mix = THREE.MathUtils.lerp, SIDE = 0.205, look = i => { const [x, y, z, up = 0.35] = sets[i].look; return { x: x + i * GAP, y, z, up, side: i % 2 ? -SIDE : SIDE, focus: sets[i].focus }; };
  // `p` is where the camera stands; far is the extra distance narrow screens need.
  function shoot(p, set, u, alpha, dolly = 0) {
    const w = innerWidth, h = innerHeight, far = small() ? 2.5 : Math.max(1, 1.95 / (w / h)), z = (p.z + dolly) * far * 1.04, side = small() ? 0 : p.side;
    camera.aspect = w / h; camera.position.set(p.x + Math.sin(u * 6.2832) * 0.22 + pointer.x * 0.5, p.y + p.up - pointer.y * 0.25, z); camera.lookAt(p.x, p.y, 0);
    camera.setViewOffset(w, h, -side * w, small() ? h * 0.17 : 0, w, h); camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    scene.fog.near = z + 8; scene.fog.far = z + 34; bokeh.uniforms.focus.value = Math.hypot(z - p.focus, p.up); 
    sun.position.set(p.x + 5, 10, 11); sun.target.position.set(p.x, -1, 0); rim.position.set(p.x - 9, 5, -5); rim.target.position.set(p.x, 0, 0);
    if (set.update) set.update(u); tags(set, u, alpha); composer.render();
  }
  let shown = null;
  function write(html, cls, opacity) { if (html !== shown) { panel.innerHTML = html; shown = html; } if (panel.className !== cls) panel.className = cls; panel.style.opacity = opacity; }
  function only(...on) { sets.forEach(s => { s.group.visible = on.includes(s); }); if (title) title.group.visible = on.includes(title); }
  // s runs from 0 to the number of chapters. The last fifth of each one is the walk to the next.
  function travel(s, clock) {
    const last = CHAPTERS.length - 1, i = Math.min(last, Math.max(0, Math.floor(s))), f = s - i, t = i < last ? ease(f, 0.74, 1) : 0, a = look(i), near = t < 0.5 ? i : i + 1, p = { ...a };
    if (t) { const b = look(i + 1); for (const k in p) p[k] = mix(a[k], b[k], t); }
    only(sets[i], ...(t ? [sets[i + 1]] : [])); if (t) sets[near === i ? i + 1 : i].update(clock(near === i ? i + 1 : i));
    const alpha = t < 0.5 ? 1 - ease(t, 0.02, 0.22) : ease(t, 0.94, 1), u = clock(near);
    write(CHAPTERS[near].html, near % 2 ? 'right' : 'left', alpha); shoot(p, sets[near], u, alpha, Math.sin(t * Math.PI) * 1.6);
  }

  window.shot = {
    chapters: CHAPTERS.map(({ id, seconds }) => ({ id, seconds })),
    clip(id, u) { const i = CHAPTERS.findIndex(c => c.id === id); travel(i, () => u); },
    // Each chapter plays its first part while the camera stands, then the hall moves.
    journey(t) { const s = t * (CHAPTERS.length - 1 + 0.72); travel(s, i => Math.min(0.9, Math.max(0.0, 0.12 + (s - i + 0.12) * 0.86))); },
    banner(u) { if (!title) { title = build.banner(); title.group.position.x = -GAP; scene.add(title.group); } document.body.className = 'banner'; only(title); const [x, y, z, up] = title.look; write('<p>Units and file names that stay with a column across pandas, Polars, DuckDB and Parquet</p>', '', 1); shoot({ x: x - GAP, y, z, up, side: 0, focus: title.focus }, title, u, 1); },
  };
  sets.forEach(s => s.update(0.5));
  if (!capture) {
    $('#scroll').style.height = CHAPTERS.length * 170 + 'vh';
    const calm = matchMedia('(prefers-reduced-motion: reduce)');
    addEventListener('pointermove', e => { if (calm.matches || e.pointerType === 'touch') return; pointer.tx = e.clientX / innerWidth * 2 - 1; pointer.ty = e.clientY / innerHeight * 2 - 1; });
    let now = 0, was = -1;
    const tick = ms => {
      const target = scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight) * (CHAPTERS.length - 0.3);
      if (calm.matches) { const s = Math.floor(target + 0.15); if (s !== was) { was = s; travel(s, () => 0.8); } } else {
        now += (target - now) * 0.09; for (const k of ['x', 'y']) pointer[k] += ((pointer['t' + k] || 0) - pointer[k]) * 0.05;
        travel(now, i => (ms / 1000 / CHAPTERS[i].seconds) % 1);
      }
      requestAnimationFrame(tick);
    };
    addEventListener('resize', () => { was = -1; }); requestAnimationFrame(tick);
  }
  window.ready = true;
}
