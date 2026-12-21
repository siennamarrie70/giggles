// A plain studio for shiny things to reflect (three.js's own neutral room: softboxes on grey), made once per canvas.
import {useThree} from '@react-three/fiber';
import React, {useLayoutEffect} from 'react';
import {PMREMGenerator} from 'three';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';

export const Studio: React.FC<{strength?: number; turn?: number}> = ({strength = 0.5, turn = 0}) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  useLayoutEffect(() => {
    const pm = new PMREMGenerator(gl);
    const made = pm.fromScene(new RoomEnvironment(), 0.03);
    scene.environment = made.texture;
    return () => {
      scene.environment = null;
      made.dispose();
      pm.dispose();
    };
  }, [gl, scene]);
  useLayoutEffect(() => {
    scene.environmentIntensity = strength;
    scene.environmentRotation.set(0, turn, 0);
  }, [scene, strength, turn]);
  return null;
};
