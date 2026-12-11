// The four people of the demo as paper puppets, and their faces. One drawing for everything: the puppets on the
// paper stage, the face on each person's device and the faces on the relay line, so the same person always looks
// the same. Silhouettes are kept apart on purpose: Rosa's white bun and glasses, Elena's long blond hair, Dana's
// short black bob, Walter's cap. The pharmacist (A. Rivera, PharmD) is the woman of the ending paintings: black hair
// parted at the side and tied in a low bun, round gold glasses, a white coat over a green shirt (Dec 9).

const INK = "#5a3a28", CUT = "#fbf6ea";
export const PEOPLE = {
  rosa:   { name: "Rosa",   top: "#c98374", hair: "#f1efe9", skin: "#e7b48e", style: "bun",  extra: "glasses" },
  elena:  { name: "Elena",  top: "#4f9a8c", hair: "#e9c25a", skin: "#f3cfb1", style: "long" },
  dana:   { name: "Dana",   top: "#27467f", hair: "#1c1614", skin: "#d9a079", style: "bob",  extra: "phone" },
  walter: { name: "Walter", top: "#6f7f99", hair: "#e6e6e6", skin: "#e2b494", style: "cap" },
  pharmacist: { name: "Pharmacist", top: "#f6f7f9", hair: "#211c1e", skin: "#f1cfae", style: "lowbun", extra: "pharm" },
};

let seed = 11;
const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
function tooth(g, w, h) {                     // a little paper grain over a finished drawing
  g.save(); g.globalCompositeOperation = "source-atop"; g.strokeStyle = "rgba(90,58,40,.09)"; g.lineWidth = 1;
  for (let i = 0; i < (w * h) / 420; i++) { const x = rand() * w, y = rand() * h, a = rand() * 6.28, l = 3 + rand() * 8; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke(); }
  g.restore();
}

