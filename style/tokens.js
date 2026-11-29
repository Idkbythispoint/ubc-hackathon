// Runtime access to the design tokens in tokens.css (the single source of truth). No colour values live here.
import * as THREE from 'three';

const css = () => getComputedStyle(document.documentElement);
export const token = name => css().getPropertyValue('--' + name).trim();
export const tokenNum = name => parseFloat(token(name));
export const tokenColor = name => new THREE.Color(resolve(token(name)));
export const tokenList = name => token(name).split(',').map(s => s.trim()).filter(Boolean);
// var(--x) references inside token values → resolve one level
function resolve(v) { const m = /^var\(--([\w-]+)\)$/.exec(v); return m ? token(m[1]) : v; }
