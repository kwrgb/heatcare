// The interactive stage as a paper theatre (Three.js): Rosa's street on the front of a revolving stage, Walter's on
// the back, the back page as the wall between them. It only draws the demo state it is given: nothing here decides
// what happens in the story. Look and motion after Papertrails by xikhar (MIT): numbers and ideas, no code or art.
import * as THREE from "three";
import { puppet as drawPerson, face as faceOf } from "/stage/people.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { HorizontalTiltShiftShader } from "three/addons/shaders/HorizontalTiltShiftShader.js";
import { VerticalTiltShiftShader } from "three/addons/shaders/VerticalTiltShiftShader.js";


export function createBook(canvas, hooks = {}) {
// ---------------------------------------------------------------------------------------------------------
// Look targets (after Papertrails, MIT, xikhar): a limited warm cardstock palette, a golden key from
// screen-left with soft shadows, matte paper, a long-lens high three-quarter camera, tilt-shift blur,
// a warm grade with light grain. Nothing here is copied code; the numbers are the ones that worked there.
// ---------------------------------------------------------------------------------------------------------
const PAL = {
  paper: "#efe0c2", kraft: "#e8d3ac", cut: "#fbf6ea", ochre: "#d9a441", terracotta: "#b9603f", rose: "#c98374",
  sage: "#8e9a5b", pine: "#4f6b4a", teal: "#5e9c9a", ink: "#5a3a28", umber: "#2a1a12", cool: "#9db7d6",
};

// ---- canvas "printing": every card face is a small painting on paper ------------------------------------
const rand = (() => { let s = 7; return () => ((s = (s * 16807) % 2147483647) / 2147483647); })();
function paperCanvas(w, h, base, tone = 0.06) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const g = c.getContext("2d");
  g.fillStyle = base; g.fillRect(0, 0, w, h);
  for (let i = 0; i < (w * h) / 900; i++) {                 // broad mottling
    const x = rand() * w, y = rand() * h, r = 20 + rand() * 70;
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    const a = (rand() - 0.5) * tone * 1.4;
    gr.addColorStop(0, a > 0 ? `rgba(255,255,255,${a})` : `rgba(90,58,40,${-a})`); gr.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
  g.strokeStyle = "rgba(90,58,40,.07)"; g.lineWidth = 1;     // fibres
  for (let i = 0; i < (w * h) / 500; i++) { const x = rand() * w, y = rand() * h, a = rand() * 6.28, l = 3 + rand() * 9; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }
  return c;
}
function tex(c) { const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
const bumpTex = (() => { const c = paperCanvas(512, 512, "#808080", 0.25); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; })();

// ---- materials: matte card (Lambert: no specular, no sheen), cream die-cut edges -------------------------
const edgeMat = new THREE.MeshLambertMaterial({ color: "#c4a67c" });        // the card's cut side: a darker copy of the stock, never cream
function printMat(canvas, { alpha = false, tint = "#ffffff" } = {}) {
  const m = new THREE.MeshLambertMaterial({ map: tex(canvas), color: tint, bumpMap: bumpTex, bumpScale: 0.6, transparent: false, alphaTest: alpha ? 0.5 : 0, side: alpha ? THREE.DoubleSide : THREE.FrontSide });
  return m;
}
function depthFor(mat) { return new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: mat.map, alphaTest: 0.5 }); }

// a card with real thickness from a 2D outline; the print covers the outline's bounding box
function card(shape, w, h, canvas, depth = 0.05) {
  const geo = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 18 });
  geo.translate(0, 0, -depth / 2);
  const front = printMat(canvas);
  front.map.repeat.set(1 / w, 1 / h); front.map.offset.set(0.5, 0);
  const mesh = new THREE.Mesh(geo, [front, edgeMat]);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}
const rectShape = (w, h) => { const s = new THREE.Shape(); s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(w / 2, h); s.lineTo(-w / 2, h); s.closePath(); return s; };
const gableShape = (w, h, roof) => { const s = new THREE.Shape(); s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(w / 2, h); s.lineTo(0, h + roof); s.lineTo(-w / 2, h); s.closePath(); return s; };
// The cut edge (after papercraft's look.md, MIT): a thin dark-brown line right at the silhouette, a pale lip only on
// the edges facing the key (from the left), and the pale die-cut margin toned down to card stock. An even cream band
// all round reads as a sticker, and it glowed once the house lights went down. Standing pieces also get a little
// contact darkening at the base, so they read as glued to the page.
const EDGE_INK = "#4a2c1c", STOCK = [231, 214, 180], LIP = "#fff1d6", CONTACT = "rgba(120,62,28,";
const edged = new WeakMap();
function cutEdge(src, { contact = false } = {}) {
  if (edged.has(src)) return edged.get(src);
  const w = src.width, h = src.height, mk = () => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
  const base = mk(), bg = base.getContext("2d"); bg.drawImage(src, 0, 0);
  // tone the pale margin (cream pixels near the outside) to card stock
  const id = bg.getImageData(0, 0, w, h), d = id.data, R = Math.max(10, Math.round(Math.min(w, h) * 0.07));
  const out = new Uint8Array(w * h), tmp = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) out[i] = d[i * 4 + 3] < 128 ? 1 : 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let m = 0; for (let k = -R; k <= R && !m; k++) { const xx = x + k; m = xx < 0 || xx >= w ? 1 : out[y * w + xx]; } tmp[y * w + x] = m; }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let m = 0; for (let k = -R; k <= R && !m; k++) { const yy = y + k; m = yy < 0 || yy >= h ? 1 : tmp[yy * w + x]; } if (m) { const i = (y * w + x) * 4; if (d[i + 3] > 0 && d[i] > 238 && d[i + 1] > 232 && d[i + 2] > 214) { d[i] = STOCK[0]; d[i + 1] = STOCK[1]; d[i + 2] = STOCK[2]; } } }
  bg.putImageData(id, 0, 0);
  const sil = (col) => { const c = mk(), g = c.getContext("2d"); g.drawImage(base, 0, 0); g.globalCompositeOperation = "source-in"; g.fillStyle = col; g.fillRect(0, 0, w, h); return c; };
  const res = mk(), g = res.getContext("2d"), dark = sil(EDGE_INK), L = Math.max(1.5, Math.min(w, h) / 160);
  for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1], [-0.7, -0.7], [0.7, -0.7], [-0.7, 0.7], [0.7, 0.7]]) g.drawImage(dark, dx * L, dy * L);
  g.drawImage(base, 0, 0);
  const lip = sil(LIP), lg = lip.getContext("2d"); lg.globalCompositeOperation = "destination-out"; lg.drawImage(base, L + 1, L);   // keeps only the left and top edges
  g.save(); g.globalCompositeOperation = "source-atop"; g.globalAlpha = 0.6; g.drawImage(lip, 0, 0); g.restore();
  if (contact) { g.save(); g.globalCompositeOperation = "source-atop"; const gr = g.createLinearGradient(0, h, 0, h * 0.88); gr.addColorStop(0, CONTACT + ".28)"); gr.addColorStop(1, CONTACT + "0)"); g.fillStyle = gr; g.fillRect(0, h * 0.88, w, h * 0.12); g.restore(); }
  edged.set(src, res); return res;
}
// a flat cut-out (people, the sun, bottles): alpha-tested plane, printed with the cut edge above. Standing pieces lean
// a couple of degrees (hand-made: nothing is plumb).
let leanSeed = 11; const lean = () => { leanSeed = (leanSeed * 16807) % 2147483647; return (leanSeed / 2147483647 - 0.5) * 0.09; };
function cutout(canvas, w, h, { stand = false } = {}) {
  const mat = printMat(cutEdge(canvas, { contact: stand }), { alpha: true });
  const geo = new THREE.PlaneGeometry(w, h); geo.translate(0, h / 2, 0);
  const m = new THREE.Mesh(geo, mat); m.castShadow = true; m.receiveShadow = true; m.customDepthMaterial = depthFor(mat);
  if (stand) m.rotation.z = lean();
  return m;
}

// ---- the people: flat paper puppets with a white cut edge and printed ink lines --------------------------
// people are drawn by people.js, the same drawing as their faces on the devices and the relay line

// ---- the sun: a printed disc on a wire, with a separate ring of rays behind it -------------------------
const SUN = { 1: ["#ffe27a", "#ffc93a"], 3: ["#e8452f", "#c4241c"] };
function sunFace(level) {
  const c = document.createElement("canvas"); c.width = c.height = 360; const g = c.getContext("2d");
  const [disc] = SUN[level];
  g.fillStyle = "#fbf6ea"; g.beginPath(); g.arc(180, 180, 172, 0, 7); g.fill();
  g.fillStyle = disc; g.beginPath(); g.arc(180, 180, 160, 0, 7); g.fill();
  g.fillStyle = "rgba(255,255,255,.22)"; g.beginPath(); g.arc(132, 128, 52, 0, 7); g.fill();
  g.strokeStyle = level === 3 ? "#3a0808" : "#7a4a00"; g.fillStyle = g.strokeStyle; g.lineCap = "round"; g.lineWidth = 11;
  if (level === 1) { g.beginPath(); g.arc(128, 190, 24, 0.15 * Math.PI, 0.85 * Math.PI); g.moveTo(256, 190); g.arc(232, 190, 24, 0.15 * Math.PI, 0.85 * Math.PI); g.stroke(); }
  else { g.beginPath(); g.arc(130, 192, 14, 0, 7); g.arc(230, 192, 14, 0, 7); g.fill(); g.beginPath(); g.moveTo(88, 140); g.lineTo(160, 166); g.moveTo(272, 140); g.lineTo(200, 166); g.stroke(); }
  const p = paperCanvas(360, 360, "rgba(0,0,0,0)", 0.1); g.globalCompositeOperation = "source-atop"; g.globalAlpha = 0.4; g.drawImage(p, 0, 0);
  return c;
}
function sunRays(level) {
  const c = document.createElement("canvas"); c.width = c.height = 512; const g = c.getContext("2d"); const [, ray] = SUN[level];
  const N = 14, R = 150;
  for (const pass of [0, 1]) {
    g.fillStyle = pass ? ray : "#fbf6ea";
    for (let i = 0; i < N; i++) {
      const a = (i / N) * Math.PI * 2, len = (level === 1 ? 46 : (i % 2 ? 80 : 130)) + (pass ? 0 : 8), w = (level === 1 ? 22 : 30) + (pass ? 0 : 8);
      g.save(); g.translate(256, 256); g.rotate(a);
      g.beginPath();
      if (level === 1) g.arc(R + 34, 0, w / 2, 0, 7);
      else { g.moveTo(R - 10, -w / 2); g.lineTo(R + len, 0); g.lineTo(R - 10, w / 2); }
      g.fill(); g.restore();
    }
  }
  return c;
}

// ---- spring folds (after Papertrails' fold model): snap up, overshoot, quiver; fold down softly, tiny bounce --
const FOLD = { k: 62, c: 5, flutterHz: 4.5, z: 0.04, drag: 3.5, kd: 10, cd: 4.5, pull: 5, rest: 0.25, minBounce: 0.5, step: 1 / 240, stagger: 0.34 };
const flaps = [];
function flap(obj, { axis = "x", sign = -1, delay = 0, size = 0.5 } = {}) {
  const hinge = new THREE.Group(); hinge.add(obj);
  const f = { hinge, axis, sign, p: 0, v: 0, target: 0, mode: "rest", delay, wait: 0, fs: THREE.MathUtils.lerp(1.14, 0.88, THREE.MathUtils.clamp((size - 0.12) / 0.58, 0, 1)) };
  flaps.push(f); apply(f); return f;
}
function apply(f) { const a = (Math.PI / 2) * 0.985 * (1 - f.p) * f.sign; f.hinge.rotation[f.axis] = a; f.hinge.visible = f.p > 0.002 || f.target > 0; }
function setTarget(f, t, extraDelay = 0) { f.target = t; f.wait = f.delay * FOLD.stagger + extraDelay; f.mode = t ? "rise" : "fall"; if (!t && f.p > 0.99) f.v = 1.2; f.started = false; }
function stepFlap(f, dt) {
  if (f.wait > 0) { f.wait -= dt; return; }
  if (!f.started) { f.started = true; paperSound(f.target ? 1 : 0.7); }
  const s = f.fs;
  let a = 0;
  if (f.mode === "rise") {
    a = FOLD.k * s * s * (1 - f.p) - FOLD.c * s * f.v;
    if (f.p >= 1 && f.v > 0) f.mode = "locked";
  } else if (f.mode === "locked") {
    const w = 2 * Math.PI * FOLD.flutterHz;
    a = -w * w * (f.p - 1) - (2 * FOLD.z * w + FOLD.drag * Math.abs(f.v)) * f.v - Math.sign(f.v) * 2.2 * (Math.abs(f.p - 1) < 0.02 ? 1 : 0);
  } else if (f.mode === "fall") {
    a = -FOLD.kd * s * s * f.p - FOLD.cd * s * f.v - FOLD.pull;
  } else return;
  f.v += a * dt; f.p += f.v * dt;
  if (f.mode === "fall" && f.p <= 0) {
    if (-f.v > FOLD.minBounce) { f.p = 0; f.v = -f.v * FOLD.rest; } else { f.p = 0; f.v = 0; f.mode = "rest"; }
  }
  if (f.mode === "locked" && Math.abs(f.p - 1) < 0.0015 && Math.abs(f.v) < 0.02) { f.p = 1; f.v = 0; f.mode = "rest"; }
}

// ---- a procedural paper sound: a brush of noise plus a few crackle grains (Web Audio, made per event) ----
let ac = null, soundOn = false;
let lastSound = -1;
function paperSound(strength) {
  if (!soundOn) return;
  ac ||= new AudioContext();
  if (ac.currentTime - lastSound < 0.55) return; lastSound = ac.currentTime;        // one sound per gesture, then quiet
  const n = Math.floor(ac.sampleRate * 0.18), buf = ac.createBuffer(1, n, ac.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < n; i++) { const env = Math.exp(-i / (n * 0.22)); d[i] = (Math.random() * 2 - 1) * env * 0.35; }
  for (let k = 0; k < 18; k++) { const at = Math.floor(Math.random() * n * 0.6), len = 20 + Math.random() * 60; for (let i = 0; i < len && at + i < n; i++) d[at + i] += (Math.random() * 2 - 1) * (1 - i / len) * 0.25; }
  const src = ac.createBufferSource(); src.buffer = buf; src.playbackRate.value = 0.45 + Math.random() * 0.29;
  const bp = ac.createBiquadFilter(); bp.type = "lowpass"; bp.frequency.value = 1620; bp.Q.value = 0.5;
  const gn = ac.createGain(); gn.gain.value = 0.13 * strength;
  src.connect(bp).connect(gn).connect(ac.destination); src.start();
}

// ---- renderer, camera, lights, post -------------------------------------------------------------------------
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
// Sharpness: at most 1.5 device pixels per CSS pixel (a retina screen at 2 drew 1.8x the pixels for a picture that is
// soft on purpose: tilt-shift blur, paper grain). If the picture still cannot keep up, it drops once to 1 (Dec 10).
let pxRatio = Math.min(window.devicePixelRatio || 1, 1.5);
renderer.setPixelRatio(pxRatio);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.82;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene(); scene.background = new THREE.Color(PAL.umber);
const camera = new THREE.PerspectiveCamera(28, 16 / 9, 1, 200);
function placeCamera(cam, look, dist, pitchDeg, yawDeg) {
  const p = THREE.MathUtils.degToRad(pitchDeg), y = THREE.MathUtils.degToRad(yawDeg);
  cam.position.set(look.x + Math.sin(y) * Math.cos(p) * dist, look.y + Math.sin(p) * dist, look.z + Math.cos(y) * Math.cos(p) * dist);
  cam.lookAt(look);
}
const hemi = new THREE.HemisphereLight("#ffe9cc", "#b98858", 0.55); scene.add(hemi);
// Coloured shadows: in shadow the key is not cut to black but lets through a little light in the world's colour
// (papercraft look.md "shadow leak": warm amber on a warm ground by day, navy at night). Patched into every lit
// material's shader before it compiles.
const LEAK = { value: new THREE.Color() }, LEAK_DAY = "#a0602c", LEAK_NIGHT = "#2a3a8c", LEAK_K = 0.6;
const setLeak = (hex) => LEAK.value.set(hex).multiplyScalar(LEAK_K);
setLeak(LEAK_DAY);
const leakChunk = THREE.ShaderChunk.lights_fragment_begin.replace(
  /directLight\.color \*= \( directLight\.visible && receiveShadow \) \? (getShadow\( directionalShadowMap\[ i \][^;]*?\)) : 1\.0;/,
  "directLight.color *= ( directLight.visible && receiveShadow ) ? mix( shadowLeak, vec3( 1.0 ), $1 ) : vec3( 1.0 );");
