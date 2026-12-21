// The gentle darkening where a thing meets the ground: a soft patch under its footprint.
import React, {useMemo} from 'react';
import {CanvasTexture} from 'three';

let tex: CanvasTexture | null = null;
const soft = (): CanvasTexture => {
  if (tex) return tex;
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  g.filter = 'blur(16px)';
  g.fillStyle = '#000';
  g.fillRect(48, 48, 160, 160);
  tex = new CanvasTexture(c);
  return tex;
};

/** `size`: the footprint [w, d]; the patch spreads a little past it. */
export const Contact: React.FC<{size: [number, number]; at?: [number, number, number]; color?: string; strength?: number; spread?: number}> = ({size, at = [0, 0, 0], color = '#1E2B45', strength = 0.45, spread = 1}) => {
  const map = useMemo(soft, []);
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[at[0], at[1] + 0.006, at[2]]} scale={[(size[0] + 0.5 * spread) * 1.45, (size[1] + 0.5 * spread) * 1.45, 1]} renderOrder={1}>
      <planeGeometry args={[1, 1]} />
      <meshBasicMaterial color={color} alphaMap={null} map={null} transparent opacity={strength} depthWrite={false} onBeforeCompile={(sh) => {
        sh.uniforms.uSoft = {value: map};
        sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vSoft;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvSoft = uv;');
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vSoft;\nuniform sampler2D uSoft;').replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.a *= texture2D(uSoft, vSoft).a;');
      }} />
    </mesh>
  );
};
