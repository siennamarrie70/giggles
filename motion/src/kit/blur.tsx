// Real motion blur for a 3D look: the frame is drawn several times with everything where it was at moments inside the
// shutter, and the pictures averaged in light (not in screen values), as a camera does. `pose(f)` puts every moving
// thing (and the camera) where it belongs at frame `f`, which may be a fraction.
import {useFrame} from '@react-three/fiber';
import React, {useMemo} from 'react';
import {
  Camera, HalfFloatType, Mesh, NoBlending, OrthographicCamera, PlaneGeometry, Scene, ShaderMaterial, Vector4, WebGLRenderTarget,
} from 'three';
import {H, W} from './safe';

const VERT = 'varying vec2 vUv;\nvoid main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';

const makeParts = () => {
  const one = new WebGLRenderTarget(W, H, {type: HalfFloatType, samples: 4});
  const sums = [0, 1].map(() => new WebGLRenderTarget(W, H, {type: HalfFloatType, depthBuffer: false}));
  const add = new ShaderMaterial({
    uniforms: {uSum: {value: null}, uOne: {value: null}, uShare: {value: 1}}, depthTest: false, depthWrite: false, blending: NoBlending, vertexShader: VERT,
    fragmentShader: 'varying vec2 vUv;\nuniform sampler2D uSum;\nuniform sampler2D uOne;\nuniform float uShare;\nvoid main() { gl_FragColor = texture2D(uSum, vUv) + texture2D(uOne, vUv) * uShare; }',
  });
  const show = new ShaderMaterial({
    uniforms: {uSum: {value: null}, uTilt: {value: new Vector4(0, 1, 1, 0)}}, depthTest: false, depthWrite: false, blending: NoBlending, vertexShader: VERT,
    fragmentShader: `varying vec2 vUv;\nuniform sampler2D uSum; uniform vec4 uTilt;
void main() {
  vec4 c = texture2D(uSum, vUv);
  float y = 1.0 - vUv.y;
  float r = uTilt.w * smoothstep(0.0, uTilt.z, max(uTilt.x - y, y - uTilt.y));
  if (r > 0.5) { // out of focus: a disc of the picture round this point
    vec4 s = c; float n = 1.0;
    for (int k = 1; k <= 56; k++) {
      float a = float(k) * 2.39996323, d = sqrt(float(k) / 56.0) * r;
      s += texture2D(uSum, vUv + vec2(cos(a), sin(a)) * d / vec2(${W.toFixed(1)}, ${H.toFixed(1)})); n += 1.0;
    }
    c = s / n;
  }
  float a = clamp(c.a, 0.0, 1.0);
  gl_FragColor = vec4(a > 0.0 ? c.rgb / a : vec3(0.0), a);
  #include <colorspace_fragment>
  gl_FragColor.rgb *= a;
}`,
  });
  const quad = new Mesh(new PlaneGeometry(2, 2), add);
  quad.frustumCulled = false;
  const stage = new Scene();
  stage.add(quad);
  return {one, sums, add, show, quad, stage, cam: new OrthographicCamera(-1, 1, 1, -1, 0, 1) as Camera};
};

/** A tilt-shift lens: sharp between two heights on the frame (px), going soft over `soft` px, up to `blur` px. */
export type Tilt = {from: number; to: number; soft: number; blur: number};

/** Draws the scene itself (nothing else may): blurred while `moving`, once when still. `shutter`: frames it's open. */
export const MotionBlur: React.FC<{frame: number; pose: (f: number) => void; moving: boolean; samples?: number; shutter?: number; tilt?: Tilt}> = ({frame, pose, moving, samples = 12, shutter = 0.5, tilt}) => {
  const parts = useMemo(makeParts, []);
  useFrame(({gl, scene, camera}) => {
    if (!moving && !tilt) {
      pose(frame);
      scene.updateMatrixWorld(true);
      gl.setRenderTarget(null);
      gl.render(scene, camera);
      return;
    }
    const {one, sums, add, show, quad, stage, cam} = parts;
    gl.setRenderTarget(sums[0]);
    gl.clear();
    let k = 0;
    const n = moving ? samples : 1;
    for (let i = 0; i < n; i++) {
      pose(moving ? frame - shutter * (1 - (i + 0.5) / n) : frame); // the shutter closes on this frame
      scene.updateMatrixWorld(true);
      gl.setRenderTarget(one);
      gl.clear();
      gl.render(scene, camera);
      quad.material = add;
      add.uniforms.uSum.value = sums[k].texture;
      add.uniforms.uOne.value = one.texture;
      add.uniforms.uShare.value = 1 / n;
      k = 1 - k;
      gl.setRenderTarget(sums[k]);
      gl.render(stage, cam);
    }
    quad.material = show;
    show.uniforms.uSum.value = sums[k].texture;
    if (tilt) show.uniforms.uTilt.value.set(tilt.from / H, tilt.to / H, tilt.soft / H, tilt.blur);
    gl.setRenderTarget(null);
    gl.render(stage, cam);
  }, 1);
  return null;
};
