// 와이어프레임 템플릿의 renderVals를 실행해 정적 HTML로 펼친다(미리보기 근사).
// 플랫폼 런타임(support.js)이 없으므로 sc-if/sc-for/{{ }}만 처리한다.
const fs = require('fs');
const path = require('path');

const WF_DIR = process.argv[2];       // .../scratchpad/wf/project (직접 실행 시)
const OUT = process.argv[3];          // 출력 폴더 (직접 실행 시)

const read = (f) => fs.readFileSync(f, 'utf8');

function scriptOf(html) {
  const m = html.match(/<script type="text\/x-dc" data-dc-script[^>]*>([\s\S]*?)<\/script>/);
  return m ? m[1] : '';
}
function propsOfScreen(html) {
  const m = html.match(/<script type="text\/x-dc" data-dc-script[^>]*>([\s\S]*?)<\/script>/);
  return m ? m[1] : '';
}
function templateNameOf(html) {
  const m = html.match(/<dc-import name="([^"]+)"/);
  return m ? m[1] : null;
}

// 템플릿 본문과 스타일
function templateParts(tplHtml) {
  const style = (tplHtml.match(/<helmet>([\s\S]*?)<\/helmet>/) || ['', ''])[1];
  const body = (tplHtml.match(/<x-dc>([\s\S]*?)<\/x-dc>/) || ['', ''])[1].replace(/<helmet>[\s\S]*?<\/helmet>/, '');
  // 템플릿 자체의 <script> 블록 제거
  const markup = body.split('<script')[0];
  return { style, markup };
}

function lookup(expr, scope) {
  const parts = expr.trim().split('.');
  let v = scope;
  for (const p of parts) {
    if (v === undefined || v === null) return undefined;
    v = v[p];
  }
  return v;
}

// 중첩된 sc-if / sc-for 블록의 닫는 태그 위치 찾기
function matchClose(str, tag, from) {
  const openRe = new RegExp('<sc-' + tag + '\\b', 'g');
  const closeTag = '</sc-' + tag + '>';
  let depth = 1;
  let pos = from;
  while (true) {
    const closeIdx = str.indexOf(closeTag, pos);
    if (closeIdx < 0) throw new Error('unclosed sc-' + tag);
    openRe.lastIndex = pos;
    const om = openRe.exec(str);
    if (om && om.index < closeIdx) {
      depth++;
      pos = om.index + 1;
    } else {
      depth--;
      if (depth === 0) return closeIdx;
      pos = closeIdx + closeTag.length;
    }
  }
}

function attr(tagText, name) {
  const m = tagText.match(new RegExp(name + '="([^"]*)"'));
  return m ? m[1] : null;
}
function braceExpr(v) {
  const m = v && v.match(/^\{\{\s*([^}]+?)\s*\}\}$/);
  return m ? m[1] : v;
}

function subst(text, scope) {
  return text.replace(/\{\{\s*([^}]+?)\s*\}\}/g, (_, e) => {
    const v = lookup(e, scope);
    if (v === undefined || v === null || typeof v === 'function' || typeof v === 'object') return '';
    return String(v);
  });
}

function renderNodes(str, scope) {
  let out = '';
  let i = 0;
  while (true) {
    const m = /<sc-(if|for)\b([^>]*)>/g;
    m.lastIndex = i;
    const found = m.exec(str);
    if (!found) {
      out += subst(str.slice(i), scope);
      break;
    }
    out += subst(str.slice(i, found.index), scope);
    const tag = found[1];
    const openTag = found[0];
    const innerStart = found.index + openTag.length;
    const closeIdx = matchClose(str, tag, innerStart);
    const inner = str.slice(innerStart, closeIdx);
    if (tag === 'if') {
      const v = lookup(braceExpr(attr(openTag, 'value')), scope);
      if (v) out += renderNodes(inner, scope);
    } else {
      const list = lookup(braceExpr(attr(openTag, 'list')), scope) || [];
      const as = attr(openTag, 'as');
      for (const item of list) {
        out += renderNodes(inner, Object.assign({}, scope, { [as]: item }));
      }
    }
    i = closeIdx + ('</sc-' + tag + '>').length;
  }
  return out;
}

function instantiate(scriptText, props, roleOverride) {
  const DCLogic = class {
    constructor(p) { this.props = p || {}; this.state = {}; }
    setState(s) { Object.assign(this.state, s); }
  };
  const Component = new Function('DCLogic', scriptText + '\n;return Component;')(DCLogic);
  const inst = new Component(props);
  if (roleOverride) inst.state.role = roleOverride;
  return inst.renderVals();
}

function build(screenFile, tplFile, size, roleOverride) {
  const scr = read(screenFile);
  const tpl = read(tplFile);
  const screenScript = scriptOf(scr);
  // 화면 파일의 renderVals 결과 = 템플릿 props
  const screenVals = instantiate(screenScript, {}, null);
  const { style, markup } = templateParts(tpl);
  // 템플릿 스크립트로 맞춤 값 계산
  const tplScript = scriptOf(tpl);
  const vals = instantiate(tplScript, screenVals, roleOverride);
  const body = renderNodes(markup, vals);
  const html = `<!doctype html><html lang="ko"><head><meta charset="utf-8">
<style>${style}</style>
<style>html,body{margin:0;padding:0;background:#F7F6F3} body{width:${size.w}px;height:${size.h}px;overflow:hidden}</style>
</head><body>${body}</body></html>`;
  return html;
}

module.exports = { build };

if (require.main === module) {
  const jobs = JSON.parse(process.argv[4] || '[]');
  for (const j of jobs) {
    const size = j.tpl === '_TemplatePC.dc.html' ? { w: 1280, h: 800 } : { w: 390, h: 844 };
    const html = build(j.screen, j.tpl, size, j.role || null);
    const out = path.join(OUT, j.name + '.html');
    fs.writeFileSync(out, html, 'utf8');
    console.log('wrote', out);
  }
}
