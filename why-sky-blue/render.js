// Usage: node render.js TIMING.json OUTDIR [fps] [onlyTimesCSV]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [timingF, out, fpsS, only] = process.argv.slice(2);
  const fps = +(fpsS || 30), timing = JSON.parse(fs.readFileSync(timingF));
  const script = JSON.parse(fs.readFileSync(path.join(__dirname, 'script.json')));
  const total = 60.0;
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + path.join(__dirname, 'scene.html'));
  await p.evaluate(() => document.fonts.load('900 64px "Inter Display"'));
  await p.evaluate(([tm, sc]) => window.init(tm, sc), [timing, script]);
  const times = only ? only.split(',').map(Number) : [...Array(Math.round(total * fps)).keys()].map(i => i / fps);
  const cv = await p.$('canvas');
  for (let i = 0; i < times.length; i++) {
    await p.evaluate(t => window.render(t), times[i]);
    await cv.screenshot({ path: path.join(out, only ? `still_${times[i]}.png` : `f${String(i).padStart(5, '0')}.png`) });
    if (i % 300 === 0) console.log('frame', i, '/', times.length);
  }
  await b.close();
})();
