const fs = require('fs');
const path = require('path');
const dir = process.argv[2];
const names = process.argv.slice(3);
const out = {};
for (const n of names) {
  const f = path.join(dir, n + '.dc.html');
  if (!fs.existsSync(f)) { out[n] = { missing: true }; continue; }
  const html = fs.readFileSync(f, 'utf8');
  const tpl = (html.match(/<dc-import name="([^"]+)"/) || [])[1];
  const m = html.match(/<script type="text\/x-dc" data-dc-script[^>]*>([\s\S]*?)<\/script>/);
  const src = m[1].replace(/class Component extends DCLogic/, 'class Component');
  const DCLogic = class { constructor(p) { this.props = p || {}; } };
  const Component = eval('(function(){ ' + src + '; return Component; })()'.replace('(function(){ ', '(function(DCLogic){ ').replace('; return Component; })()', '; return Component; })'))(DCLogic);
  const inst = new Component(); 
  const vals = inst.renderVals();
  out[n] = { tpl, vals };
}
process.stdout.write(JSON.stringify(out));
