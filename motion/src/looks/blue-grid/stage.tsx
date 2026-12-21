// What Blue Grid's machine and its scenes share: the palette, the printed blue sheet, the glowing flow lines, and the
// words over the picture (the title, the number, the callouts, the measuring lines).
import React from 'react';
import {AdditiveBlending, CanvasTexture, Color, ShaderMaterial, SRGBColorSpace} from 'three';
import {clamp, easeOutCubic, mix} from '../../kit/ease';
import {measureText, TypeSpec} from '../../kit/measure';
import {seeded} from '../../kit/random';
import {FPS, H, SAFE, W} from '../../kit/safe';
import {springAt} from '../../kit/spring';

export const C = {
  pool: '#1E5A9C', mid: '#0B417D', edge: '#042D61', grid: '#3B74B4', clay: '#EAEEF2', cut: '#BCC8D5', blade: '#D2DBE5', seam: '#45515F', cool: '#F38F3F', hot: '#F25148', ink: '#F4F7FB',
};
/** What the scenes add: asphalt and earth (so white things stand out on them) and water. */
export const S = {road: '#5C6E86', soil: '#8296B0', rock: '#5D7798', water: '#5E97D6', foam: '#CFE2F6'};
export const PALETTE = Object.values(C);
export const TITLE: TypeSpec = {family: 'Montserrat', weight: 600, size: 72, tracking: -0.01};
export const WORD: TypeSpec = {family: 'Montserrat', weight: 600, size: 40, tracking: 0.12};

let sheet: CanvasTexture | null = null;
/** The blue sheet: a pool of light behind the model, a printed grid every 66 px and a fainter line between. */
export const sheetOf = (): CanvasTexture => {
  if (sheet) return sheet;
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d')!;
  const r = g.createRadialGradient(540, 820, 60, 540, 820, 1240);
  r.addColorStop(0, C.pool);
  r.addColorStop(0.45, C.mid);
  r.addColorStop(1, C.edge);
  g.fillStyle = r;
  g.fillRect(0, 0, W, H);
  const rnd = seeded(11);
  g.fillStyle = C.grid;
  const run = (along: number, vertical: boolean, strong: number) => {
    for (let s = 0; s < (vertical ? H : W); s += 60) { // a little uneven, like a printed sheet
      g.globalAlpha = strong * (0.72 + 0.5 * rnd());
      if (vertical) g.fillRect(along, s, 2, 60);
      else g.fillRect(s, along, 60, 2);
    }
  };
  for (let k = 0; k * 33 < H; k++) {
    const strong = k % 2 ? 0.13 : 0.36;
    if (k * 33 + 12 < W) run(k * 33 + 12, true, strong);
    run(k * 33 + 24, false, strong);
  }
  g.globalAlpha = 1;
  const img = g.getImageData(0, 0, W, H);
  for (let i = 0; i < W * H; i++) {
    const v = (rnd() - 0.5) * 5; // so the pool never bands
    for (let k = 0; k < 3; k++) img.data[i * 4 + k] += v;
  }
  g.putImageData(img, 0, 0);
  sheet = new CanvasTexture(c);
  sheet.colorSpace = SRGBColorSpace;
  return sheet;
};