function addLeak(mat) {
  if (!mat || mat.userData.leak || !mat.isMeshLambertMaterial) return; mat.userData.leak = true;
  mat.onBeforeCompile = (sh) => { sh.uniforms.shadowLeak = LEAK; sh.fragmentShader = "uniform vec3 shadowLeak;\n" + sh.fragmentShader.replace("#include <lights_fragment_begin>", leakChunk); };
  mat.customProgramCacheKey = () => "leak";
}
const key = new THREE.DirectionalLight("#ffd29c", 3); key.castShadow = true;
key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02; key.shadow.radius = 6;
Object.assign(key.shadow.camera, { left: -11, right: 11, top: 9, bottom: -9, near: 1, far: 60 });
scene.add(key, key.target);
const fill = new THREE.DirectionalLight("#f3cfa6", 0.8); fill.position.set(14, 6, 6); scene.add(fill);
function placeKey(elDeg) { const el = THREE.MathUtils.degToRad(elDeg), az = THREE.MathUtils.degToRad(-58 - 18); key.position.set(Math.sin(az) * Math.cos(el) * 26, Math.sin(el) * 26, Math.cos(az) * Math.cos(el) * 26); key.target.position.set(0, 0, 0); }

const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const tiltH = new ShaderPass(HorizontalTiltShiftShader), tiltV = new ShaderPass(VerticalTiltShiftShader);
composer.addPass(tiltH); composer.addPass(tiltV);
composer.addPass(new OutputPass());
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, tint: { value: new THREE.Vector3(1.05, 0.96, 1) }, sat: { value: 0.92 }, contrast: { value: 1.08 }, vig: { value: 0.22 }, grain: { value: 0.03 }, time: { value: 0 } },
  vertexShader: "varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }",
  fragmentShader: `uniform sampler2D tDiffuse; uniform vec3 tint; uniform float sat, contrast, vig, grain, time; varying vec2 vUv;
    float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)) + time) * 43758.5453); }
    void main(){ vec3 c = texture2D(tDiffuse, vUv).rgb * tint; float l = dot(c, vec3(.2126,.7152,.0722));
      c = mix(vec3(l), c, sat); c = (c - .5) * contrast + .5; c += vec3(.03,.012,0.) * (1. - smoothstep(0., .35, l));   // warm lift in the shadows
      float d = distance(vUv, vec2(.5, .48)); c *= 1. - vig * smoothstep(.35, .85, d);
      c += (h(vUv * 1000.) - .5) * grain; gl_FragColor = vec4(clamp(c, 0., 1.), 1.); }`,
});
composer.addPass(grade);


// =========================================================================================================
// Paper theater: every piece faces the reader; depth comes only from layers and their shadows.
// The back page stands up, the floor page lies flat, the fold between them is the book's spine.
// =========================================================================================================
const world = new THREE.Group(); scene.add(world);
const table = new THREE.Mesh(new THREE.PlaneGeometry(80, 60), new THREE.MeshLambertMaterial({ map: tex(paperCanvas(512, 384, "#3b2416", 0.12)) }));
table.rotation.x = -Math.PI / 2; table.position.y = -0.42; table.receiveShadow = true; world.add(table);

const PAGE_W = 12.4, FLOOR_D = 5.6, BACK_Z = -2.9;
// the floor page, with a visible stack of page edges at the front (this is what says "book")
function floorCanvas() {
  const c = paperCanvas(1240, 560, PAL.kraft, 0.07), g = c.getContext("2d");
  g.fillStyle = "#e3c99e"; g.fillRect(0, 0, 1240, 120);                                     // the sidewalk behind the houses
  g.fillStyle = "#dcc092"; g.beginPath(); g.moveTo(250, 120); g.quadraticCurveTo(270, 260, 230, 560); g.lineTo(330, 560); g.quadraticCurveTo(340, 260, 330, 120); g.fill();   // a path to Rosa's door
  g.fillStyle = "rgba(90,58,40,.16)"; for (let i = 0; i < 220; i++) g.fillRect(rand() * 1240, 130 + rand() * 420, 3, 8);
  return c;
}
const floorMat = new THREE.MeshLambertMaterial({ map: tex(floorCanvas()), bumpMap: bumpTex, bumpScale: 0.5 });
const stackC = (() => { const c = document.createElement("canvas"); c.width = 1024; c.height = 64; const g = c.getContext("2d"); g.fillStyle = PAL.cut; g.fillRect(0, 0, 1024, 64); g.strokeStyle = "rgba(90,58,40,.22)"; for (let y = 4; y < 64; y += 5) { g.lineWidth = 1 + rand(); g.beginPath(); g.moveTo(0, y + rand()); g.lineTo(1024, y + rand()); g.stroke(); } return c; })();
const stackMat = new THREE.MeshLambertMaterial({ map: tex(stackC) });
const floor = new THREE.Mesh(new THREE.BoxGeometry(PAGE_W, 0.42, FLOOR_D), [stackMat, stackMat, floorMat, edgeMat, stackMat, edgeMat]);
floor.position.set(0, -0.21, BACK_Z + FLOOR_D / 2); floor.receiveShadow = true; world.add(floor);
const cover = new THREE.Mesh(new THREE.BoxGeometry(PAGE_W + 0.5, 0.08, FLOOR_D + 0.3), new THREE.MeshLambertMaterial({ color: "#6b3a26" }));
cover.position.set(0, -0.46, BACK_Z + FLOOR_D / 2 + 0.05); cover.receiveShadow = true; world.add(cover);

// ---- sky: the back page itself ---------------------------------------------------------------------------
const skyCanvas = document.createElement("canvas"); skyCanvas.width = 1240; skyCanvas.height = 600;
const skyTex = tex(skyCanvas);
// (Dec 11) the hottest days are a bright, white-hot midday, not a dark red that read as night
const SKY = { 0: ["#9fd0f0", "#f3f1e2"], 1: ["#a9cfe6", "#f5ead0"], 2: ["#e0905a", "#f6d29a"], 3: ["#e8743c", "#ffd49a"], 4: ["#f06a2c", "#ffe2a8"], night: ["#0b1430", "#2a3558"] };
function paintSky(level, night) {
  const g = skyCanvas.getContext("2d"), [top, bottom] = night ? SKY.night : SKY[level];
  const gr = g.createLinearGradient(0, 0, 0, 600); gr.addColorStop(0, top); gr.addColorStop(1, bottom); g.fillStyle = gr; g.fillRect(0, 0, 1240, 600);
  g.globalAlpha = 0.55; g.drawImage(paperCanvas(1240, 600, "rgba(0,0,0,0)", 0.12), 0, 0); g.globalAlpha = 1;
  if (night) { g.fillStyle = "rgba(255,255,255,.85)"; for (let i = 0; i < 60; i++) { g.beginPath(); g.arc(rand() * 1240, rand() * 420, 1 + rand() * 2.2, 0, 7); g.fill(); } }
  else if (level <= 1) { g.fillStyle = "rgba(255,255,255,.55)"; for (const [x, y, r] of [[160, 150, 36], [205, 138, 50], [258, 154, 34], [880, 110, 30], [922, 98, 42], [966, 112, 30]]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); } }
  skyTex.needsUpdate = true;
}
const backPage = new THREE.Mesh(new THREE.BoxGeometry(PAGE_W, 6.0, 0.12), [edgeMat, edgeMat, edgeMat, edgeMat, new THREE.MeshLambertMaterial({ map: skyTex, emissive: "#ffffff", emissiveMap: skyTex, emissiveIntensity: 0.25 }), edgeMat]);
backPage.geometry.translate(0, 3.0, 0); backPage.receiveShadow = true;
// ---- the heat in the sky: three torn strips of tinted paper glued in front of the back page, each a little further
// out, so the key light drops a thin shadow under every torn edge (a paper light box, not a painted gradient). They
// drift sideways at three speeds, slowly, like heat haze: the far one least (layered parallax). The torn edge repeats
// every page width, so a strip can slide forever. One set for each side of the back page.
const BANDS = [{ top: 3.8, z: 0.055, k: 0.3, v: 0.0035, n: [3, 5, 11] }, { top: 3.2, z: 0.1, k: 0.6, v: 0.006, n: [2, 7, 13] }, { top: 2.6, z: 0.145, k: 0.9, v: 0.0095, n: [4, 6, 9] }];
const mixHex = (a, b, k) => { const A = new THREE.Color(a), B = new THREE.Color(b); return "#" + A.lerp(B, k).getHexString(); };
function bandCanvas(b, col) {
  const W = 1240, H = Math.round(b.top * 100) + 60, c = document.createElement("canvas"); c.width = W; c.height = H; const g = c.getContext("2d");
  const edge = (x) => { const u = (x / W) * Math.PI * 2; let y = 44 + Math.sin(u * b.n[0] + b.k * 9) * 7 + Math.sin(u * b.n[1] + 1.3) * 4 + Math.sin(u * b.n[2] + b.top) * 2.2;
    const h = Math.sin((x % W) * 12.9898 + b.top * 78.233) * 43758.5453; return y + (h - Math.floor(h) - 0.5) * 2.4; };   // torn fibres: a little jitter on top of slow waves
  const path = () => { g.beginPath(); g.moveTo(0, H); for (let x = 0; x <= W; x += 3) g.lineTo(x, edge(x)); g.lineTo(W, H); g.closePath(); };
  // a soft shade on the layer behind, just above the tear (the strip stands a little off the page), then the strip:
  // a thin pale core where the paper tore, and the tinted face
  g.save(); g.shadowColor = "rgba(70,24,8,.42)"; g.shadowBlur = 16; g.shadowOffsetY = -3; g.fillStyle = col; path(); g.fill(); g.restore();
  const core = new THREE.Color(col).lerp(new THREE.Color("#fff3dc"), 0.55);
  g.fillStyle = "#" + core.getHexString(); path(); g.fill();
  g.save(); g.translate(0, 2.2); g.fillStyle = col; path(); g.fill(); g.restore();
  g.save(); g.globalCompositeOperation = "source-atop"; g.globalAlpha = 0.5; g.drawImage(paperCanvas(W, H, "rgba(0,0,0,0)", 0.14), 0, 0); g.restore();
  g.strokeStyle = "rgba(74,44,28,.28)"; g.lineWidth = 1.4; g.beginPath(); for (let x = 0; x <= W; x += 3) x ? g.lineTo(x, edge(x)) : g.moveTo(x, edge(x)); g.stroke();
  return c;
}
const skyBands = [];
for (const side of [1, -1]) BANDS.forEach((b, i) => {
  const c = bandCanvas(b, "#e8a070"), t = tex(c); t.wrapS = THREE.RepeatWrapping;
  const m = new THREE.MeshLambertMaterial({ map: t, transparent: true, depthWrite: false, alphaTest: 0.01, emissive: "#ffffff", emissiveMap: t, emissiveIntensity: 0.18 });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(PAGE_W - 0.02, c.height / 100).translate(0, c.height / 200, 0), m);
  mesh.position.z = side * (0.06 + b.z); if (side < 0) mesh.rotation.y = Math.PI;
  mesh.renderOrder = i; mesh.receiveShadow = true;
  backPage.add(mesh); skyBands.push({ mesh, b, i, side, phase: side < 0 ? 0.37 * (i + 1) : 0.21 * i });
});
function paintBands(level, night) {
  const [top, bottom] = night ? SKY.night : SKY[level];
  for (const sb of skyBands) {
    const col = night ? mixHex("#1b2850", "#3a4a78", sb.b.k) : mixHex(mixHex(top, bottom, 0.15), mixHex(bottom, "#fff0d0", 0.25), sb.b.k);
    const t = sb.mesh.material.map; const c = bandCanvas(sb.b, col); t.image = c; t.needsUpdate = true;
  }
}

// ---- shared builders ---------------------------------------------------------------------------------------
function wallCanvas(w, h, base, draw, ppu = 170) { const c = paperCanvas(Math.round(w * ppu), Math.round(h * ppu), base, 0.06); if (draw) draw(c.getContext("2d"), c.width, c.height); return c; }
const ink = (g, wpx) => { g.strokeStyle = "rgba(90,58,40,.55)"; g.lineWidth = Math.max(3, wpx / 260); };
// a card that is printed on the front and plain kraft on the back (what you see when a flap opens)
function slab(w, h, front, back = PAL.kraft, depth = 0.06) {
  const g = new THREE.BoxGeometry(w, h, depth); g.translate(0, h / 2, 0);
  const m = new THREE.Mesh(g, [edgeMat, edgeMat, edgeMat, edgeMat, printMat(front), new THREE.MeshLambertMaterial({ color: back, bumpMap: bumpTex, bumpScale: 0.5 })]);
  m.castShadow = m.receiveShadow = true; return m;
}
function tag(name, sub, w = 1.7) {   // a paper name tag on a little wooden stick
  const c = document.createElement("canvas"); c.width = Math.round(w * 300); c.height = 210; const g = c.getContext("2d");
  g.fillStyle = PAL.cut; g.beginPath(); g.roundRect(0, 0, c.width, 210, 18); g.fill();
  g.globalAlpha = 0.5; g.drawImage(paperCanvas(c.width, 210, "rgba(0,0,0,0)", 0.1), 0, 0); g.globalAlpha = 1;
  g.fillStyle = PAL.umber; g.font = "800 84px Inter, system-ui, sans-serif"; g.textBaseline = "top"; g.fillText(name, 28, 26);
  g.fillStyle = "#6b5040"; g.font = "600 50px Inter, system-ui, sans-serif"; g.fillText(sub, 28, 128);
  const grp = new THREE.Group();
  const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.4), new THREE.MeshLambertMaterial({ color: "#b48a5a" })); stick.position.y = 0.2; stick.castShadow = true;
  const card = slab(w, 0.62, c, PAL.cut, 0.03); card.position.y = 0.36;
  grp.add(stick, card); return grp;
}

// ---- layer 1: far mountains and the sun on its wire --------------------------------------------------------
function ridge(col, peaks, w, h) {
  const c = document.createElement("canvas"); c.width = 1240; c.height = 300; const g = c.getContext("2d");
  for (const [fill, off] of [[PAL.cut, 9], [col, 0]]) { g.fillStyle = fill; g.beginPath(); g.moveTo(0, 300); peaks.forEach(([x, y]) => g.lineTo(x, y - off)); g.lineTo(1240, 300); g.fill(); }
  g.globalCompositeOperation = "source-atop"; g.globalAlpha = 0.45; g.drawImage(paperCanvas(1240, 300, "rgba(0,0,0,0)", 0.12), 0, 0);
  return cutout(c, w, h);
}
// the sun, as on the 2D stage: its level is its colour, the shape of its rays (dots, petals, spikes) and its face
const SUNP = [{ disc: "#ffe58a", ray: "#ffd95a", face: "#7a4a00" }, { disc: "#ffd23f", ray: "#ffbf2e", face: "#7a4a00" }, { disc: "#ff9a2e", ray: "#ff7a1a", face: "#5a2400" },
  { disc: "#e4442c", ray: "#c3261c", face: "#3a0808" }, { disc: "#b3179b", ray: "#7d0f8f", face: "#2a0630" }];
