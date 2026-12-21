// Renders shots for tools/make/motion.py: `node scripts/render.mjs job.json`.
// job.json: {"gl": "angle" | "swangle" | null, "concurrency": n | null,
//            "shots": [{"id", "composition", "props", "out", "plan_out", "still": frame (optional: a PNG of one frame),
//                       "only": "plan" (optional: nothing is drawn, its plan is told in the event)}]}
// Bundles the project once per version of its code (kept in .bundle/<version>), opens one browser, and for each shot
// writes its plan (the beat log: beats, text boxes, palette, the frame it rests from) and its video (H.264, no sound)
// or one still. Prints one JSON line per event, for the bridge to read.
import {bundle} from '@remotion/bundler';
import {openBrowser, renderMedia, renderStill, selectComposition} from '@remotion/renderer';
import {createHash} from 'node:crypto';
import {copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, utimesSync, writeFileSync} from 'node:fs';
import {basename, dirname, join, relative, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const log = (o) => process.stdout.write(`${JSON.stringify(o)}\n`);

/** The version of the code: everything that changes what a shot looks like (the looks, fonts, packages, encoding). With
 * `look`: only what that look's shots are made of (the other looks' folders left out: no look uses another's). */
export const codeVersion = (look = null) => {
  const looks = join(root, 'src', 'looks');
  const h = createHash('sha1');
  const walk = (dir) => {
    for (const name of readdirSync(dir).sort()) {
      const p = join(dir, name);
      if (look && dir === looks && name !== look) continue;
      if (statSync(p).isDirectory()) walk(p);
      else {
        h.update(relative(root, p).replaceAll('\\', '/'));
        h.update(readFileSync(p));
      }
    }
  };
  walk(join(root, 'src'));
  walk(join(root, 'public'));
  h.update(readFileSync(join(root, 'package-lock.json')));
  h.update(readFileSync(fileURLToPath(import.meta.url))); // this script: how shots are encoded
  return h.digest('hex').slice(0, 16);
};

/** Milliseconds since a folder was last built or used; 0 when it's gone (another render has just put it in place). */
const idle = (dir) => {
  try { return Date.now() - statSync(dir).mtimeMs; } catch { return 0; }
};

const main = async () => {
  if (process.argv[2] === '--version') {
    const looks = readdirSync(join(root, 'src', 'looks'));
    log({version: codeVersion(), looks: Object.fromEntries(looks.map((look) => [look, codeVersion(look)]))});
    return;
  }
  const job = JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const version = codeVersion();
  const outDir = join(root, '.bundle', version);
  if (!existsSync(join(outDir, 'index.html'))) {
    const t0 = Date.now();
    const mine = join(root, '.bundle', `new-${process.pid}`); // built apart, then put in place: two renders may start at once
    await bundle({entryPoint: join(root, 'src', 'index.ts'), outDir: mine, publicDir: join(root, 'public')});
    const drop = (dir) => {
      try { rmSync(dir, {recursive: true, force: true}); } catch { /* in use: the next build clears it */ }
    };
    try {
      renameSync(mine, outDir);
    } catch (e) {
      drop(mine);
      if (!existsSync(join(outDir, 'index.html'))) throw e; // the other render put the same one there first
    }
    log({event: 'bundled', version, seconds: (Date.now() - t0) / 1000});
    for (const old of readdirSync(join(root, '.bundle'))) { // older code's bundles, and builds that were cut off
      const dir = join(root, '.bundle', old);
      if (old !== version && idle(dir) > 2 * 3600 * 1000) drop(dir); // (one used lately may have a render still on it)
    }
  }
  try { utimesSync(outDir, new Date(), new Date()); } catch { /* only says it's in use */ }
  for (const file of job.assets ?? []) { // pictures baked for these shots (Red Relief's maps): served as shots/<name>
    mkdirSync(join(outDir, 'public', 'shots'), {recursive: true});
    copyFileSync(file, join(outDir, 'public', 'shots', basename(file)));
  }
  const gl = job.gl ?? (process.platform === 'linux' ? 'swangle' : 'angle');
  const chromiumOptions = {gl};
  const browser = await openBrowser('chrome', {chromiumOptions});
  try {
    for (const shot of job.shots) {
      const t0 = Date.now();
      const composition = await selectComposition({
        serveUrl: outDir,
        id: shot.composition,
        inputProps: shot.props,
        puppeteerInstance: browser,
        chromiumOptions,
      });
      const plan = composition.props.plan ?? null;
      if (shot.only === 'plan') { // what it would do: for Agent 3B, before anything is drawn
        log({event: 'planned', id: shot.id, plan});
        continue;
      }
      if (shot.plan_out) {
        mkdirSync(dirname(shot.plan_out), {recursive: true});
        writeFileSync(shot.plan_out, JSON.stringify({version, gl, ...plan}, null, 1));
      }
      mkdirSync(dirname(shot.out), {recursive: true});
      if (Number.isInteger(shot.still)) {
        await renderStill({
          composition, serveUrl: outDir, output: shot.out, inputProps: shot.props, frame: shot.still,
          puppeteerInstance: browser, chromiumOptions, imageFormat: 'png',
        });
      } else {
        await renderMedia({
          composition, serveUrl: outDir, codec: 'h264', outputLocation: shot.out, inputProps: shot.props,
          puppeteerInstance: browser, chromiumOptions, concurrency: job.concurrency ?? null,
          imageFormat: 'jpeg', jpegQuality: 95, crf: 15, pixelFormat: 'yuv420p', muted: true,
          colorSpace: 'bt709', // (standard HD colours; left alone, the frames' JPEG range and old-TV matrix go into the file)
        });
      }
      log({event: 'shot', id: shot.id, out: shot.out, frames: composition.durationInFrames,
        seconds: (Date.now() - t0) / 1000, problems: plan?.problems ?? []});
    }
  } finally {
    await browser.close({silent: true});
  }
};

main().catch((e) => {
  log({event: 'error', message: String(e?.stack ?? e).slice(0, 4000)});
  process.exit(1);
});
