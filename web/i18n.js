import { english } from './en.js';

const languageKey='trading-board.language';
const original=new WeakMap();
const attributes=['aria-label','title','placeholder','alt'];
let language='de';
try {
  if (localStorage.getItem(languageKey)==='en') language='en';
} catch { /* Storage may be disabled. */ }

const entries=Object.entries(english).sort(([a],[b])=>b.length-a.length);
const alternatives=entries.map(([key])=>key.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')
  .replace(/ +/g,'\\s+')).join('|');
const matcher=new RegExp('(?<![\\p{L}])(?:'+alternatives+')(?![\\p{L}])','gu');

export function locale() {
  return language==='en'?'en-GB':'de-DE';
}

export function translate(text) {
  return language==='de'||!text?text:text.replace(matcher,part=>english[part.replace(/\s+/g,' ')]??part)
    .replace(/ +(?=[.,;!?](?:\s|$))/g,'');
}

function apply(node,key,source) {
  const values=original.get(node)||new Map();
  const prior=values.get(key);
  const raw=prior?.translated===source?prior.raw:source;
  const translated=translate(raw);
  values.set(key,{raw,translated});
  original.set(node,values);
  if (translated!==source) {
    if (key==='text') node.data=translated;
    else node.setAttribute(key,translated);
  }
}

function visit(node) {
  if (node.nodeType===Node.TEXT_NODE) {
    if (!node.parentElement?.closest('script, style, code, [data-no-i18n]')) apply(node,'text',node.data);
    return;
  }
  if (node.nodeType!==Node.ELEMENT_NODE || node.matches('script, style, code, [data-no-i18n]')) return;
  for (const key of attributes) {
    if (node.hasAttribute(key)) apply(node,key,node.getAttribute(key));
  }
  for (const child of node.childNodes) visit(child);
}

export function installLanguage() {
  const selector=document.querySelector('#language');
  const title=document.title;
  const update=()=>{
    document.documentElement.lang=language;
    document.title=translate(title);
    selector.value=language;
    visit(document.body);
  };
  selector.addEventListener('change',()=>{
    language=selector.value;
    try { localStorage.setItem(languageKey,language); }
    catch { /* The choice still applies in this tab. */ }
    update();
    document.dispatchEvent(new Event('board-language'));
  });
  update();
  new MutationObserver(changes=>{
    for (const change of changes) {
      if (change.type==='childList') change.addedNodes.forEach(visit);
      else if (change.type==='attributes') {
        if (!change.target.closest('[data-no-i18n]')&&change.target.hasAttribute(change.attributeName))
          apply(change.target,change.attributeName,change.target.getAttribute(change.attributeName));
      } else visit(change.target);
    }
  }).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:attributes});
}