// A full puppet, 220 x 440, with a white die-cut margin. mood: 0 calm, 1 warm (pink cheeks), 2 hot (flushed, beads
// of sweat). Always a smile (Dec 7): uncomfortable at most, never distressed.
export function puppet(who, mood = 0, { hat = false } = {}) {
  const P = PEOPLE[who], W = 220, H = 440, c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d");
  const shape = (fill) => {
    const f = (col) => (fill ? col : CUT);
    const done = () => { g.fill(); if (!fill) g.stroke(); };
    // hair that falls behind the head and shoulders
    if (P.style === "long") { g.fillStyle = f(P.hair); g.beginPath(); g.roundRect(46, 56, 128, 196, [56, 56, 26, 26]); done(); }
    if (P.style === "bob") { g.fillStyle = f(P.hair); g.beginPath(); g.roundRect(48, 52, 124, 112, [58, 58, 18, 18]); done(); }
    if (P.style === "lowbun") { g.fillStyle = f(P.hair); g.beginPath(); g.arc(58, 148, 21, 0, 7); done(); }   // the bun, low behind her ear
    g.fillStyle = f("#3d4660"); g.beginPath(); g.roundRect(70, 300, 34, 120, 14); g.roundRect(116, 300, 34, 120, 14); done();
    g.fillStyle = f(P.top); g.beginPath(); g.roundRect(52, 160, 116, 170, 46); done();
    g.fillStyle = f(P.skin); g.beginPath(); g.arc(110, 108, 56, 0, 7); done();
    g.fillStyle = f(P.hair); g.beginPath();
    if (P.style === "bun") { g.arc(110, 96, 58, Math.PI * 1.05, Math.PI * 1.95); g.arc(110, 40, 26, 0, 7); }
    else if (P.style === "cap") { g.roundRect(54, 52, 112, 38, 16); g.roundRect(120, 76, 66, 16, 8); }
    else if (P.style === "long") { g.arc(110, 98, 60, Math.PI * 1.0, Math.PI * 2.0); g.moveTo(52, 100); g.quadraticCurveTo(84, 92, 104, 62); g.lineTo(60, 70); }
    else if (P.style === "bob") { g.arc(110, 100, 60, Math.PI * 1.0, Math.PI * 2.0); g.rect(56, 72, 108, 22); }
    else if (P.style === "lowbun") {              // parted at her left: one long sweep across the forehead, a short one on the other side
      g.arc(110, 100, 59, Math.PI * 0.94, Math.PI * 2.06);
      if (fill) { done(); g.fillStyle = P.skin; g.beginPath(); g.moveTo(63, 112); g.quadraticCurveTo(104, 104, 134, 66); g.quadraticCurveTo(150, 90, 159, 112); g.closePath(); }   // her forehead under the parting
    }
    else g.arc(110, 100, 58, Math.PI * 1.0, Math.PI * 2.0);
    done();
  };
  g.save(); g.lineJoin = "round"; g.lineWidth = 16; g.strokeStyle = CUT; shape(false); g.restore();
  shape(true);
  g.strokeStyle = INK; g.lineWidth = 3; g.fillStyle = INK;          // printed ink
  g.beginPath(); g.arc(92, 116, 4.5, 0, 7); g.arc(128, 116, 4.5, 0, 7); g.fill();
  if (mood >= 1) {                                                // cheeks
    g.fillStyle = mood >= 2 ? "rgba(214,72,52,.55)" : "rgba(222,110,90,.35)";
    g.beginPath(); g.ellipse(80, 134, 11, 7, 0, 0, 7); g.ellipse(140, 134, 11, 7, 0, 0, 7); g.fill(); g.fillStyle = INK;
  }
  // everyone smiles (user, Dec 7: they are doing okay); the heat shows only as warm cheeks and, when hot, sweat
  g.beginPath(); g.arc(110, 132, 12, 0.2, Math.PI - 0.2); g.stroke();
  if (mood >= 2) {
    g.fillStyle = "#7cc3ec"; g.strokeStyle = "#3d7fae"; g.lineWidth = 1.5;                   // beads of sweat
    for (const [x, y, r] of [[152, 88, 8], [163, 112, 6.5], [64, 96, 7]]) { g.beginPath(); g.moveTo(x, y - r * 1.9); g.quadraticCurveTo(x + r, y - r * 0.2, x, y + r); g.quadraticCurveTo(x - r, y - r * 0.2, x, y - r * 1.9); g.fill(); g.stroke(); }
    g.fillStyle = INK; g.strokeStyle = INK; g.lineWidth = 3;
  }
  g.beginPath(); g.moveTo(84, 176); g.quadraticCurveTo(110, 196, 136, 176); g.stroke();
  if (P.extra === "glasses") { g.lineWidth = 4; g.beginPath(); g.arc(92, 116, 13, 0, 7); g.moveTo(141, 116); g.arc(128, 116, 13, 0, 7); g.moveTo(105, 116); g.lineTo(115, 116); g.stroke(); }
  if (P.extra === "pharm") {                                       // green shirt in the coat's opening, lapels, a name bar; gold glasses
    g.fillStyle = "#7fa66e"; g.beginPath(); g.moveTo(84, 163); g.quadraticCurveTo(110, 176, 136, 163); g.lineTo(112, 232); g.lineTo(108, 232); g.closePath(); g.fill();
    g.strokeStyle = "#5f8553"; g.lineWidth = 2.5; g.beginPath(); g.moveTo(110, 186); g.lineTo(110, 230); g.stroke();
    g.strokeStyle = "#9aa8bb"; g.lineWidth = 4; g.beginPath(); g.moveTo(110, 232); g.lineTo(110, 322); g.moveTo(82, 164); g.lineTo(110, 232); g.lineTo(138, 164); g.stroke();
    g.fillStyle = "#2f7a54"; g.fillRect(126, 244, 26, 8);
    g.strokeStyle = "#c2942b"; g.lineWidth = 4; g.beginPath(); g.arc(92, 116, 14, 0, 7); g.moveTo(142, 116); g.arc(128, 116, 14, 0, 7); g.moveTo(106, 114); g.quadraticCurveTo(110, 110, 114, 114); g.stroke();
    g.fillStyle = "rgba(226,120,104,.3)"; g.beginPath(); g.ellipse(78, 137, 10, 6, 0, 0, 7); g.ellipse(142, 137, 10, 6, 0, 0, 7); g.fill();
    g.strokeStyle = INK; g.fillStyle = INK; g.lineWidth = 3;
  }
  if (P.extra === "coat") { g.strokeStyle = "#9aa8bb"; g.lineWidth = 4; g.beginPath(); g.moveTo(110, 168); g.lineTo(110, 320); g.moveTo(80, 166); g.lineTo(110, 210); g.lineTo(140, 166); g.stroke(); g.fillStyle = "#2f7a54"; g.fillRect(124, 226, 26, 8); }
  if (P.extra === "phone") { g.fillStyle = "#1c2333"; g.beginPath(); g.roundRect(150, 190, 34, 58, 6); g.fill(); g.fillStyle = "#8ad0ff"; g.fillRect(155, 197, 24, 38); }
  if (hat) {                                                        // a straw sun hat, for going out in the heat
    g.fillStyle = CUT; g.beginPath(); g.ellipse(110, 68, 86, 20, 0, 0, 7); g.fill(); g.beginPath(); g.roundRect(66, 22, 88, 56, [30, 30, 6, 6]); g.fill();
    g.fillStyle = "#e3c27a"; g.beginPath(); g.ellipse(110, 68, 78, 14, 0, 0, 7); g.fill(); g.beginPath(); g.roundRect(72, 28, 76, 46, [26, 26, 4, 4]); g.fill();
    g.fillStyle = "#b9603f"; g.fillRect(72, 58, 76, 9);
    g.strokeStyle = "rgba(90,58,40,.35)"; g.lineWidth = 2; for (let x = 80; x < 146; x += 10) { g.beginPath(); g.moveTo(x, 32); g.lineTo(x, 56); g.stroke(); }
  }
  tooth(g, W, H);
  return c;
}

// The face: head and shoulders of the same puppet, in a round paper badge with a white cut edge.
const faces = {};
export function face(who) {
  if (faces[who]) return faces[who];
  const S = 160, c = document.createElement("canvas"); c.width = c.height = S; const g = c.getContext("2d");
  g.fillStyle = CUT; g.beginPath(); g.arc(S / 2, S / 2, S / 2, 0, 7); g.fill();
  g.save(); g.beginPath(); g.arc(S / 2, S / 2, S / 2 - 7, 0, 7); g.clip();
  g.fillStyle = who === "pharmacy" ? "#e9f3ee" : "#f4e7d2"; g.fillRect(0, 0, S, S);
  if (who === "pharmacy") {                    // the pharmacy has no face: its green cross
    g.fillStyle = "#2f7a54"; g.beginPath(); g.roundRect(48, 48, 64, 64, 12); g.fill();
    g.fillStyle = "#fff"; g.fillRect(72, 56, 16, 48); g.fillRect(56, 72, 48, 16);
  } else {
    g.drawImage(puppet(who), 10, 6, 200, 200, 0, 0, S, S);       // the head sits in the top of the puppet
  }
  g.restore();
  return (faces[who] = c.toDataURL());
}