function sunFaceC(level) {
  const S = SUNP[level], c = document.createElement("canvas"); c.width = c.height = 360; const g = c.getContext("2d");
  g.fillStyle = PAL.cut; g.beginPath(); g.arc(180, 180, 172, 0, 7); g.fill(); g.fillStyle = S.disc; g.beginPath(); g.arc(180, 180, 160, 0, 7); g.fill();
  g.fillStyle = "rgba(255,255,255,.22)"; g.beginPath(); g.arc(130, 126, 50, 0, 7); g.fill();
  g.strokeStyle = g.fillStyle = S.face; g.lineCap = "round"; g.lineWidth = 11;
  if (level <= 1) { g.beginPath(); g.arc(128, 190, 24, 0.15 * Math.PI, 0.85 * Math.PI); g.moveTo(256, 190); g.arc(232, 190, 24, 0.15 * Math.PI, 0.85 * Math.PI); g.stroke(); return c; }   // dozing
  if (level === 4) { g.beginPath(); g.ellipse(130, 196, 18, 10, 0, 0, 7); g.ellipse(230, 196, 18, 10, 0, 0, 7); g.fill(); }
  else { g.beginPath(); g.arc(130, 196, 14, 0, 7); g.arc(230, 196, 14, 0, 7); g.fill(); }
  if (level === 3) { g.beginPath(); g.moveTo(90, 144); g.lineTo(160, 170); g.moveTo(270, 144); g.lineTo(200, 170); g.stroke(); }                   // staring
  if (level === 4) { g.beginPath(); g.moveTo(84, 134); g.lineTo(162, 176); g.moveTo(276, 134); g.lineTo(198, 176); g.stroke(); }                   // glaring
  return c;
}
function sunRaysC(level) {
  const S = SUNP[level], c = document.createElement("canvas"); c.width = c.height = 512; const g = c.getContext("2d"), N = 14;
  for (const pass of [0, 1]) { g.fillStyle = pass ? S.ray : PAL.cut;
    for (let i = 0; i < N; i++) { const a = (i / N) * Math.PI * 2, e = pass ? 0 : 8; g.save(); g.translate(256, 256); g.rotate(a); g.beginPath();
      if (level <= 1) g.arc(190, 0, 14 + e / 2, 0, 7);
      else if (level === 2) g.ellipse(196, 0, 34 + e / 2, 15 + e / 2, 0, 0, 7);
      else { const L = (i % 2 ? 76 : 120) * (level === 4 ? 1.18 : 1); g.moveTo(146, -16 - e / 2); g.lineTo(150 + L + e, 0); g.lineTo(146, 16 + e / 2); }
      g.fill(); g.restore(); } }
  return c;
}
const sunGroup = new THREE.Group(), sunDisc = cutout(sunFaceC(3), 1.5, 1.5), sunRaysM = cutout(sunRaysC(3), 2.7, 2.7);
sunDisc.geometry.translate(0, -0.75, 0); sunRaysM.geometry.translate(0, -1.35, 0); sunRaysM.position.z = -0.03;
const raysPivot = new THREE.Group(); raysPivot.add(sunRaysM); sunGroup.add(raysPivot, sunDisc); sunGroup.position.y = 4.45;
const wire = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 4.45), new THREE.MeshLambertMaterial({ color: "#c9b38c" })); wire.position.set(0, 2.22, -0.06); wire.castShadow = true;
const sunStick = new THREE.Group(); sunStick.add(wire, sunGroup);

// ---- the houses ---------------------------------------------------------------------------------------------
function frontC(w, h, wall, draw) { return wallCanvas(w, h, wall, (g, cw, ch) => { const sx = cw / w, sy = ch / h; draw(g, (x) => (x + w / 2) * sx, (y) => ch - y * sy, sx, sy); }); }
function door(g, X, Y, sx, sy, x, w, h, col = "#6b4630") { g.fillStyle = col; g.fillRect(X(x), Y(h), w * sx, h * sy); g.fillStyle = "#f1e1bf"; g.beginPath(); g.arc(X(x + w * 0.8), Y(h * 0.5), 7, 0, 7); g.fill(); }
function win(g, X, Y, sx, sy, x, y, w, h, glass = "#a9d3f5") { g.fillStyle = glass; g.fillRect(X(x), Y(y + h), w * sx, h * sy); g.strokeStyle = PAL.cut; g.lineWidth = 9; g.strokeRect(X(x), Y(y + h), w * sx, h * sy); g.beginPath(); g.moveTo(X(x + w / 2), Y(y + h)); g.lineTo(X(x + w / 2), Y(y)); g.stroke(); }
function roofC(w, roof, col) { return wallCanvas(w, roof, col, (g, cw, ch) => { ink(g, cw); for (let k = 1; k < 4; k++) { const y = ch * k / 4, inset = (cw / 2) * (1 - k / 4); g.beginPath(); g.moveTo(cw / 2 - inset * 0.95 + 10, ch - y + ch / 4 - 6); g.lineTo(cw / 2 + inset * 0.95 - 10, ch - y + ch / 4 - 6); g.stroke(); } }); }
function gable(w, roof, col, depth = 0.07) { const s = new THREE.Shape(); s.moveTo(-w / 2, 0); s.lineTo(w / 2, 0); s.lineTo(0, roof); s.closePath();
  const geo = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: false }); geo.translate(0, 0, -depth / 2);
  const m = printMat(roofC(w, roof, col)); m.map.repeat.set(1 / w, 1 / roof); m.map.offset.set(0.5, 0);
  const mesh = new THREE.Mesh(geo, [m, edgeMat]); mesh.castShadow = mesh.receiveShadow = true; return mesh; }


const cactusC = (() => { const c = document.createElement("canvas"); c.width = 200; c.height = 300; const g = c.getContext("2d"); for (const [col, lw] of [[PAL.cut, 22], [PAL.pine, 0]]) { g.fillStyle = col; const o = lw / 2; g.beginPath(); g.roundRect(80 - o, 20 - o, 40 + lw, 280 + lw, 20 + o); g.roundRect(30 - o, 110 - o, 28 + lw, 90 + lw, 14 + o); g.roundRect(30 - o, 180 - o, 60 + lw, 26 + lw, 12 + o); g.roundRect(142 - o, 80 - o, 28 + lw, 100 + lw, 14 + o); g.roundRect(110 - o, 160 - o, 60 + lw, 26 + lw, 12 + o); g.fill(); } return c; })();


// =========================================================================================================
// Two pages: Rosa (a neighbor, a daughter in Chicago) and Walter (no one on file but his pharmacy).
// Every home is three thin layers: the room card at the back, the people in the middle, the front wall
// (with its roof) in front. The front wall folds down toward the reader to show the room.
// =========================================================================================================
const PAGES = { rosa: [], walter: [] }, COMMON = [];
let page = "rosa";
const stage = new THREE.Group(); stage.position.set(0, 0, BACK_Z); world.add(stage);       // turns around the middle of the back page
const SIDE = { rosa: new THREE.Group(), walter: new THREE.Group() };
SIDE.rosa.position.set(0, 0, -BACK_Z); stage.add(SIDE.rosa);
const backSide = new THREE.Group(); backSide.rotation.y = Math.PI; stage.add(backSide); SIDE.walter.position.set(0, 0, -BACK_Z); backSide.add(SIDE.walter);
function pop(list, obj, pos, opts = {}) { const f = flap(obj, opts); f.hinge.position.copy(pos); (list === PAGES.walter ? SIDE.walter : SIDE.rosa).add(f.hinge); list.push(f); f.list = list; f.home = pos.clone(); return f; }

function home({ w = 4.3, h = 2.7, roof = 1.35, roofCol, roofBackCol, wall, frontDraw, paint, mid }) {
  const back = new THREE.Group(), midG = new THREE.Group(), front = new THREE.Group();
  const rc = document.createElement("canvas"); rc.width = Math.round(w * 170); rc.height = Math.round(h * 170); const rt = tex(rc);
  const room = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.06).translate(0, h / 2, 0), [edgeMat, edgeMat, edgeMat, edgeMat, new THREE.MeshLambertMaterial({ map: rt, bumpMap: bumpTex, bumpScale: 0.4 }), edgeMat]);
  room.castShadow = room.receiveShadow = true; back.add(room);
  const rb = gable(w, roof, roofBackCol); rb.position.set(0, h, 0); back.add(rb);
  mid(midG);
  const rf = gable(w + 0.5, roof, roofCol); rf.position.set(0, h, 0.05); rf.castShadow = false; front.add(rf); /* its shadow would darken the room, which is the story */
  // The front wall is three strips that fold like an accordion (forward, back, forward) into a small stack in the
  // front yard, so it never lies across the street. The spring that drives it is the same as every other fold.
  const full = frontC(w, h, wall, frontDraw), d = 0.07, h3 = h / 3, panels = [];
  for (let i = 0; i < 3; i++) {
    const c = document.createElement("canvas"); c.width = full.width; c.height = Math.round(full.height / 3);
    c.getContext("2d").drawImage(full, 0, full.height - (i + 1) * c.height, full.width, c.height, 0, 0, c.width, c.height);
    const m = slab(w, h3, c, "#d8c4a2", d), g = new THREE.Group(); g.add(m); panels.push(g);
  }
  panels[1].children[0].position.z = d / 2; panels[1].position.set(0, h3, d / 2);   // pivots on the front face's top edge
  panels[2].children[0].position.z = -d / 2; panels[2].position.set(0, h3, d);
  panels[0].add(panels[1]); panels[1].add(panels[2]); front.add(panels[0]);
  const wallFlap = { hinge: new THREE.Group(), axis: "x", sign: 1, p: 1, v: 0, target: 1, mode: "rest", delay: 0, wait: 0, fs: 0.9,
    fold() { const a = (Math.PI / 2) * 0.985 * (1 - this.p); panels[0].rotation.x = a; panels[1].rotation.x = -2 * a; panels[2].rotation.x = 2 * a; } };
  flaps.push(wallFlap);
  return { back, mid: midG, front, wallFlap, repaint(hot, acBroken) { paint(rc.getContext("2d"), rc.width, rc.height, hot, acBroken); rt.needsUpdate = true; } };
}
function placeHome(list, hm, x, z, depth = 0.6) {
  const f = pop(list, hm.front, new THREE.Vector3(x, 0, z + depth), { delay: 0.45, size: 0.8 });
  hm.frontFlap = f;
  hm.inside = [pop(list, hm.back, new THREE.Vector3(x, 0, z), { delay: 2.2, size: 0.8 }), pop(list, hm.mid, new THREE.Vector3(x, 0, z + 0.3), { delay: 2.3, size: 0.4 })];
}
function roomBase(g, W, H, hot, cool, warm) {
  g.fillStyle = hot ? warm[0] : cool[0]; g.fillRect(0, 0, W, H);
  g.globalAlpha = 0.5; g.drawImage(paperCanvas(W, H, "rgba(0,0,0,0)", 0.1), 0, 0); g.globalAlpha = 1;
  g.fillStyle = hot ? warm[1] : cool[1]; g.fillRect(0, H * 0.72, W, H * 0.28);
}
function thermo(g, x, y, hot) { g.fillStyle = PAL.cut; g.beginPath(); g.roundRect(x, y, 26, 120, 13); g.fill(); g.fillStyle = hot ? "#c62a1c" : "#4f8fb6"; g.beginPath(); g.roundRect(x + 8, y + (hot ? 14 : 70), 10, hot ? 96 : 40, 5); g.fill(); g.beginPath(); g.arc(x + 13, y + 116, 14, 0, 7); g.fill(); }
function shelf(g, sx, sy, W, hot, glow = true) {
  if (hot && glow) { const gl = g.createRadialGradient(sx + 50, sy - 33, 6, sx + 50, sy - 33, 100); gl.addColorStop(0, "rgba(255,226,150,.9)"); gl.addColorStop(1, "rgba(255,200,120,0)"); g.fillStyle = gl; g.fillRect(sx - 60, sy - 160, 260, 200); }
  g.fillStyle = "#8a5a3c"; g.fillRect(sx - 14, sy, W * 0.25, 12);
  for (let i = 0; i < 5; i++) { const bx = sx + i * 34, risky = i < 3; g.fillStyle = PAL.cut; g.beginPath(); g.roundRect(bx - 3, sy - 66, 30, 68, 6); g.fill();
    g.fillStyle = risky && hot ? "#d9402c" : "#9fb0c4"; g.beginPath(); g.roundRect(bx, sy - 54, 24, 54, 5); g.fill(); g.fillStyle = "#f6efe2"; g.fillRect(bx + 2, sy - 64, 20, 11); g.fillRect(bx, sy - 38, 24, 16); }
}
function shapeCard(points, w, h, canvas, depth = 0.12) {
  const s = new THREE.Shape(); points.forEach(([x, y], i) => (i ? s.lineTo(x, y) : s.moveTo(x, y)));
  const geo = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: false }); const m = printMat(canvas); m.map.repeat.set(1 / w, 1 / h); m.map.offset.set(0.5, 0);
  const mesh = new THREE.Mesh(geo, [m, edgeMat]); mesh.castShadow = mesh.receiveShadow = true; return mesh;
}
const fanC = (() => { const c = document.createElement("canvas"); c.width = c.height = 120; const g = c.getContext("2d"); g.fillStyle = PAL.cut; g.beginPath(); g.moveTo(60, 116); g.arc(60, 116, 108, Math.PI * 1.2, Math.PI * 1.8); g.fill(); g.fillStyle = PAL.ochre; g.beginPath(); g.moveTo(60, 110); g.arc(60, 110, 98, Math.PI * 1.22, Math.PI * 1.78); g.fill(); g.strokeStyle = PAL.ink; g.lineWidth = 2; for (let k = 0; k < 7; k++) { const a = Math.PI * (1.25 + k * 0.08); g.beginPath(); g.moveTo(60, 110); g.lineTo(60 + Math.cos(a) * 96, 110 + Math.sin(a) * 96); g.stroke(); } return c; })();

// ---- Rosa's page --------------------------------------------------------------------------------------------
const people = [];   // { rig, base, hotAmp, calmAmp }
// Rosa and Walter show the heat on their faces: calm at Level 0-1, a flat mouth at 2, flushed and sweating at 3-4
const moodCards = {}; let mood = 0, elenaHat = false;
function paintMood(who) {
  const card = moodCards[who]; if (!card) return;
  card.material.map = tex(cutEdge(drawPerson(who, mood, { hat: who === "elena" && elenaHat }), { contact: true }));
  card.material.needsUpdate = true; card.customDepthMaterial = depthFor(card.material);
}
function setMood(l) {
  const m = l >= 3 ? 2 : l === 2 ? 1 : 0; if (m === mood) return; mood = m;
  for (const who of Object.keys(moodCards)) paintMood(who);
}
const rosaHome = home({ roofCol: PAL.terracotta, roofBackCol: "#9b4c33", wall: "#f3e6d2",
  frontDraw: (g, X, Y, sx, sy) => { door(g, X, Y, sx, sy, 0.55, 0.75, 1.65); win(g, X, Y, sx, sy, -1.65, 0.95, 1.25, 1.0); g.fillStyle = PAL.rose; g.fillRect(X(-1.75), Y(0.95), 1.45 * sx, 0.12 * sy); g.fillStyle = PAL.ink; g.font = `700 ${Math.round(0.2 * sy)}px Inter, system-ui, sans-serif`; g.textAlign = "center"; g.fillText("218", X(0.92), Y(1.85)); },
  paint: (g, W, H, hot, acBroken) => {
    roomBase(g, W, H, hot, ["#d6e5e6", "#c5d6d8"], ["#e88a6a", "#d4705a"]);
    g.fillStyle = hot ? "#f2a35e" : "#bfe0f3"; g.fillRect(W * 0.07, H * 0.16, W * 0.2, H * 0.34); g.strokeStyle = PAL.cut; g.lineWidth = 10; g.strokeRect(W * 0.07, H * 0.16, W * 0.2, H * 0.34);
    g.fillStyle = "#eef2f6"; g.beginPath(); g.roundRect(W * 0.36, H * 0.12, W * 0.3, H * 0.15, 10); g.fill(); ink(g, W); g.strokeRect(W * 0.36 + 6, H * 0.12 + 6, W * 0.3 - 12, H * 0.15 - 12); g.beginPath(); g.moveTo(W * 0.38, H * 0.23); g.lineTo(W * 0.64, H * 0.23); g.stroke();
    if (acBroken) { g.fillStyle = "#c62a1c"; g.beginPath(); g.arc(W * 0.66, H * 0.12, 22, 0, 7); g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 6; g.beginPath(); g.moveTo(W * 0.66 - 9, H * 0.12 - 9); g.lineTo(W * 0.66 + 9, H * 0.12 + 9); g.moveTo(W * 0.66 + 9, H * 0.12 - 9); g.lineTo(W * 0.66 - 9, H * 0.12 + 9); g.stroke(); }
    else { g.strokeStyle = "rgba(90,140,180,.7)"; g.lineWidth = 4; for (let k = 0; k < 3; k++) { g.beginPath(); g.moveTo(W * (0.42 + k * 0.08), H * 0.3); g.quadraticCurveTo(W * (0.44 + k * 0.08), H * 0.36, W * (0.42 + k * 0.08), H * 0.42); g.stroke(); } }
    shelf(g, W * 0.72, H * 0.4, W, hot, false); thermo(g, W * 0.3, H * 0.36, hot);
  },
  mid: (m) => {
    const sofaC = wallCanvas(1.7, 0.85, "#a56b52", (g, w, h) => { ink(g, w); g.beginPath(); g.moveTo(18, h * 0.5); g.lineTo(w - 18, h * 0.5); g.stroke(); });
    const sofa = shapeCard([[-0.85, 0], [0.85, 0], [0.85, 0.85], [0.62, 0.85], [0.62, 0.48], [-0.62, 0.48], [-0.62, 0.85], [-0.85, 0.85]], 1.7, 0.85, sofaC); sofa.position.set(-0.45, 0, -0.07); m.add(sofa);
    const rig = new THREE.Group(); rig.add(cutout(drawPerson("rosa"), 0.72, 1.44, { stand: true })); moodCards.rosa = rig.children[0];
    const f = cutout(fanC, 0.4, 0.4); f.position.set(0.3, 0.72, 0.05); rig.add(f); rig.userData.fan = f;
    rig.position.set(-0.45, 0.04, 0.1); m.add(rig); people.push({ rig, y: 0.04, hot: 0.045, calm: 0.018 });
  } });
