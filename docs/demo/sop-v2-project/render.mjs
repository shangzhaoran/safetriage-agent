import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';

const entry = path.resolve('src/index.ts');
const serveUrl = await bundle({entryPoint: entry});
const comp = await selectComposition({serveUrl, id: 'SafeTriageSOP'});
console.log('composition:', comp.id, comp.durationInFrames, 'frames @', comp.fps);
fs.mkdirSync('out', {recursive: true});

// act-boundary frame ranges (60fps, total 11786 frames)
const SEGS = [
  [0, 179],
  [180, 1248],
  [1249, 3493],
  [3494, 4550],
  [4551, 7519],
  [7520, 10305],
  [10306, 11785],
];
for (let i = 0; i < SEGS.length; i++) {
  const out = `out/seg${i}.mp4`;
  if (fs.existsSync(out)) {
    console.log('skip (exists)', out);
    continue;
  }
  const t0 = Date.now();
  await renderMedia({
    composition: comp,
    serveUrl,
    codec: 'h264',
    outputLocation: out,
    frameRange: SEGS[i],
  });
  console.log('done', out, SEGS[i], `${((Date.now() - t0) / 1000).toFixed(0)}s`);
}
console.log('ALL SEGMENTS DONE');
