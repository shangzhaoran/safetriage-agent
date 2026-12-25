import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';

const entry = path.resolve('src/index.ts');
const serveUrl = await bundle({entryPoint: entry});
const comp = await selectComposition({serveUrl, id: 'SafeTriageSOP'});
console.log('composition:', comp.id, comp.durationInFrames, 'frames @', comp.fps);
const jobs = JSON.parse(process.argv[2]);
fs.mkdirSync('prestills', {recursive: true});
for (const [frame, name] of jobs) {
  await renderStill({composition: comp, serveUrl, frame, output: `prestills/${name}.png`});
  console.log('done', name, 'frame', frame);
}
console.log('ALL DONE');