placeHome(PAGES.rosa, rosaHome, -2.35, -1.05);
// Help is coming (Elena called 911): red and blue lights wash over the front of Rosa's house, taking turns.
// Then a paper ambulance is pushed in along the street, like a pull-tab in a pop-up book, and stops between the two
// houses (Rosa's door and room stay in view). The scene ends there: help has arrived, Elena is with her.
const sirens = [new THREE.PointLight("#ff2a2a", 0, 7, 1.2), new THREE.PointLight("#fff1dc", 0, 7, 1.2)];   // an ambulance's lights are red and white; the police's are red and blue
sirens[0].position.set(-3.6, 1.7, 1.2); sirens[1].position.set(-1.1, 1.7, 1.2); SIDE.rosa.add(...sirens);
let siren = false, sirenLevel = 0, sirenSince = -1;
function drawAmbulance() {
  const c = document.createElement("canvas"); c.width = 600; c.height = 330; const g = c.getContext("2d");
  const ink = PAL.ink, body = "#fbf6ea";
  g.lineJoin = "round"; g.lineCap = "round"; g.strokeStyle = ink;
  const shape = (draw, fill, w = 7) => { g.beginPath(); draw(); g.fillStyle = fill; g.fill(); g.lineWidth = w; g.stroke(); };
  shape(() => g.roundRect(262, 38, 140, 14, 5), "#8a7a68", 4);                                                             // the light bar's base (its two lamps are paper flaps)
  shape(() => g.roundRect(196, 48, 380, 194, 16), body);                                                                   // the box
  shape(() => { g.moveTo(196, 242); g.lineTo(30, 242); g.lineTo(30, 170); g.lineTo(82, 96); g.lineTo(196, 96); g.closePath(); }, body);   // the cab, to the left
  shape(() => { g.moveTo(98, 112); g.lineTo(176, 112); g.lineTo(176, 166); g.lineTo(62, 166); g.closePath(); }, "#a9d3f5", 5);            // its window
  g.fillStyle = "#d9402c"; g.fillRect(34, 192, 538, 22);                                                                    // the stripe
  g.fillStyle = "#d9402c"; g.fillRect(232, 86, 24, 78); g.fillRect(205, 113, 78, 24);                                      // a plain cross
  g.fillStyle = "#b5321f"; g.font = "800 40px Inter, system-ui, sans-serif"; g.textBaseline = "middle"; g.fillText("AMBULANCE", 304, 126);
  for (const x of [118, 470]) { shape(() => g.arc(x, 252, 50, Math.PI, 0), "#5a4436", 5); }                                 // wheel arches (the wheels turn: own pieces)
  return c;
}
const AMB_AT = [0.8, 1.66], AMB_FROM = 7.8;                 // where it stops, and where it comes from (the town side)
// A vehicle is a pop-up piece riding a tab in a slot cut along the street: a card body three sheets thick (the kraft
// shows along its top and its cut edge), paper wheels on pins that turn as it rolls, and two little lamp flaps on the
// roof that stand up and fold down in turn. It rocks a little on the paper as it goes and nods once when it stops.
function wheelC(hub) {
  const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d");
  g.fillStyle = PAL.cut; g.beginPath(); g.arc(64, 64, 62, 0, 7); g.fill();
  g.fillStyle = "#3a2a22"; g.beginPath(); g.arc(64, 64, 56, 0, 7); g.fill();
  g.fillStyle = hub; g.beginPath(); g.arc(64, 64, 24, 0, 7); g.fill();
  g.strokeStyle = "#3a2a22"; g.lineWidth = 6; for (let k = 0; k < 3; k++) { const a = k * 2.094; g.beginPath(); g.moveTo(64, 64); g.lineTo(64 + Math.cos(a) * 22, 64 + Math.sin(a) * 22); g.stroke(); }
  g.fillStyle = "#c9b38c"; g.beginPath(); g.arc(64, 64, 6, 0, 7); g.fill();                           // the brass pin
  return c;
}
function lampC(col) { const c = document.createElement("canvas"); c.width = 96; c.height = 56; const g = c.getContext("2d"); g.fillStyle = PAL.cut; g.beginPath(); g.roundRect(2, 2, 92, 52, 14); g.fill(); g.fillStyle = col; g.beginPath(); g.roundRect(8, 8, 80, 40, 10); g.fill(); g.fillStyle = "rgba(255,255,255,.35)"; g.beginPath(); g.roundRect(16, 12, 30, 10, 5); g.fill(); return c; }
function vehicle(body, cw, ch, w, h, wheels, lamps) {
  const s = w / cw, X = (px) => (px - cw / 2) * s, Y = (py) => (ch - py) * s;
  const grp = new THREE.Group(), rock = new THREE.Group(); grp.add(rock);
  const front = cutout(body, w, h); rock.add(front);
  for (const dz of [-0.03, -0.06]) {                                       // the sheets behind: kraft, seen along the top
    const m = new THREE.Mesh(front.geometry, new THREE.MeshLambertMaterial({ map: front.material.map, color: "#b98f62", alphaTest: 0.5 }));
    m.position.z = dz; m.castShadow = true; m.customDepthMaterial = front.customDepthMaterial; rock.add(m);
  }
  const spin = wheels.map(([px, py, r, hub]) => { const wh = cutout(wheelC(hub), r * 2 * s, r * 2 * s); wh.geometry.translate(0, -r * s, 0); wh.position.set(X(px), Y(py), 0.025); rock.add(wh); return { m: wh, r: r * s }; });
  const flaps = lamps.map(([px, py, col]) => { const piv = new THREE.Group(); const l = cutout(lampC(col), 0.27, 0.16); piv.add(l); piv.position.set(X(px), Y(py), 0.04); rock.add(piv); return piv; });
  const tab = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.012, 0.16), new THREE.MeshLambertMaterial({ color: "#c9a57d" }));   // the tab it rides on, in the slot
  tab.position.set(0, 0.006, -0.06); tab.receiveShadow = true; grp.add(tab);
  return { grp, rock, spin, flaps, x: AMB_FROM, since: -1, stopAt: -1 };
}
// drive one vehicle: k is how far in (0..1), e the eased position
function driveVehicle(v, on, since, flip) {
  if (!on) { v.since = -1; v.stopAt = -1; return; }
  const k = calm() ? 1 : THREE.MathUtils.clamp((t - since - (SHOTS ? 1.1 : 0)) / (SHOTS ? 4.4 : 2.8), 0, 1), e = 1 - Math.pow(1 - k, 3);
  const x = AMB_FROM + (AMB_AT[0] - AMB_FROM) * e, dx = x - v.x; v.x = x;
  v.grp.position.set(x, 0, AMB_AT[1]);
  for (const w of v.spin) w.m.rotation.z -= dx / w.r;                      // rolling: it turns as far as it has gone
  if (k >= 1 && v.stopAt < 0) v.stopAt = t;
  const after = v.stopAt < 0 ? 0 : t - v.stopAt;
  // on the way: a little rock on the paper; at the stop: one nod forward (toward Rosa's side), then still
  v.rock.rotation.z = k < 1 ? Math.sin(t * 17) * 0.012 + 0.025 * (1 - k) : calm() ? 0 : 0.07 * Math.exp(-after * 4.2) * Math.sin(after * 13);
  v.rock.position.y = k < 1 ? Math.abs(Math.sin(t * 22)) * 0.01 : 0;
  v.flaps.forEach((f, i) => { const up = calm() ? 1 : flip === (i === 0); f.rotation.x += ((up ? 0 : -Math.PI * 0.46) - f.rotation.x) * 0.35; });
}
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const amb = vehicle(drawAmbulance(), 600, 330, 2.9, 1.595, [[118, 252, 44, "#d8cdb8"], [470, 252, 44, "#d8cdb8"]], [[298, 40, "#e8452f"], [366, 40, "#fbf6ea"]]);
const ambulance = amb.grp;
const ambLights = [new THREE.PointLight("#ff2a2a", 0, 4, 1.5), new THREE.PointLight("#fff1dc", 0, 4, 1.5)];
ambLights[0].position.set(0.05, 1.75, 0.35); ambLights[1].position.set(0.45, 1.75, 0.35); ambulance.add(...ambLights);
ambulance.visible = false; SIDE.rosa.add(ambulance);
// the slot the vehicles ride in, cut along the street, with the end of its tab poking out at the page's edge
const slotC = (() => { const c = document.createElement("canvas"); c.width = 1024; c.height = 16; const g = c.getContext("2d"); g.fillStyle = "#cdb48e"; g.fillRect(0, 0, 1024, 16); g.fillStyle = "#2a1a12"; g.fillRect(0, 3, 1024, 8); g.fillStyle = "rgba(255,248,230,.9)"; g.fillRect(0, 11, 1024, 2.5); return c; })();
const slot = new THREE.Mesh(new THREE.PlaneGeometry(PAGE_W / 2 - AMB_AT[0] + 0.6, 0.1).rotateX(-Math.PI / 2), new THREE.MeshLambertMaterial({ map: tex(slotC) }));
slot.position.set((AMB_AT[0] - 0.6 + PAGE_W / 2) / 2, 0.004, AMB_AT[1] - 0.05); slot.receiveShadow = true; SIDE.rosa.add(slot);
const pullTab = new THREE.Group(); pullTab.position.set(PAGE_W / 2, 0.006, AMB_AT[1] - 0.05); SIDE.rosa.add(pullTab);
const pullC = (() => { const c = document.createElement("canvas"); c.width = 128; c.height = 64; const g = c.getContext("2d"); g.fillStyle = PAL.cut; g.beginPath(); g.roundRect(0, 0, 128, 64, [0, 22, 22, 0]); g.fill(); g.fillStyle = "#d9a441"; g.beginPath(); g.roundRect(0, 6, 120, 52, [0, 18, 18, 0]); g.fill(); g.fillStyle = "rgba(90,58,40,.5)"; g.beginPath(); g.arc(96, 32, 8, 0, 7); g.fill(); return c; })();
const pullM = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.012, 0.22).translate(0.2, 0, 0), [edgeMat, edgeMat, new THREE.MeshLambertMaterial({ map: tex(pullC) }), edgeMat, edgeMat, edgeMat]);
pullM.castShadow = true; pullTab.add(pullM);
// Dana has asked Mesa police to check on her mom: red and blue lights wash over Rosa's house, like the ambulance's.
const farLights = [new THREE.PointLight("#ff2a2a", 0, 7, 1.3), new THREE.PointLight("#2a63ff", 0, 7, 1.3)];
farLights[0].position.set(-3.6, 1.7, 1.2); farLights[1].position.set(-1.1, 1.7, 1.2);   // like the ambulance's, on the front of Rosa's house SIDE.rosa.add(...farLights);
let farLevel = 0, policeOn = false;
function drawPoliceCar() {
  const c = document.createElement("canvas"); c.width = 520; c.height = 260; const g = c.getContext("2d");
  const ink = PAL.ink;
  g.lineJoin = "round"; g.lineCap = "round"; g.strokeStyle = ink;
  const shape = (draw, fill, w = 7) => { g.beginPath(); draw(); g.fillStyle = fill; g.fill(); g.lineWidth = w; g.stroke(); };
  shape(() => g.roundRect(208, 40, 110, 12, 5), "#5b6676", 4);                                                             // the light bar's base
  shape(() => { g.moveTo(130, 110); g.lineTo(170, 48); g.lineTo(356, 48); g.lineTo(404, 110); g.closePath(); }, "#f7f3ea");     // the cabin
  shape(() => { g.moveTo(160, 104); g.lineTo(186, 62); g.lineTo(254, 62); g.lineTo(254, 104); g.closePath(); }, "#a9d3f5", 5);  // windows
  shape(() => { g.moveTo(274, 104); g.lineTo(274, 62); g.lineTo(340, 62); g.lineTo(374, 104); g.closePath(); }, "#a9d3f5", 5);
  shape(() => g.roundRect(26, 104, 470, 96, 22), "#f7f3ea");                                                                   // the body
  g.fillStyle = "#24303f"; g.fillRect(30, 108, 112, 88); g.fillRect(380, 108, 112, 88);                                       // dark ends
  g.fillStyle = "#24303f"; g.font = "800 40px Inter, system-ui, sans-serif"; g.textBaseline = "middle"; g.textAlign = "center"; g.fillText("POLICE", 262, 152);
  for (const x of [118, 404]) { shape(() => g.arc(x, 204, 44, Math.PI, 0), "#1b2230", 5); }
  return c;
}
// The police car comes in the same way as the ambulance and stops in the same place (the user's call, Dec 6).
const cop = vehicle(drawPoliceCar(), 520, 260, 2.9, 1.45, [[118, 204, 38, "#c9d2de"], [404, 204, 38, "#c9d2de"]], [[237, 38, "#e8452f"], [289, 38, "#3d6fe0"]]);
const policeCar = cop.grp;
const copLights = [new THREE.PointLight("#ff2a2a", 0, 4, 1.5), new THREE.PointLight("#2a63ff", 0, 4, 1.5)];
copLights[0].position.set(-0.15, 1.5, 0.35); copLights[1].position.set(0.25, 1.5, 0.35); policeCar.add(...copLights);
policeCar.position.set(AMB_FROM, 0, AMB_AT[1]); policeCar.visible = false; SIDE.rosa.add(policeCar);
let policeSince = -1;
// Rosa's medicines: the shelf is its own thin card in front of the room, and a warm glow sits BEHIND it, centred on
// the three risky bottles, so the bottles stay crisp (a glow in front washed them out and went grey in the dark).
const PX = 170, RW = Math.round(4.3 * PX), RH = Math.round(2.7 * PX), SX = RW * 0.72, SY = RH * 0.4;
const shelfC = document.createElement("canvas"); shelfC.width = 220; shelfC.height = 84; const shelfTex = tex(shelfC);
function paintShelf(hot) { const c = document.createElement("canvas"); c.width = 220; c.height = 84; shelf(c.getContext("2d"), 20, 70, RW, hot, false); const g = shelfC.getContext("2d"); g.clearRect(0, 0, 220, 84); g.drawImage(cutEdge(c), 0, 0); shelfTex.needsUpdate = true; }
paintShelf(false);
const shelfCard = new THREE.Mesh(new THREE.PlaneGeometry(220 / PX, 84 / PX), new THREE.MeshLambertMaterial({ map: shelfTex, transparent: true, alphaTest: 0.05 }));
shelfCard.position.set((SX - 20 + 110) / PX - 2.15, 2.7 - (SY - 70 + 42) / PX, 0.075); rosaHome.back.add(shelfCard);
const glowTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d"); const gr = g.createRadialGradient(64, 64, 2, 64, 64, 62); gr.addColorStop(0, "rgba(255,196,96,1)"); gr.addColorStop(0.45, "rgba(255,150,60,.55)"); gr.addColorStop(1, "rgba(255,120,40,0)"); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
const medGlow = new THREE.Mesh(new THREE.PlaneGeometry(1.15, 0.9), new THREE.MeshBasicMaterial({ map: glowTex, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
medGlow.position.set((SX + 50) / PX - 2.15, 2.7 - (SY - 33) / PX, 0.06); rosaHome.back.add(medGlow);
function simpleHouse(w, h, roofH, wall, roofCol, draw) {
  const g = new THREE.Group();
  const body = slab(w, h, frontC(w, h, wall, draw), PAL.kraft, 0.08); body.material[4].color.set("#cdbfae"); g.add(body);
  if (roofH > 0) { const r = gable(w + 0.36, roofH, roofCol); r.material[0].color.set("#cdbfae"); r.position.y = h; g.add(r); }
  return g;
}
const pharmacyFront = (w, h) => (g, X, Y, sx, sy) => { door(g, X, Y, sx, sy, -w * 0.15, w * 0.29, h * 0.55, "#5d7f8f"); win(g, X, Y, sx, sy, w * 0.2, h * 0.27, w * 0.27, h * 0.34);
  g.fillStyle = PAL.pine; g.fillRect(X(-w / 2), Y(h), w * sx, h * 0.23 * sy); g.fillStyle = "#fff"; g.font = `800 ${Math.round(h * 0.14 * sy)}px Inter, system-ui, sans-serif`; g.textAlign = "center"; g.fillText("PHARMACY", X(0), Y(h * 0.83)); };
const elenaHouse = simpleHouse(2.6, 1.9, 1.0, "#e6dac6", "#7d6450", (g, X, Y, sx, sy) => { door(g, X, Y, sx, sy, 0.35, 0.55, 1.15); win(g, X, Y, sx, sy, -1.05, 0.75, 0.8, 0.65); });
pop(PAGES.rosa, elenaHouse, new THREE.Vector3(1.9, 0, -1.05), { delay: 0.6, size: 0.5 });
// Rosa's ending (PRD 0.8.3): Elena's window glows cool once Rosa is inside with her
const coolGlow = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.65), new THREE.MeshBasicMaterial({ color: "#8fd3ff", transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
coolGlow.position.set(-0.65, 1.075, 0.06); elenaHouse.add(coolGlow);
const rxRosa = simpleHouse(2.4, 2.2, 0, "#f4f6f9", "#fff", pharmacyFront(2.4, 2.2));
pop(PAGES.rosa, rxRosa, new THREE.Vector3(4.6, 0, -1.6), { delay: 0.75, size: 0.5 });
pop(PAGES.rosa, cutout(cactusC, 0.75, 1.12, { stand: true }), new THREE.Vector3(5.8, 0, 0.3), { delay: 0.1, size: 0.2 });

// ---- Mesa yards: a palo verde tree (two printed planes slotted at 90 deg), agaves, rocks, low block walls ---------
const agaveC = (() => { const c = document.createElement("canvas"); c.width = 220; c.height = 170; const g = c.getContext("2d");
  const leaves = [-1.25, -0.8, -0.4, 0, 0.4, 0.8, 1.25];
  for (const [col, grow] of [[PAL.cut, 9], [null, 0]]) for (const a of leaves) {
    const len = 125 - Math.abs(a) * 30, ang = -Math.PI / 2 + a, ex = 110 + Math.cos(ang) * len, ey = 165 + Math.sin(ang) * len, nx = Math.cos(ang + Math.PI / 2), ny = Math.sin(ang + Math.PI / 2);
    g.fillStyle = col || (Math.abs(a) > 0.6 ? "#5f8a7c" : "#77a090"); g.beginPath(); g.moveTo(110 - nx * (15 + grow), 165 - ny * (15 + grow)); g.quadraticCurveTo(110 + Math.cos(ang) * len * 0.55 - nx * (20 + grow), 165 + Math.sin(ang) * len * 0.55 - ny * (20 + grow), ex, ey);
    g.quadraticCurveTo(110 + Math.cos(ang) * len * 0.55 + nx * (20 + grow), 165 + Math.sin(ang) * len * 0.55 + ny * (20 + grow), 110 + nx * (15 + grow), 165 + ny * (15 + grow)); g.fill();
    if (!col) { g.strokeStyle = "#b7d0bf"; g.lineWidth = 4; g.beginPath(); g.moveTo(110, 160); g.lineTo(110 + Math.cos(ang) * len * 0.7, 165 + Math.sin(ang) * len * 0.7); g.stroke(); }
  } return c; })();
const rocksC = (() => { const c = document.createElement("canvas"); c.width = 240; c.height = 120; const g = c.getContext("2d");
  const blobs = [[70, 78, 58, 38, "#a58c74"], [150, 86, 48, 30, "#8f7763"], [195, 96, 30, 20, "#b49a80"]];
  for (const [x, y, rx, ry] of blobs) { g.fillStyle = PAL.cut; g.beginPath(); g.ellipse(x, y, rx + 8, ry + 8, 0, Math.PI, 0); g.lineTo(x + rx + 8, 118); g.lineTo(x - rx - 8, 118); g.fill(); }
  for (const [x, y, rx, ry, col] of blobs) { g.fillStyle = col; g.beginPath(); g.ellipse(x, y, rx, ry, 0, Math.PI, 0); g.lineTo(x + rx, 112); g.lineTo(x - rx, 112); g.fill(); g.fillStyle = "rgba(255,240,215,.35)"; g.beginPath(); g.ellipse(x - rx * 0.3, y - ry * 0.45, rx * 0.45, ry * 0.3, -0.3, 0, 7); g.fill(); }
  return c; })();
const treeC = (() => { const c = document.createElement("canvas"); c.width = 360; c.height = 400; const g = c.getContext("2d");
  // an airy crown: many small lobes with gaps (a palo verde is light and open, not a ball), on green branches
  const lobes = []; let sd = 5; const r1 = () => ((sd = (sd * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 34; i++) { const a = r1() * 6.28, d = Math.sqrt(r1()); lobes.push([180 + Math.cos(a) * d * 140, 140 + Math.sin(a) * d * 85, 20 + r1() * 16]); }
  const trunk = (col, w) => { g.strokeStyle = col; g.lineCap = "round"; g.lineJoin = "round"; g.lineWidth = w; g.beginPath(); g.moveTo(180, 396); g.lineTo(176, 270); g.lineTo(95, 160);
    g.moveTo(176, 270); g.lineTo(265, 150); g.moveTo(178, 310); g.lineTo(150, 190); g.moveTo(176, 285); g.lineTo(215, 120); g.stroke(); };
  g.fillStyle = PAL.cut; for (const [x, y, r] of lobes) { g.beginPath(); g.arc(x, y, r + 8, 0, 7); g.fill(); } trunk(PAL.cut, 34);
  trunk("#7f9e52", 16);
  for (const [x, y, r] of lobes) { g.fillStyle = "#b5c36c"; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.fillStyle = "#d2d88c"; g.beginPath(); g.arc(x - r * 0.3, y - r * 0.3, r * 0.5, 0, 7); g.fill(); }
  g.fillStyle = "#e8cc4c"; for (let i = 0; i < 22; i++) { const [x, y, r] = lobes[i]; g.beginPath(); g.arc(x + r * 0.3, y + r * 0.2, 5.5, 0, 7); g.fill(); }
  return c; })();
function paloVerde() {                                    // a slotted cross: the main plane ~24 deg off facing the camera
  const g = new THREE.Group();
  for (const r of [0.42, 0.42 - Math.PI / 2]) { const m = cutout(treeC, 1.75, 1.95); m.rotation.y = r; g.add(m); }
  return g;
}
const blockC = (w) => wallCanvas(w, 0.3, "#d6b088", (g, cw, ch) => { g.strokeStyle = "rgba(122,84,56,.45)"; g.lineWidth = 3; for (const y of [ch / 2]) { g.beginPath(); g.moveTo(0, y); g.lineTo(cw, y); g.stroke(); }
  for (let r = 0; r < 2; r++) for (let x = (r ? 40 : 0); x < cw; x += 80) { g.beginPath(); g.moveTo(x, r * ch / 2); g.lineTo(x, (r + 1) * ch / 2); g.stroke(); }
  g.fillStyle = "#e6c69e"; g.fillRect(0, 0, cw, 8); });
function lowWall(list, x0, x1, z) { const w = x1 - x0; pop(list, slab(w, 0.3, blockC(w), "#c9a57d", 0.09), new THREE.Vector3((x0 + x1) / 2, 0, z), { delay: 0.12, size: 0.3 }); }
function yards(list, { tree, agaves, rocks, walls }) {
  pop(list, paloVerde(), new THREE.Vector3(...tree), { delay: 0.35, size: 0.5 });
  for (const [x, z, sz] of agaves) pop(list, cutout(agaveC, 0.62 * sz, 0.48 * sz, { stand: true }), new THREE.Vector3(x, 0, z), { delay: 0.18, size: 0.2 });
  for (const [x, z, sz] of rocks) pop(list, cutout(rocksC, 0.7 * sz, 0.35 * sz, { stand: true }), new THREE.Vector3(x, 0, z), { delay: 0.1, size: 0.2 });
  for (const [x0, x1] of walls) lowWall(list, x0, x1, 0.6);
}
yards(PAGES.rosa, { tree: [-5.3, 0, -0.65], agaves: [[-3.85, 0.15, 1], [0.15, -0.05, 0.85], [3.45, 0.05, 1.1]], rocks: [[-4.55, 0.4, 1], [0.55, 0.38, 0.8], [5.35, -0.75, 0.9]],
  walls: [[-3.1, -1.72], [-1.14, -0.25], [1.05, 2.25]] });
yards(PAGES.walter, { tree: [-5.0, 0, -0.7], agaves: [[-3.2, 0.2, 0.9], [1.35, 0.0, 1]], rocks: [[-2.5, 0.42, 0.9], [3.7, -0.9, 0.8]],
  walls: [[-3.7, -0.62], [-0.03, 0.65]] });
const elenaRig = new THREE.Group(); elenaRig.add(cutout(drawPerson("elena"), 0.7, 1.4, { stand: true })); moodCards.elena = elenaRig.children[0];
const elena = pop(PAGES.rosa, elenaRig, new THREE.Vector3(1.5, 0, 1.0), { delay: 0.2, size: 0.25 });
// Rosa walking with Elena to Elena's house (the Rosa in the room is hidden meanwhile)
const rosaOut = new THREE.Group(); rosaOut.add(cutout(drawPerson("rosa"), 0.72, 1.44, { stand: true })); rosaOut.visible = false; SIDE.rosa.add(rosaOut);
const TAGS = [];                                    // the name tags (they stay standing in every shot)
TAGS.push(pop(PAGES.rosa, tag("Rosa, 78", "lives alone", 1.6), new THREE.Vector3(-4.9, 0, 0.9), { delay: 0, size: 0.2 }));
TAGS.push(pop(PAGES.rosa, tag("Elena", "next-door neighbor", 1.75), new THREE.Vector3(0.95, 0, 1.25), { delay: 0.05, size: 0.2 }));
TAGS.push(pop(PAGES.rosa, tag("Pharmacy", "Rosa's pharmacy", 1.5), new THREE.Vector3(5.0, 0, -0.35), { delay: 0.3, size: 0.2 }));

// Dana is far away: a folded paper map pinned to Rosa's sky, Chicago to Mesa, 1,400 miles. The two faces are
// pinned where they live and a dashed line is drawn between them (it draws itself when the map drops in).
// The outline is a rough hand-made sketch of the lower 48 states, not a copy of any map.
const US = [[-124.7,48.4],[-124.1,46.3],[-124.5,42.8],[-124.2,40.4],[-122.5,37.8],[-120.6,34.6],[-117.1,32.5],[-114.7,32.7],[-111,31.3],
  [-108.2,31.3],[-106.5,31.8],[-104.5,29.6],[-103,29],[-101.4,29.8],[-99.5,27.5],[-97.4,25.9],[-97.2,27.8],[-94.8,29.3],[-91,29.2],
  [-89.2,29.3],[-89.6,30.2],[-88,30.4],[-85.4,29.7],[-84,30.1],[-82.8,28.2],[-82.2,26.7],[-81,25.2],[-80.1,25.8],[-80.6,28.4],
  [-81.4,30.7],[-79.2,33.2],[-76.5,34.7],[-75.5,35.6],[-76,37],[-75.9,38.3],[-74.9,38.9],[-74,40.5],[-71.9,41.3],[-70,41.7],
  [-70.7,42.6],[-70,43.8],[-67,44.8],[-67.8,47.1],[-69.2,47.4],[-71.5,45],[-74.9,45],[-76.8,43.6],[-79,43.3],[-79.2,42.5],
  [-82.5,41.7],[-82.6,45.3],[-84.6,46.5],[-88.3,48.3],[-89.6,48],[-95.2,49],[-123.3,49]];
const CHI = [-87.6, 41.9], MESA = [-111.8, 33.4];
const mapC = document.createElement("canvas"); mapC.width = 720; mapC.height = 480;
const mapTex = tex(mapC);
const mapFaces = {};
for (const who of ["dana", "rosa"]) { const im = new Image(); im.onload = () => { mapFaces[who] = im; drawMap(1); }; im.src = faceOf(who); }
function drawMap(p) {
  const g = mapC.getContext("2d"), W = 720, H = 480;
  const X = (lon) => 40 + (lon + 125) * Math.cos(0.663) * 13.6, Y = (lat) => 24 + (50 - lat) * 13.6;
  g.fillStyle = PAL.cut; g.fillRect(0, 0, W, H);
  g.fillStyle = "#e9dfc6"; g.fillRect(16, 16, W - 32, 352);
  g.strokeStyle = "rgba(90,58,40,.18)"; g.lineWidth = 2; for (const x of [W / 3, (2 * W) / 3]) { g.beginPath(); g.moveTo(x, 16); g.lineTo(x, 368); g.stroke(); }   // the folds
  g.fillStyle = "#cfd9b8"; g.strokeStyle = "#8e9a5b"; g.lineWidth = 3; g.beginPath();
  US.forEach(([lon, lat], i) => (i ? g.lineTo(X(lon), Y(lat)) : g.moveTo(X(lon), Y(lat)))); g.closePath(); g.fill(); g.stroke();
  g.fillStyle = "#9fc0d9"; g.beginPath(); g.ellipse(X(-87), Y(43.9), 9, 30, 0.1, 0, 7); g.fill();     // Lake Michigan
  const a = [X(CHI[0]), Y(CHI[1])], b = [X(MESA[0]), Y(MESA[1])], c = [(a[0] + b[0]) / 2, Math.min(a[1], b[1]) - 120];
  const at = (k) => [(1 - k) * (1 - k) * a[0] + 2 * (1 - k) * k * c[0] + k * k * b[0], (1 - k) * (1 - k) * a[1] + 2 * (1 - k) * k * c[1] + k * k * b[1]];
  g.strokeStyle = "#c3261c"; g.lineWidth = 5; g.setLineDash([14, 10]); g.lineCap = "round"; g.beginPath();
  for (let k = 0; k <= p + 1e-6; k += 0.02) { const [x, y] = at(Math.min(k, p)); k ? g.lineTo(x, y) : g.moveTo(x, y); }
  g.stroke(); g.setLineDash([]);
  if (p > 0.55) { const [x, y] = at(0.5); g.globalAlpha = Math.min(1, (p - 0.55) / 0.3); g.fillStyle = "#c3261c"; g.beginPath(); g.roundRect(x - 62, y - 44, 124, 36, 18); g.fill();
    g.fillStyle = "#fff"; g.font = "800 22px Inter, system-ui, sans-serif"; g.textAlign = "center"; g.fillText("1,400 mi", x, y - 19); g.globalAlpha = 1; }
  for (const [who, [x, y], name] of [["dana", a, "Dana · Chicago"], ["rosa", b, "Rosa · Mesa"]]) {
    g.fillStyle = "#fff"; g.beginPath(); g.arc(x, y, 31, 0, 7); g.fill();
    if (mapFaces[who]) g.drawImage(mapFaces[who], x - 28, y - 28, 56, 56);
    g.fillStyle = PAL.umber; g.font = "800 21px Inter, system-ui, sans-serif"; g.textAlign = "center"; g.fillText(name, x, y + 52);
  }
  g.textAlign = "left"; g.fillStyle = PAL.umber; g.font = "800 40px Inter, system-ui, sans-serif"; g.fillText("Dana is 1,400 miles away", 30, 420);
  g.fillStyle = "#6b5040"; g.font = "600 26px Inter, system-ui, sans-serif"; g.fillText("Rosa's daughter, in Chicago", 30, 458);
  mapTex.needsUpdate = true;
}
drawMap(1);
const postC = mapC;
const postcard = slab(2.55, 1.7, postC, PAL.cut, 0.03); postcard.material[4].map = mapTex; postcard.position.set(0, -1.62, 0);
const postcardPivot = new THREE.Group(); postcardPivot.position.set(4.35, 5.3, 0.25); postcardPivot.rotation.z = -0.03; postcardPivot.add(postcard); backPage.add(postcardPivot);
const pin = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 8), new THREE.MeshLambertMaterial({ color: "#c62a1c" })); pin.position.set(4.35, 5.23, 0.3); pin.castShadow = true; backPage.add(pin);
const threadPts = new THREE.CatmullRomCurve3([new THREE.Vector3(-2.95, 3.5, BACK_Z + 0.16), new THREE.Vector3(-2.55, 4.55, -1.7), new THREE.Vector3(-2.35, 4.12, -0.42)]);
const thread = new THREE.Group(); const beadGeo = new THREE.SphereGeometry(0.026, 8, 6), beadMat = new THREE.MeshBasicMaterial({ color: "#fff3dc" });
for (let i = 0; i <= 16; i++) { const b = new THREE.Mesh(beadGeo, beadMat); b.position.copy(threadPts.getPointAt(i / 16)); thread.add(b); }


// ---- Walter's page: one house, a ringing landline, no neighbor, the pharmacy far down the road -----------------
const walterHome = home({ w: 4.6, roofCol: "#5b6676", roofBackCol: "#454e5c", wall: "#d9d2c6",
  frontDraw: (g, X, Y, sx, sy) => { door(g, X, Y, sx, sy, 0.9, 0.75, 1.65, "#4d4a52"); win(g, X, Y, sx, sy, -1.9, 0.95, 1.1, 0.95); win(g, X, Y, sx, sy, -0.5, 0.95, 1.1, 0.95); g.fillStyle = PAL.ink; g.font = `700 ${Math.round(0.2 * sy)}px Inter, system-ui, sans-serif`; g.textAlign = "center"; g.fillText("95", X(1.27), Y(1.85)); },
  paint: (g, W, H, hot) => {
    roomBase(g, W, H, hot, ["#dfe0e6", "#cdd0d9"], ["#e39070", "#cf7259"]);
    for (const x of [0.08, 0.3]) { g.fillStyle = hot ? "#f2a35e" : "#c8def0"; g.fillRect(W * x, H * 0.16, W * 0.17, H * 0.3); g.strokeStyle = PAL.cut; g.lineWidth = 10; g.strokeRect(W * x, H * 0.16, W * 0.17, H * 0.3); }
    g.fillStyle = "#8a6a4c"; g.fillRect(W * 0.6, H * 0.16, W * 0.12, H * 0.16); g.fillStyle = "#e9dcc2"; g.fillRect(W * 0.61, H * 0.18, W * 0.1, H * 0.12);   // one framed photo
    g.fillStyle = PAL.ink; g.beginPath(); g.arc(W * 0.66, H * 0.235, 10, 0, 7); g.fill();
    shelf(g, W * 0.74, H * 0.5, W, hot); thermo(g, W * 0.52, H * 0.38, hot);
  },
  mid: (m) => {
    const chairC = wallCanvas(1.3, 1.25, "#7f8aa0", (g, w, h) => { ink(g, w); g.beginPath(); g.moveTo(20, h * 0.55); g.lineTo(w - 20, h * 0.55); g.stroke(); });
    const chair = shapeCard([[-0.65, 0], [0.65, 0], [0.65, 0.75], [0.48, 0.75], [0.48, 1.25], [-0.48, 1.25], [-0.48, 0.75], [-0.65, 0.75]], 1.3, 1.25, chairC); chair.position.set(-0.6, 0, -0.08); m.add(chair);
    const rig = new THREE.Group(); rig.add(cutout(drawPerson("walter"), 0.72, 1.44, { stand: true })); moodCards.walter = rig.children[0]; rig.position.set(-0.6, 0.06, 0.1); m.add(rig);
    people.push({ rig, y: 0.06, hot: 0.04, calm: 0.015 });
    const tableC = wallCanvas(0.8, 0.72, "#8a5a3c");
    const tbl = shapeCard([[-0.4, 0], [-0.32, 0], [-0.32, 0.62], [0.32, 0.62], [0.32, 0], [0.4, 0], [0.4, 0.72], [-0.4, 0.72]], 0.8, 0.72, tableC, 0.1); tbl.position.set(0.55, 0, -0.06); m.add(tbl);
    const phoneC = (() => { const c = document.createElement("canvas"); c.width = 200; c.height = 140; const g = c.getContext("2d"); g.fillStyle = PAL.cut; g.beginPath(); g.roundRect(4, 30, 192, 106, 18); g.roundRect(14, 4, 172, 40, 18); g.fill(); g.fillStyle = "#2b3350"; g.beginPath(); g.roundRect(14, 40, 172, 88, 14); g.fill(); g.fillStyle = "#d9402c"; g.beginPath(); g.roundRect(20, 10, 160, 30, 14); g.fill(); g.fillStyle = "#c7d8c0"; g.fillRect(40, 56, 120, 22); return c; })();
    const ph = cutout(phoneC, 0.46, 0.32); ph.position.set(0.55, 0.72, 0.05); m.add(ph); m.userData.phone = ph;
    const ringMat = new THREE.MeshBasicMaterial({ color: "#ffcf5a", transparent: true, opacity: 0.9, depthWrite: false });
    m.userData.rings = [0, 1].map((i) => { const r = new THREE.Mesh(new THREE.TorusGeometry(0.3 + i * 0.15, 0.022, 6, 24, Math.PI * 0.55), ringMat.clone()); r.rotation.z = Math.PI * 0.22; r.position.set(0.55, 0.88, 0.07); m.add(r); return r; });
  } });
placeHome(PAGES.walter, walterHome, -1.6, -1.05);
const rxWalter = simpleHouse(1.7, 1.55, 0, "#f4f6f9", "#fff", pharmacyFront(1.7, 1.55));
pop(PAGES.walter, rxWalter, new THREE.Vector3(4.9, 0, -2.0), { delay: 0.8, size: 0.4 });
const mailboxC = (() => { const c = document.createElement("canvas"); c.width = 120; c.height = 260; const g = c.getContext("2d"); for (const [col, o] of [[PAL.cut, 9], [null, 0]]) { g.fillStyle = col ?? "#7a5a3c"; g.fillRect(52 - o, 90 - o, 16 + 2 * o, 170 + o); g.fillStyle = col ?? "#5b6676"; g.beginPath(); g.roundRect(10 - o, 20 - o, 100 + 2 * o, 80 + 2 * o, 30); g.fill(); } g.fillStyle = "#d9402c"; g.fillRect(96, 26, 10, 40); return c; })();
pop(PAGES.walter, cutout(mailboxC, 0.42, 0.9, { stand: true }), new THREE.Vector3(1.0, 0, 1.0), { delay: 0.15, size: 0.2 });
pop(PAGES.walter, cutout(cactusC, 0.6, 0.9, { stand: true }), new THREE.Vector3(3.2, 0, -0.6), { delay: 0.5, size: 0.2 });
TAGS.push(pop(PAGES.walter, tag("Walter, 81", "lives alone · landline", 1.9), new THREE.Vector3(-4.55, 0, 0.9), { delay: 0, size: 0.2 }));
TAGS.push(pop(PAGES.walter, tag("No one on file", "no family, no neighbor", 2.35), new THREE.Vector3(2.75, 0, 0.9), { delay: 0.05, size: 0.2 }));
TAGS.push(pop(PAGES.walter, tag("Pharmacy", "will call him", 1.5), new THREE.Vector3(4.75, 0, 0.35), { delay: 0.3, size: 0.2 }));
const homes = { rosa: rosaHome, walter: walterHome };

// ---- shared: the back page, mountains and sun stay; they fold and rise with every page -------------------------
pop(COMMON, backPage, new THREE.Vector3(0, 0, BACK_Z), { delay: 1.35, size: 0.9 });
const suns = [];
for (const name of ["rosa", "walter"]) {
  pop(PAGES[name], ridge("#c08a62", [[0, 200], [150, 90], [300, 170], [470, 60], [640, 160], [820, 80], [1000, 170], [1150, 100], [1240, 160]], PAGE_W, 1.9), new THREE.Vector3(0, 0, -2.6), { delay: 1.2, size: 0.8 });
  pop(PAGES[name], ridge("#d6a070", [[0, 210], [260, 140], [520, 200], [820, 120], [1100, 210], [1240, 150]], PAGE_W, 1.1), new THREE.Vector3(0, 0, -2.25), { delay: 1.05, size: 0.8 });
  const stick = name === "rosa" ? sunStick : sunStick.clone(true);
  const grp = stick.children[1]; suns.push({ grp, pivot: grp.children[0], disc: grp.children[1], rays: grp.children[0].children[0] });
  pop(PAGES[name], stick, new THREE.Vector3(name === "rosa" ? 1.35 : 2.3, 0, -2.0), { delay: 0.9, size: 0.5 });
}
const backFlap = COMMON[0];

// ---- the platform: a printed floor on each side of the back page --------------------------------------------------
// The ground is printed (what is walked on is printed into the page): Arizona gravel yards, a paver path from each
// front door, a sidewalk, a curb and a dusty street with a dashed centre line. 100 px per unit; z runs down the canvas.
const DOORS = { rosa: [[-1.43, -0.45], [2.525, -1.0]], walter: [[-0.325, -0.45]] };
const WALK_Z = [0.72, 1.08];                              // the sidewalk
function floorFor(name) {
  const c = paperCanvas(1240, 560, "#dcc49a", 0.07), g = c.getContext("2d");
  const X = (x) => (x + 6.2) * 100, Y = (z) => (z + 2.9) * 100;
  g.fillStyle = "#d4b98c"; g.fillRect(0, 0, 1240, 120);
  const grit = ["#c8a978", "#b9976a", "#ecdcb8", "#a88660"];
  for (let i = 0; i < 5200; i++) { g.globalAlpha = 0.5; g.fillStyle = grit[i % 4]; g.beginPath(); g.ellipse(rand() * 1240, rand() * Y(WALK_Z[0]), 1.6 + rand() * 2.2, 1.2 + rand() * 1.6, rand() * 3, 0, 7); g.fill(); }
  g.globalAlpha = 1;
  for (const [dx, dz] of DOORS[name]) {                   // pavers from the door to the sidewalk
    for (let z = dz + 0.1, k = 0; z < WALK_Z[0] - 0.05; z += 0.23, k++) {
      const jx = (rand() - 0.5) * 6 + (k % 2 ? 5 : -5);
      g.fillStyle = "#b99c72"; g.beginPath(); g.roundRect(X(dx) - 24 + jx, Y(z) + 2, 48, 16, 5); g.fill();
      g.fillStyle = "#ecdfc6"; g.beginPath(); g.roundRect(X(dx) - 25 + jx, Y(z), 48, 15, 5); g.fill();
    }
  }
  g.fillStyle = "#e7dcc6"; g.fillRect(0, Y(WALK_Z[0]), 1240, Y(WALK_Z[1]) - Y(WALK_Z[0]));       // sidewalk
  g.strokeStyle = "#c4b192"; g.lineWidth = 2; for (let x = 40; x < 1240; x += 80) { g.beginPath(); g.moveTo(x, Y(WALK_Z[0]) + 3); g.lineTo(x, Y(WALK_Z[1]) - 2); g.stroke(); }
  g.fillStyle = "#f3ead8"; g.fillRect(0, Y(WALK_Z[1]), 1240, 7); g.fillStyle = "#a3896a"; g.fillRect(0, Y(WALK_Z[1]) + 7, 1240, 3);   // curb
  g.fillStyle = "#a28c76"; g.fillRect(0, Y(WALK_Z[1]) + 10, 1240, 560);                                              // street
  for (let i = 0; i < 1600; i++) { g.globalAlpha = 0.35; g.fillStyle = i % 2 ? "#8c7764" : "#b8a28a"; g.fillRect(rand() * 1240, Y(WALK_Z[1]) + 12 + rand() * 150, 2 + rand() * 2, 2); }
  g.globalAlpha = 1; g.fillStyle = "#e4c46c"; for (let x = 20; x < 1240; x += 110) { g.beginPath(); g.roundRect(x, Y(1.92), 62, 7, 3); g.fill(); }
  return c;
}
floor.visible = false; cover.visible = false;
const platform = new THREE.Mesh(new THREE.BoxGeometry(PAGE_W, 0.42, FLOOR_D * 2), [stackMat, stackMat, edgeMat, edgeMat, stackMat, stackMat]);
platform.position.set(0, -0.21, 0); platform.receiveShadow = true; stage.add(platform);
const plinth = new THREE.Mesh(new THREE.BoxGeometry(PAGE_W + 0.5, 0.08, FLOOR_D * 2 + 0.5), new THREE.MeshLambertMaterial({ color: "#6b3a26" })); plinth.position.y = -0.46; plinth.receiveShadow = true;   // not added: its top shared the table plane (flicker) and its corner showed as the stage turned
for (const name of ["rosa", "walter"]) {
  const top = new THREE.Mesh(new THREE.PlaneGeometry(PAGE_W, FLOOR_D).rotateX(-Math.PI / 2).translate(0, 0.001, BACK_Z + FLOOR_D / 2), new THREE.MeshLambertMaterial({ map: tex(floorFor(name)), bumpMap: bumpTex, bumpScale: 0.5 }));
  top.receiveShadow = true; SIDE[name].add(top);
}
backPage.material[5] = backPage.material[4];      // the back page is printed on both sides: Walter's sky is on the back
Object.assign(key.shadow.camera, { left: -13, right: 13, top: 11, bottom: -9 }); key.shadow.camera.updateProjectionMatrix();


// =========================================================================================================
// Light, level and time of day come from the demo state.
// =========================================================================================================
const spot = new THREE.SpotLight("#ffe6c2", 0, 30, THREE.MathUtils.degToRad(22), 0.6, 0); scene.add(spot, spot.target);
// where each person or place stands when its side faces the reader (world coordinates)
const SPOTS = { rosa: [-2.35, -1.05], elena: [1.9, -1.05], pharmacy: [4.6, -1.6], walter: [-1.6, -1.05], walterRx: [4.9, -2.0] };
const LV = [
  { key: "#fff4e2", keyI: 2.6, el: 64, hemi: 0.8, tint: [1.0, 1.0, 0.98], sat: 0.95, breath: 5.0, exp: 1.0 },
  { key: "#fff0d8", keyI: 2.6, el: 62, hemi: 0.75, tint: [1.0, 0.99, 0.97], sat: 0.95, breath: 4.6, exp: 0.98 },
  { key: "#ffdcae", keyI: 2.55, el: 57, hemi: 0.62, tint: [1.03, 0.98, 0.94], sat: 0.96, breath: 3.0, exp: 0.9 },
  { key: "#ffd59e", keyI: 2.75, el: 60, hemi: 0.68, tint: [1.05, 0.99, 0.93], sat: 0.98, breath: 1.5, exp: 0.97 },
  { key: "#ffd09a", keyI: 2.85, el: 64, hemi: 0.72, tint: [1.06, 0.98, 0.92], sat: 1.0, breath: 1.2, exp: 1.0 },
];
const NIGHT = { key: "#9fb3e0", keyI: 0.7, el: 40, hemi: 0.35, tint: [0.9, 0.95, 1.08], sat: 0.85, exp: 0.9 };
function placeKeyFront(elDeg) { const el = THREE.MathUtils.degToRad(elDeg), az = THREE.MathUtils.degToRad(-50); key.position.set(Math.sin(az) * Math.cos(el) * 24, Math.sin(el) * 24, Math.cos(az) * Math.cos(el) * 24); key.target.position.set(0, 0, 0); }

// House lights and a follow spot, as in a theatre. The house lights dim (strongly in the opening, a little in the
// demo) and the spot, narrower, lights the subject: Thursday's sun, Rosa's room, the map, or whoever can act.
const baseLight = { key: 2.5, hemi: 0.6, sat: 0.95 };
let house = 1, spotOn = 0;
const FOLLOW_SPOT = true;
let level = -1, night = null, hotRoom = null, acBroken = null;
function applyLook(l, isNight, broken) {
  const roomHot = l >= 3;
  if (l !== level || isNight !== night) {
    paintSky(l, isNight); paintBands(l, isNight);
    const L = isNight ? { ...LV[l], ...NIGHT } : LV[l];
    key.color.set(L.key); baseLight.key = L.keyI; placeKeyFront(L.el); baseLight.hemi = L.hemi; renderer.toneMappingExposure = L.exp;
    grade.uniforms.tint.value.set(...L.tint); baseLight.sat = L.sat;
    if (l !== level) {
      setMood(l);
      sunDisc.material.map = tex(cutEdge(sunFaceC(l))); sunDisc.material.needsUpdate = true;
      sunRaysM.material.map = tex(cutEdge(sunRaysC(l))); sunRaysM.material.needsUpdate = true;
      for (const sn of suns) { sn.disc.customDepthMaterial = depthFor(sunDisc.material); sn.rays.customDepthMaterial = depthFor(sunRaysM.material); }
    }
    setLeak(isNight ? LEAK_NIGHT : LEAK_DAY);
    level = l; night = isNight;
  }
  if (roomHot !== hotRoom || broken !== acBroken) { rosaHome.repaint(roomHot, broken); paintShelf(roomHot); walterHome.repaint(roomHot, false); hotRoom = roomHot; acBroken = broken; }
  rosaHome.mid.children[1].userData.fan.visible = roomHot;
  for (const sn of suns) sn.grp.visible = !isNight;
}

// ---- the wall, opening the book, turning the stage ------------------------------------------------------------
let t = 0, openAt = -1, seq = null, opened = false, postcardDrop = -1;
function setInside(open) { setTarget(homes[page].wallFlap, open ? 0 : 1); }
function riseAll(list, extra) { list.forEach((f) => setTarget(f, 1, extra)); }
function openPage() {
  const other = page === "rosa" ? "walter" : "rosa";
  [...COMMON, ...PAGES[page]].forEach((f) => { f.p = 0; f.v = 0; });
  PAGES[other].forEach((f) => { f.p = 1; f.v = 0; f.mode = "rest"; f.target = 1; f.wait = 0; });   // the far side stands, unseen
  riseAll(COMMON, 0.3); riseAll(PAGES[page], 0.3); setInside(false); openAt = t + 2.6;
}
const TURN = 1.4, ease = (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
function turnTo(next) {
  if (seq || next === page || !opened) return;
  openAt = -1;
  const wallOpen = homes[page].wallFlap.target === 0 || homes[page].wallFlap.p < 0.98;
  setInside(false);                                            // close the front wall first, so the turn shows two tidy houses
  seq = { next, at: t + (wallOpen ? 0.4 : 0), phase: "pre", from: stage.rotation.y };
}
function runSeq() {
  if (!seq || t < seq.at) return;
  if (seq.phase === "pre") { seq.phase = "turn"; seq.start = t; seq.at = t + TURN; paperSound(0.9); return; }
  const prev = page; page = seq.next; stage.rotation.y = seq.from + Math.PI;
  const wf = homes[prev].wallFlap; setTarget(wf, 1); wf.p = 1; wf.v = 0; wf.mode = "rest";   // the side now hidden is reset, out of sight
  if (page === "rosa") postcardDrop = t;
  seq = null; setInside(false); openAt = t + 0.5;
  hooks.onTurned?.(page);
}
function driveTurn() {
  if (!seq || seq.phase !== "turn") return 0;
  const k = THREE.MathUtils.clamp((t - seq.start) / TURN, 0, 1);
  stage.rotation.y = seq.from + Math.PI * ease(k);
  return Math.sin(Math.PI * k);
}

// ---- what the state says --------------------------------------------------------------------------------------
let autoTurn = null;
let introBeat = null;          // the opening's beat while it plays; the stage then shows Thursday, whatever the clock says
function intro(beat) {
  if (beat === null) { introBeat = null; level = -1; return; }   // back to the clock's own day on the next update
  introBeat = beat;
  if (!opened) { opened = true; openPage(); openAt = -1; }
  applyLook(3, false, true);
  if (beat === 1) { openAt = -1; setInside(true); }
  if (beat === 2) postcardDrop = t;
}
// Elena's way to Rosa's door: down her path, along the sidewalk, up Rosa's path (equal speed along the route)
const ELENA_HOME = [2.5, -0.9];                     // in her doorway, out of the sun, until she is needed
const ELENA_ROUTE = [ELENA_HOME, [2.5, -0.35], [2.45, 0.9], [-1.2, 0.9], [-1.2, 0.05]];
function alongRoute(pts, k) {
  const seg = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1])), total = seg.reduce((a, b) => a + b, 0);
  let d = k * total; for (let i = 0; i < seg.length; i++) { if (d <= seg[i]) { const u = d / seg[i]; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u]; } d -= seg[i]; }
  return pts[pts.length - 1];
}
let want = { elenaGoing: false, ringing: false, focus: [], hour: 10, cool: false }, elenaSince = -1, lastAutoSide = "rosa", coolSince = -1;
const COOL_WALK = 6.2;            // seconds for Elena and Rosa to walk back to Elena's house
// While Dana is still setting up on her phone, the stage waits folded flat in the dark: nothing to click, nothing
// to read. When her part is done the lights come up and the street rises: that is the cue to look at the stage.
let held = false, focusOn = false, lookHold = null;
function hold(on) {
  if (on === held) return;
  held = on;
  if (on && opened && introBeat === null) {
    opened = false; autoTurn = null; setInside(false); openAt = -1;
    const list = [...PAGES[page], ...COMMON];
    list.forEach((f, i) => setTarget(f, 0, (list.length - i) * 0.004));
  }
}
function update(D, { storyOpen = false, hold: wait = false, stay = false, sceneWait = false } = {}) {
  hold(wait && introBeat === null);
  const hourOf = (time) => Number(time.slice(0, 2)) + Number(time.slice(3)) / 60;
  const hour = hourOf(D.time), isNight = hour < 5.5 || hour >= 19;
  // (while the stage plays a night passing, it holds the look itself: holdLook)
  if (introBeat === null) applyLook(lookHold ? lookHold.l : D.forecast_today.heat_risk, lookHold ? lookHold.n : isNight, D.episodes.rosa.reason === "ac");
  const r = D.episodes.rosa.state;
  // Elena walks to Rosa's door once she says she can go, and stays there after she has reported (no answer, or
  // Rosa needs help): she is still at the door while the others act
  // (also when she went and has not reported back: nobody saw her go home)
  const atDoor = D.episodes.rosa.local_contact_asked && ["backup_says_help", "door_no_answer", "backup_no_report"].includes(D.episodes.rosa.reason);
  // Elena saw Rosa and she is OK: with the AC out she takes her home (once Dana has been seen to know: sceneWait);
  // otherwise she stays with her, at the door
  const sceneKind = D.scene ? D.scene.kind : null;
  const cool = sceneKind === "cool" && !sceneWait;
  const going = r === "BACKUP_CHECKING" || atDoor || sceneKind === "stay" || (sceneKind === "cool" && sceneWait);
  if (going && !want.elenaGoing) elenaSince = t;
  if (sceneKind === "911" && !siren) sirenSince = t;
  siren = sceneKind === "911";                                    // Elena has called 911: help is coming
  policeOn = sceneKind === "police";
  if (cool && !want.cool) coolSince = t;
  want = { elenaGoing: going, ringing: Boolean(D.pending.walter), focus: D.focus, hour, cool };
  if (!opened && !storyOpen && !held && introBeat === null) { opened = true; openPage(); }
  // the stage turns to the side where someone can act; a hand turn stays until that changes
  const people = D.focus.filter((f) => f !== "pharmacy").map((f) => (f === "dana" ? "rosa" : f));   // Dana acts for Rosa
  // when only the pharmacy can act and it is for Walter, his side: his pharmacist is shown beside it
  if (D.focus.includes("pharmacy") && D.episodes.walter.state === "NEEDS_PERSON" && !people.length) people.push("walter");
  // Rosa's story is told to its end before the stage turns to Walter's street (Dana and Elena act in it too)
  const rosaOpen = ["AWAITING_ELDER", "PRIMARY_ALERTED", "NEEDS_PERSON", "BACKUP_CALLING", "BACKUP_CHECKING"].includes(D.episodes.rosa.state) && !D.outcome;
  const side = rosaOpen || stay ? "rosa" : people.includes("walter") && !people.some((p) => p !== "walter") ? "walter" : people.length ? "rosa" : null;
  // a short pause first, so the moment that just happened (Dana's phone lighting up with Rosa's answer) is seen
  if (side && side !== lastAutoSide) { lastAutoSide = side; autoTurn = { side, at: t + 2.0 }; }
}

// ---- picking: tap a house to open that person's phone -------------------------------------------------------------
const tagWho = (obj, who) => { obj.userData.who = who; };
tagWho(rosaHome.front, "rosa"); tagWho(rosaHome.back, "rosa"); tagWho(rosaHome.mid, "rosa");
tagWho(walterHome.front, "walter"); tagWho(walterHome.back, "walter"); tagWho(walterHome.mid, "walter");
tagWho(elenaHouse, "elena"); tagWho(elenaRig, "elena"); tagWho(rxRosa, "pharmacy"); tagWho(rxWalter, "pharmacy");
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
function pick(ev) {
  const r = canvas.getBoundingClientRect();
  ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  for (const hit of ray.intersectObject(world, true)) {
    if (!hit.object.visible) continue;
    for (let o = hit.object; o; o = o.parent) if (o.userData.who) return o.userData.who;
    return null;
  }
  return null;
}
canvas.addEventListener("click", (ev) => { const who = pick(ev); if (who) hooks.onPick?.(who); });
canvas.addEventListener("pointermove", (ev) => { canvas.style.cursor = pick(ev) ? "pointer" : ""; });

// ---- framing ------------------------------------------------------------------------------------------------------
// The cards on the right stay where they are; the camera moves instead. With nobody acting, the book is centred in the
// part of the picture that is free (right of the heat readout, left of any open card). When someone can act, the camera
// pans and moves in a little so that person stands in the middle of that free part. Smooth, never a cut.
const LOOK_Y = 2.05, LOOK_Z = -0.2, BASE_DIST = 20.5, HUD_LEFT = 0.1;
let camFit = 1, W = 1, H = 1, freeRight = 1, camX = 0, camD = BASE_DIST;
const lookAt = new THREE.Vector3();
function setFrame(right) { freeRight = THREE.MathUtils.clamp(right, 0.4, 1); }
let subject = null;                                            // the person whose device is in the slot, if the page says so
function setSubject(who) { subject = who; }
function subjectX() {
  if (introBeat !== null) return introBeat === 1 ? -2.35 : introBeat === 2 ? 4.0 : null;
  const onSide = (w) => (page === "walter" ? w === "walter" || w === "pharmacy" : w !== "walter" && w !== "dana");
  const f = subject && onSide(subject) ? subject : want.focus.find(onSide);
  if (!f || seq) return null;
  if (page === "rosa") return f === "rosa" ? -2.35 : f === "elena" ? elena.hinge.position.x : f === "pharmacy" ? 4.6 : null;
  return f === "walter" ? -1.6 : f === "pharmacy" ? 4.9 : null;
}
function frameStep(dt) {
  // Front-facing: the book stands in the middle of the free part of the picture (the heat readout is small, in the
  // corner). Only the opening beats move in on a person; otherwise the camera just slides aside for an open card.
  const sx = introBeat !== null ? subjectX() : null, centre = freeRight / 2;
  // with a card open the free part is narrower: step back only a little (stepping back to fit it all made the street too small)
  const dist = BASE_DIST * camFit * (sx === null ? Math.min(1.12, Math.pow(1 / freeRight, 0.4)) : introBeat === 2 ? 0.72 : 0.9);
  const visAt = (d) => 2 * d * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect;
  let goal = { x: (sx === null ? 0 : sx) - (centre - 0.5) * visAt(dist), y: introBeat === 2 ? LOOK_Y + 1.6 : LOOK_Y, z: LOOK_Z, d: dist, p: 16 }, w = 2.2;
  // The camera's shot (sample): close on the person who has to act, wide when HeatCare hands over, with a vehicle
  // as it comes in. The subject stands in the middle of the free part, a little low, like a medium shot.
  const sh = SHOTS ? shotGoal() : null;
  if (sh) { goal = { x: sh.x - (centre - 0.5) * visAt(sh.d), y: sh.y, z: sh.z, d: sh.d, p: sh.p }; w = sh.w; }
  else if (SHOTS) w = 2.0;                                   // pulling back: unhurried
  shotMode = sh ? sh.kind : "wide";
  // a critically damped spring on each part: it starts softly and lands softly, never a cut
  for (let left = Math.min(dt, 0.5); left > 1e-6; left -= 0.02) {
    const h = Math.min(0.02, left);
    for (const k of ["x", "y", "z", "d", "p"]) { const a = w * w * (goal[k] - cam[k]) - 2 * w * camV[k]; camV[k] += a * h; cam[k] += camV[k] * h; }
  }
  camX = cam.x; camD = cam.d;
}
// ---- camera shots: who the camera is on ---------------------------------------------------------------------------
const SHOTS = !new URLSearchParams(location.search).has("nocam");
const cam = { x: 0, y: LOOK_Y, z: LOOK_Z, d: BASE_DIST, p: 16 }, camV = { x: 0, y: 0, z: 0, d: 0, p: 0 };
let actor = null, handoffUntil = -1, shotMode = "wide";
const ON_STAGE = ["rosa", "elena", "walter"];
function setActor(who) {
  if (who === actor) return;
  // one person on the stage hands over to another: first the whole street, so the handover itself is seen
  if (ON_STAGE.includes(who) && ON_STAGE.includes(actor)) handoffUntil = t + 1.8;
  actor = who;
}
function bodyOf(who) {
  return page === "rosa" && who === "rosa" ? (rosaOut.visible ? rosaOut : people[0] && people[0].rig)
    : page === "rosa" && who === "elena" ? elena.hinge : page === "walter" && who === "walter" ? people[1] && people[1].rig : null;
}
const MED_D = 11.2, ROOM_D = 11.6;                     // a medium shot: the person from about the knees, with their room or doorway
function shotGoal() {
  if (calm() || introBeat !== null || seq || held || !opened) return null;
  // a vehicle coming in: the camera meets it at the page's edge and rides along; once it stops, it frames the house,
  // the vehicle and the person at the door together, and stays there while the street waits for help
  const v = siren && page === "rosa" ? amb : policeOn && page === "rosa" ? cop : null;
  if (v && v.since >= 0) {
    if (v.stopAt < 0) return { kind: "track", x: Math.min(4.4, v.x + 0.9), y: 1.0, z: AMB_AT[1] - 0.9, d: 11.5, p: 12, w: 3.2 };
    return { kind: "arrive", x: -0.9, y: 2.15, z: 0.2, d: 15.2, p: 13, w: 2.2 };
  }
  if (t < handoffUntil || !ON_STAGE.includes(actor)) return null;
  const b = bodyOf(actor); if (!b || !b.visible) return null;
  b.getWorldPosition(v3);
  const inRoom = actor === "rosa" && !rosaOut.visible;   // Rosa in her room: a little wider, so the hot room tells the story
  // the person's own name sign stays in the shot (Dec 7): the camera centres between the two and steps back if needed
  const sign = TAGS[{ rosa: 0, elena: 1, walter: 3 }[actor]];
  let x = v3.x, d = inRoom ? ROOM_D : MED_D;
  if (sign && sign.hinge.visible) {
    const bx = v3.x, by = v3.y, bz = v3.z; sign.hinge.getWorldPosition(v3);
    const dx = Math.abs(v3.x - bx); x = (v3.x + bx) / 2;
    const per = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect * Math.max(0.55, freeRight);
    d = Math.min(BASE_DIST * camFit * 0.86, Math.max(d, (dx + 2.6) / per));     // still closer than the wide shot
    v3.set(bx, by, bz);
  }
  return { kind: "medium", x, y: v3.y + 0.75, z: v3.z, d, p: 11, w: 1.9 };
}
let lookY = LOOK_Y, camInit = false;
function placeCam(push) {
  if (SHOTS) lookY = cam.y; else lookY += ((introBeat === 2 ? LOOK_Y + 1.6 : LOOK_Y) - lookY) * 0.06;
  const LOOK_Y_ = lookY;
  lookAt.set(camX, LOOK_Y_, SHOTS ? cam.z : LOOK_Z); placeCamera(camera, lookAt, camD + push * 2.2, (SHOTS ? cam.p : 16) + push * 3, 0); camera.position.y -= 0.35;
  const dw = 2 * Math.PI * 0.07 * t, amp = Math.min(1, camD / BASE_DIST); camera.position.x += Math.sin(dw) * 0.07 * amp; camera.position.y += Math.sin(dw * 1.37 + 1) * 0.042 * amp;   // drift ~0.7 % of the frame
  camera.lookAt(camX, LOOK_Y_ - 0.35, SHOTS ? cam.z : LOOK_Z);
  // the tilt-shift's sharp band follows the subject when the camera is close, and the blur eases off
  if (SHOTS) {
    const close = THREE.MathUtils.clamp((BASE_DIST * camFit - camD) / (BASE_DIST * camFit - MED_D), 0, 1);
    tiltH.uniforms.h.value = (1 - 0.55 * close) / W; tiltV.uniforms.v.value = (1 - 0.55 * close) / H;
    tiltH.uniforms.r.value = tiltV.uniforms.r.value = 0.4 + 0.05 * close;
  }
}
function resize() {
  W = Math.max(1, canvas.clientWidth); H = Math.max(1, canvas.clientHeight);
  renderer.setSize(W, H, false); composer.setSize(W, H);
  camera.fov = 24; camera.aspect = W / H; camera.updateProjectionMatrix();
  camFit = Math.max(1, (13.2 / (W / H)) / 7.0);
  if (!camInit) { camInit = true; cam.d = BASE_DIST * camFit; }
  placeCam(0);
  // 6. the focus band sits low, where the name tags are; the sky takes most of the blur
  tiltH.uniforms.h.value = 1.0 / W; tiltV.uniforms.v.value = 1.0 / H; tiltH.uniforms.r.value = tiltV.uniforms.r.value = 0.4;
}
new ResizeObserver(resize).observe(canvas);

// ---- the loop ------------------------------------------------------------------------------------------------------
const QS = new URLSearchParams(location.search), FIXED = QS.has("fixed"), CAP = QS.has("fast") ? 0.3 : 0.05;   // test switches
let last = performance.now(), acc = 0;
const allPageFlaps = [...PAGES.rosa, ...PAGES.walter];
const v3 = new THREE.Vector3();
const REC = QS.has("rec"); let lastDraw = -1e9;
let slowRun = 0, slowSum = 0;
function frame(now) {
  if (REC && now - lastDraw < 36) { requestAnimationFrame(frame); return; }   // recording on a fake clock: one picture per video frame
  // Nothing is drawn while the page covers the picture (the title curtain, Dana's setup): the paper still moves on as
  // before (same timing), only the picture is not painted, and the graphics card is left to the page's own animations.
  // The first half second is always drawn, so every shader is ready before the picture is first seen (Dec 10).
  const unseen = !FIXED && !REC && t > 0.5 && Boolean(hooks.covered && hooks.covered());
  if (!unseen && !FIXED && !REC && pxRatio > 1 && !QS.has("sharp")) {               // too slow for this screen: one step down, once
    const d = now - last;
    if (d < 100) { slowSum += d; slowRun++; } else { slowSum = 0; slowRun = 0; }   // a hidden tab or a pause is not slowness
    if (slowRun >= 90) {
      if (slowSum / slowRun > 26) { pxRatio = 1; renderer.setPixelRatio(1); composer.setPixelRatio(1); resize(); }
      slowSum = 0; slowRun = 0;
    }
  }
  lastDraw = now;
  const dt = FIXED ? 1 / 30 : Math.min(CAP, (now - last) / 1000); last = now; t += dt; acc += dt; window.__bookT = t;
  while (acc >= FOLD.step) { flaps.forEach((f) => stepFlap(f, FOLD.step)); acc -= FOLD.step; }
  flaps.forEach((f) => { f.hinge.rotation[f.axis] = (Math.PI / 2) * 0.985 * (1 - f.p) * f.sign; f.hinge.visible = true; });
  for (const f of flaps) if (f.fold) f.fold();
  frameStep(dt); placeCam(driveTurn());
  const backStands = backFlap.target === 1 && backFlap.mode !== "rise" && backFlap.p > 0.97;
  for (const f of allPageFlaps) if (f.list !== PAGES[page] && !backStands) f.hinge.visible = false;   // the far side shows only behind a standing back page
  for (const hm of Object.values(homes)) for (const f of hm.inside) f.hinge.visible = f.hinge.visible && hm.frontFlap.p > 0.92;
  runSeq();
  const L = LV[Math.max(0, level)], hot = level >= 3, B = L.breath;
  // the sun crosses the sky with the clock: low in the morning and evening, high at noon
  const dayF = THREE.MathUtils.clamp((want.hour - 6) / 13, 0, 1);
  for (const sn of suns) { sn.grp.position.y = 4.45 + Math.sin(Math.PI * dayF) * 0.35 + Math.sin(t * 2 * Math.PI / 6) * 0.05; /* never below the roofs: it is the heat level */ sn.pivot.rotation.z = -t * (hot ? 0.16 : 0.06); }
  for (const p of people) { p.rig.rotation.x = Math.sin(t * 2 * Math.PI / B) * (hot ? p.hot : p.calm); p.rig.position.y = p.y + Math.max(0, Math.sin(t * 2 * Math.PI / B)) * (hot ? 0.03 : 0.01); }
  rosaHome.mid.children[1].userData.fan.rotation.z = Math.sin(t * 9) * 0.5;
  // Elena walks to Rosa's door once she says she can go; otherwise she is at home
  if ((want.elenaGoing || want.cool) !== elenaHat) { elenaHat = want.elenaGoing || want.cool; paintMood("elena"); }     // a hat to go out in the heat
  const rosaIn = moodCards.rosa.parent;
  if (want.cool) {
    // Elena brings Rosa back to her own house, out of the heat; then her window glows cool
    const k = THREE.MathUtils.clamp((t - coolSince) / COOL_WALK, 0, 1), ph = t * 2 * Math.PI * 1.3, moving = k < 1;
    const back = [...ELENA_ROUTE].reverse();
    const [ex, ez] = alongRoute(back, k), [rx, rz] = alongRoute(back, Math.max(0, k - 0.07));
    elena.hinge.position.set(ex, moving ? Math.abs(Math.sin(ph)) * 0.05 : 0, ez + 0.05);
    elenaRig.rotation.z = moving ? Math.sin(ph) * 0.05 : 0;
    rosaOut.position.set(rx - 0.15, moving ? Math.abs(Math.sin(ph + 1)) * 0.04 : 0, rz - 0.05);
    rosaOut.rotation.z = moving ? Math.sin(ph + 1) * 0.04 : 0;
    const inside = k >= 1;
    rosaOut.visible = !inside; elena.hinge.visible = elena.hinge.visible && !inside; rosaIn.visible = false;
    coolGlow.material.opacity += ((inside ? 0.55 + 0.1 * Math.sin(t * 2) : 0) - coolGlow.material.opacity) * 0.05;
  } else { rosaOut.visible = false; rosaIn.visible = true; coolGlow.material.opacity = 0; }
  if (want.cool) { /* placed above */ } else if (want.elenaGoing) {
    const k = THREE.MathUtils.clamp((t - elenaSince) / 5.6, 0, 1), ph = t * 2 * Math.PI * 1.5, moving = k < 1;
    const [ex, ez] = alongRoute(ELENA_ROUTE, k);
    elena.hinge.position.set(ex, moving ? Math.abs(Math.sin(ph)) * 0.05 : 0, ez);
    elenaRig.rotation.z = moving ? Math.sin(ph) * 0.05 : 0;
  } else { elena.hinge.position.set(ELENA_HOME[0], 0, ELENA_HOME[1]); elenaRig.rotation.z = Math.sin(t * 2 * Math.PI / 4.4) * 0.012; }
  sirenLevel += ((siren && page === "rosa" ? 1 : 0) - sirenLevel) * Math.min(1, dt * 3);   // only on Rosa's street
  const calmNow = calm(), red = calmNow || (t * 2.4) % 1 < 0.5;
  sirens[0].intensity = sirenLevel * (red ? 26 : 3); sirens[1].intensity = sirenLevel * (!red || calmNow ? 16 : 2);
  ambulance.visible = siren;
  farLevel += ((policeOn && page === "rosa" ? 1 : 0) - farLevel) * Math.min(1, dt * 1.5);
  const copOn = policeOn && page === "rosa";
  if (copOn && policeSince < 0) { policeSince = t; cop.x = AMB_FROM; } else if (!copOn) policeSince = -1;
  policeCar.visible = copOn;
  const farRed = calmNow || (t * 2.4) % 1 < 0.5;
  farLights[0].intensity = farLevel * (farRed ? 22 : 2); farLights[1].intensity = farLevel * (!farRed || calmNow ? 26 : 2);
  // both come in from the town side on the same slot, and stop in the same place (in place at once when motion is reduced)
  driveVehicle(cop, copOn, policeSince, farRed);
  if (copOn) { copLights[0].intensity = farRed ? 9 : 1; copLights[1].intensity = !farRed || calmNow ? 9 : 1; }
  if (siren && amb.since < 0) { amb.since = sirenSince; amb.x = AMB_FROM; }
  driveVehicle(amb, siren, sirenSince, red);
  if (siren) { ambLights[0].intensity = red ? 9 : 1; ambLights[1].intensity = !red || calmNow ? 9 : 1; }
  // the pull-tab at the page's edge comes out as a vehicle is pushed in, and goes back when the street is clear
  const pulled = siren ? amb : copOn ? cop : null, pullK = pulled ? (AMB_FROM - pulled.x) / (AMB_FROM - AMB_AT[0]) : 0;
  pullTab.position.x += (PAGE_W / 2 + 0.55 * pullK - pullTab.position.x) * 0.3;
  // Walter's landline rings while HeatCare's call is waiting for him
  const wm = walterHome.mid.userData, ringing = want.ringing && (t % 2) < 1.3;
  wm.rings.forEach((r, i) => { r.visible = ringing; r.material.opacity = 0.35 + 0.6 * Math.max(0, Math.sin(t * 14 - i)); });
  wm.phone.rotation.z = ringing ? Math.sin(t * 60) * 0.06 : 0;
  // the follow spot: in the opening on each beat's subject, in the demo on whoever can act now
  const f = want.focus.find((w) => w !== "dana") || null;
  let at = null, aimY = 1.2, cone = 20, onPerson = false;
  if (introBeat === 0) { at = [1.35, -2.0]; aimY = 4.45; cone = 8; }
  else if (introBeat === 1) { at = [-2.35, -1.05]; aimY = 1.5; cone = 16; }
  else if (introBeat === 2) { at = [4.35, BACK_Z]; aimY = 4.6; cone = 11; }
  // in the demo the HeatCare light orb (stage.js) shows who can act; the follow spot is for the opening only
  else if (introBeat === null && f && FOLLOW_SPOT) {
    at = page === "walter" ? (f === "pharmacy" ? SPOTS.walterRx : SPOTS.walter) : SPOTS[f] || null;
    // on a person the spot is small and bright: it stands on the figure itself (and follows Elena as she walks),
    // wide enough for the whole body, a little ground and nothing more
    const body = f === "elena" && page === "rosa" ? elena.hinge : f === "rosa" && page === "rosa" ? people[0].rig : f === "walter" && page === "walter" ? people[1].rig : null;
    if (body && at) { body.getWorldPosition(v3); at = [v3.x, v3.z]; aimY = 0.75; cone = 9.5; onPerson = true; }
  }
  const houseTarget = introBeat === 3 ? 0.55 : introBeat !== null ? 0.34 : held ? 0.22 : at ? (onPerson ? 0.5 : 0.62) : 1;
  const ease = 1 - Math.exp(-dt / 0.25);                                            // about 0.6 s, like a lighting desk
  house += (houseTarget - house) * ease; spotOn += ((at ? 1 : 0) - spotOn) * ease;
  key.intensity = baseLight.key * house; hemi.intensity = baseLight.hemi * (0.35 + 0.65 * house); fill.intensity = 0.8 * house;
  backPage.material[4].emissiveIntensity = 0.25 * house;
  for (const sb of skyBands) { sb.mesh.material.emissiveIntensity = 0.18 * house; if (!calmNow) sb.mesh.material.map.offset.x = (sb.phase + t * sb.b.v * sb.side) % 1; }
  grade.uniforms.sat.value = baseLight.sat * (0.82 + 0.18 * house);
  const follow = 1 - Math.exp(-dt / 0.15);
  if (at) { spot.position.lerp(v3.set(at[0] + 1.2, 8, 7.5), follow); spot.target.position.lerp(v3.set(at[0], aimY, at[1]), follow); spot.angle += (THREE.MathUtils.degToRad(cone) - spot.angle) * follow; spot.penumbra = introBeat === 0 ? 0.35 : 0.6; }
  spot.intensity = spotOn * (introBeat === 2 ? 4.5 : introBeat !== null ? 9 : onPerson ? (night ? 8 : 7) : night ? 4 : 3.2);
  focusOn = onPerson && spotOn > 0.4;
  medGlow.material.opacity = introBeat === 1 ? 0.75 + 0.25 * Math.sin(t * 3) : hotRoom ? 0.25 * house : 0;
  if (postcardDrop >= 0) {
    const k = Math.min(1, (t - postcardDrop) / 0.9); postcardPivot.rotation.x = -(Math.PI / 2) * Math.exp(-5 * k) * Math.abs(Math.cos(k * 11));
    drawMap(THREE.MathUtils.clamp((t - postcardDrop - 0.5) / 1.3, 0, 1));
    if (t - postcardDrop > 1.9) { postcardDrop = -1; postcardPivot.rotation.x = 0; drawMap(1); }
  }
  const mapScale = introBeat === null ? 0.72 : 1;                                   // after the opening, smaller, still there
  postcardPivot.scale.setScalar(THREE.MathUtils.lerp(postcardPivot.scale.x, mapScale, 0.06));
  if (autoTurn && t >= autoTurn.at && !seq) { const s = autoTurn.side; autoTurn = null; turnTo(s); }
  if (openAt >= 0 && t >= openAt) { openAt = -1; setInside(true); }
  grade.uniforms.time.value = t % 100;
  if (!unseen) composer.render();
  requestAnimationFrame(frame);
}
scene.traverse((o) => { if (o.material) for (const m of [].concat(o.material)) addLeak(m); });
resize();
requestAnimationFrame((n) => { last = n; frame(n); });

return {
  update,
  turnTo,
  setFrame,
  setSubject,
  setActor,
  get shot() { return shotMode; },
  get wallFold() { return opened ? homes[page].wallFlap.p : 1; },   // 1 = Rosa's front wall stands, 0 = folded down
  get wallDown() { return opened && homes[page].wallFlap.target === 0 && homes[page].wallFlap.p < 0.12; },   // the front wall has folded down (Dec 10: the light lands after it)
  get camState() { return { ...cam, actor, W, H, fov: camera.fov, aspect: camera.aspect, camFit, freeRight }; },
  intro,
  get side() { return page; },
  // Where the follow spot stands on the page (client px), when it is on a person: the page's dimming leaves a hole there
  focusPoint() {
    if (!focusOn) return null;
    const r = canvas.getBoundingClientRect(), a = spot.target.position.clone().project(camera), b = spot.target.position.clone().setY(spot.target.position.y + 1.25).project(camera);
    const px = (v) => [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height];
    const [x, y] = px(a), [, y2] = px(b);
    return { x, y, r: Math.abs(y - y2) * 1.25 };
  },
  // Where a person on the stage is on the screen (client px): the foot of the figure, its head, and its height.
  // HeatCare's light (stage.js) waits beside them. Null when the person is not on the page that shows.
  figurePoint(who) {
    const body = page === "rosa" && who === "rosa" ? (rosaOut.visible ? rosaOut : people[0] && people[0].rig)
      : page === "rosa" && who === "elena" ? elena.hinge : page === "walter" && who === "walter" ? people[1] && people[1].rig : null;
    if (!body || !body.visible) return null;
    body.getWorldPosition(v3);
    const r = canvas.getBoundingClientRect(), a = v3.clone().project(camera), b = v3.clone().setY(v3.y + 1.15).project(camera);
    const px = (v) => [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height];
    const [x, y] = px(a), [hx, hy] = px(b);
    return { x, y, hx, hy, h: Math.abs(y - hy) };
  },
  // a new day: the stage keeps the old sky, then the night, then the new day, while the page is dimmed
  holdLook(l, isNight = false) { lookHold = l == null ? null : { l, n: isNight }; if (lookHold) applyLook(l, isNight, Boolean(acBroken)); },
  get turning() { return Boolean(seq); },
  setSound(on) { soundOn = on; if (on) { ac ||= new AudioContext(); ac.resume(); } },
};
}
