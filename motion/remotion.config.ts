// Settings for the Remotion command line (the Studio, `npx remotion render`). tools/make/motion.py renders through
// scripts/render.mjs, which sets the same things itself.
import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setColorSpace('bt709');
Config.setChromiumOpenGlRenderer(process.platform === 'linux' ? 'swangle' : 'angle');