export const flowMaterial = () =>
  new ShaderMaterial({
    uniforms: {uHead: {value: 0}, uRun: {value: 0}, uLen: {value: 1}, uHeat: {value: [2, 3]}, uCool: {value: new Color(C.cool)}, uHot: {value: new Color(C.hot)}, uSeed: {value: 0}, uTip: {value: 1}, uTail: {value: -1}, uSoft: {value: 0}},
    vertexShader: 'varying float vS;\nvoid main() { vS = uv.x; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying float vS;
uniform float uHead, uRun, uLen, uSeed, uTip, uTail;
uniform vec2 uHeat;
uniform vec3 uCool, uHot;
void main() {
  if (vS > uHead || vS < uTail) discard;
  vec3 c = mix(uCool, uHot, smoothstep(uHeat.x, uHeat.y, vS));
  float wave = fract(vS * uLen / 2.3 - uRun * 0.11 + uSeed);
  float pulse = smoothstep(0.55, 0.93, wave) * (1.0 - smoothstep(0.93, 1.0, wave));
  float tip = uTip * smoothstep(uHead - 0.5 / uLen, uHead, vS);
  vec3 hotter = mix(c, vec3(1.0, 0.8, 0.5), 0.35 * pulse + 0.6 * tip);
  gl_FragColor = vec4(hotter * (1.15 + 0.5 * pulse + 2.4 * tip), 1.0);
}`,
  });

/** The soft halo round a flow line: a wider tube, thick in its middle and gone at its sides. */
export const haloMaterial = (line: ShaderMaterial) =>
  new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending, uniforms: line.uniforms,
    vertexShader: 'varying float vS;\nvarying vec3 vN;\nvarying vec3 vE;\nvoid main() { vS = uv.x; vec4 p = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal); vE = normalize(-p.xyz); gl_Position = projectionMatrix * p; }',
    fragmentShader: `varying float vS;
varying vec3 vN;
varying vec3 vE;
uniform float uHead, uRun, uLen, uSeed, uTail, uSoft;
uniform vec2 uHeat;
uniform vec3 uCool, uHot;
void main() {
  if (vS > uHead || vS < uTail) discard;
  float wave = fract(vS * uLen / 2.3 - uRun * 0.11 + uSeed);
  float pulse = smoothstep(0.45, 0.93, wave) * (1.0 - smoothstep(0.93, 1.0, wave));
  float soft = pow(clamp(abs(dot(normalize(vN), normalize(vE))), 0.0, 1.0), 4.0); // clamped: edge-on triangles overshoot
  if (uSoft > 0.0) soft *= smoothstep(max(uTail, 0.0), max(uTail, 0.0) + uSoft, vS) * smoothstep(uHead, uHead - uSoft * 0.5, vS); // gone at the line's ends
  gl_FragColor = vec4(mix(uCool, uHot, smoothstep(uHeat.x, uHeat.y, vS)) * soft * (0.22 + 0.32 * pulse), 1.0);
}`,
  });


// --- the words over the picture ---------------------------------------------------------------------------------------

export const TITLE_TOP = 250;
const SHADOW = '0 3px 14px rgba(2,20,48,0.55)';
const font = (t: TypeSpec, size = t.size): React.CSSProperties => ({fontFamily: `"${t.family}"`, fontWeight: t.weight, fontSize: size, letterSpacing: `${t.tracking ?? 0}em`, whiteSpace: 'pre'});

export const TitleLayer: React.FC<{lines: string[]; size: number}> = ({lines, size}) => (
  <>
    {lines.map((text, n) => (
      <div key={n} style={{position: 'absolute', left: SAFE.x0, top: TITLE_TOP + n * size * 1.14, lineHeight: `${size * 1.14}px`, color: C.ink, ...font(TITLE, size), textShadow: SHADOW}}>{text}</div>
    ))}
  </>
);

/** A number that counts in the title's place, its small name over it: digits in cells of one width, so nothing jitters. */
export const NAME: TypeSpec = {family: 'Montserrat', weight: 600, size: 36, tracking: 0.12};
export const NUMBER: TypeSpec = {family: 'Montserrat', weight: 700, size: 124, tracking: -0.02};
export const UNIT: TypeSpec = {family: 'Montserrat', weight: 600, size: 58, tracking: 0};
export const NUMBER_TOP = TITLE_TOP + 46;
const cell = (ch: string, first = false) => first ? measureText(ch, {...NUMBER, tracking: 0}) * 0.97 : measureText(ch >= '0' && ch <= '9' ? '0' : ch, {...NUMBER, tracking: 0}) * (ch >= '0' && ch <= '9' ? 0.97 : 1);
export const numberWidth = (text: string, unit: string) => text.split('').reduce((sum, ch, i) => sum + cell(ch, !i), 0) + (unit ? 20 + measureText(unit, UNIT) : 0);
export const grouped = (v: number) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');

export const NumberLayer: React.FC<{name: string; text: string; unit: string; color: string; pop: number}> = ({name, text, unit, color, pop}) => (
  <>
    <div style={{position: 'absolute', left: SAFE.x0, top: TITLE_TOP, lineHeight: '44px', color: C.ink, ...font(NAME), textShadow: SHADOW}}>{name.toUpperCase()}</div>
    <div style={{position: 'absolute', left: SAFE.x0, top: NUMBER_TOP, height: 136, display: 'flex', alignItems: 'baseline', transform: `scale(${pop})`, transformOrigin: '0 60%', color, ...font({...NUMBER, tracking: 0}), lineHeight: '136px', textShadow: SHADOW}}>
      {text.split('').map((ch, i) => <span key={i} style={{display: 'inline-block', width: cell(ch, !i), textAlign: i ? 'center' : 'left', marginLeft: i ? 0 : ch === '1' ? -4 : -7}}>{ch}</span>)}
      <span style={{...font(UNIT), marginLeft: 20, color: C.ink}}>{unit}</span>
    </div>
  </>
);

/** A callout: a dot on the part, a hairline to a rule, the word springing up onto it, and a smaller line under the rule. */
export type Callout = {dot: [number, number]; ruleY: number; x0: number; x1: number; textX: number; textY: number; width: number; word: string; up: boolean; line?: string};
export const LINE: TypeSpec = {family: 'Montserrat', weight: 600, size: 34, tracking: 0};

export const CalloutLayer: React.FC<{f: number; calls: Callout[]; ats: number[]}> = ({f, calls, ats}) => (
  <>
    <svg width={W} height={H} style={{position: 'absolute', filter: 'drop-shadow(0 1px 3px rgba(2,20,48,0.5))'}}>
      {calls.map((c, k) => {
        const at = ats[k];
        if (f < at) return null;
        const q = clamp((f - at - 2) / 9);
        const down = easeOutCubic(clamp(q / 0.55));
        const across = easeOutCubic(clamp((q - 0.45) / 0.55));
        const side = Math.abs(c.x0 - c.dot[0]) < Math.abs(c.x1 - c.dot[0]) ? c.x1 : c.x0;
        const back = side === c.x1 ? Math.min(c.x0, c.dot[0]) : Math.max(c.x1, c.dot[0]);
        return (
          <g key={k} stroke={C.ink} strokeWidth={2.4} fill="none">
            <line x1={c.dot[0]} y1={c.dot[1]} x2={c.dot[0]} y2={mix(c.dot[1], c.ruleY, down)} />
            {across > 0 && <line x1={back} y1={c.ruleY} x2={mix(c.dot[0], side, across)} y2={c.ruleY} />}
            <circle cx={c.dot[0]} cy={c.dot[1]} r={7.5 * springAt(f, at, FPS, 'pop')} fill={C.ink} stroke={C.seam} strokeWidth={2.4} />
          </g>
        );
      })}
    </svg>
    {calls.map((c, k) => {
      const at = ats[k] + 8;
      if (f < at) return null;
      const h = 52;
      const show = springAt(f, at, FPS, 'pop');
      const word = (
        <div key={k} style={{position: 'absolute', left: c.textX - 10, top: c.textY - h / 2 - (c.up ? 14 : 0), height: h + 14, width: c.width + 60, overflow: 'hidden'}}>
          <div style={{position: 'absolute', left: 10, top: c.up ? 14 : 0, height: h, lineHeight: `${h}px`, color: C.ink, ...font(WORD), textShadow: '0 2px 8px rgba(2,20,48,0.6)', transform: `translateY(${(c.up ? 1 : -1) * (1 - show) * (h + 14)}px)`}}>
            {c.word}
          </div>
        </div>
      );
      if (!c.line) return word;
      return (
        <React.Fragment key={k}>
          {word}
          <div style={{position: 'absolute', left: c.textX - 10, top: c.up ? c.ruleY - 50 : c.ruleY + 60, height: 48, width: 560, overflow: 'hidden'}}>
            <div style={{position: 'absolute', left: 10, top: 2, lineHeight: '44px', color: C.ink, ...font(LINE), textShadow: '0 2px 8px rgba(2,20,48,0.6)', transform: `translateY(${(c.up ? 1 : -1) * (1 - springAt(f, at + 3, FPS, 'snap')) * 56}px)`}}>{c.line}</div>
          </div>
        </React.Fragment>
      );
    })}
  </>
);

/** A measuring line between two places on the frame: end ticks, arrowheads, marks along it. `grow` 0-1 from its start. */
export type Dim = {a: [number, number]; b: [number, number]; grow: number; tick?: number; marks?: number[]; color?: string};
export const DimLayer: React.FC<{dims: Dim[]}> = ({dims}) => (
  <svg width={W} height={H} style={{position: 'absolute', filter: 'drop-shadow(0 1px 3px rgba(2,20,48,0.55))'}}>
    {dims.filter((d) => d.grow > 0.004).map((d, k) => {
      const b: [number, number] = [mix(d.a[0], d.b[0], d.grow), mix(d.a[1], d.b[1], d.grow)];
      const len = Math.hypot(b[0] - d.a[0], b[1] - d.a[1]) || 1;
      const [ux, uy] = [(b[0] - d.a[0]) / len, (b[1] - d.a[1]) / len];
      const t = d.tick ?? 22;
      const head = Math.min(20, len / 3);
      const tip = ([x, y]: [number, number], s: 1 | -1) => `${x},${y} ${x + s * ux * head - uy * head * 0.36},${y + s * uy * head + ux * head * 0.36} ${x + s * ux * head + uy * head * 0.36},${y + s * uy * head - ux * head * 0.36}`;
      const across = ([x, y]: [number, number], r: number) => <line x1={x - uy * r} y1={y + ux * r} x2={x + uy * r} y2={y - ux * r} />;
      const color = d.color ?? C.ink;
      return (
        <g key={k} stroke={color} strokeWidth={3.4} fill={color}>
          <line x1={d.a[0]} y1={d.a[1]} x2={b[0]} y2={b[1]} />
          {across(d.a, t)}
          {across(b, t)}
          {(d.marks ?? []).filter((m) => m <= d.grow).map((m) => <React.Fragment key={m}>{across([mix(d.a[0], d.b[0], m), mix(d.a[1], d.b[1], m)], t * 0.6)}</React.Fragment>)}
          <polygon points={tip(d.a, 1)} strokeWidth={0} />
          <polygon points={tip(b, -1)} strokeWidth={0} />
        </g>
      );
    })}
  </svg>
);
