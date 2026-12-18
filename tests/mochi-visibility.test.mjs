import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {Practice} from '../chess-practice.mjs';
import * as replies from '../preview-replies.mjs';

test('voice commands hide, ignore ambient speech, recall once and preserve nap',async()=>{
 const actions=[];
 const element=()=>({
  children:[],dataset:{},style:{},classList:{toggle(){}},lastChild:{},
  querySelector:element,append(){},addEventListener(){},setAttribute(){},
  getContext:()=>({scale(){}})
 });
 const context=vm.createContext({
  ...replies,Practice,performance,location:{hash:''},localStorage:{mochiMic:'off'},
  document:{querySelectorAll:()=>[],createElement:element,getElementById:element,querySelector:element},
  window:element(),artworkReady:new Promise(()=>{}),requestAnimationFrame(){},drawCat(){},
  innerWidth:1200,innerHeight:800,
  fetch:async(path,{body})=>{
   if(path==='/action')actions.push(body);
   return {ok:true}
  }
 });
 const source=readFileSync(new URL('../app.js',import.meta.url),'utf8');
 vm.runInContext(source.replace(/^import .*$/gm,'')+'\ndesktop=true',context);
 const state=()=>vm.runInContext('state',context);
 const say=phrase=>context.command(phrase,true);
 await say('Mochi, undergo.');
 assert.equal(state(),'hide');
 context.frame(performance.now()+1500);
 assert.equal(state(),'hidden');
 await say('jump');
 await say('take a nap');
 await say('Mochi under go');
 assert.deepEqual(actions,['hide']);
 await say('Hey Mochi!');
 assert.equal(state(),'wake');
 await say('Mochi');
 assert.deepEqual(actions,['hide','wake']);
 await say('Mochi, nap');
 await say('hello everyone');
 assert.equal(state(),'nap');
 await say('Mochi');
 assert.equal(state(),'idle');
 await say('Mochi, go underground');
 await say('Mochi');
 assert.equal(state(),'wake');
});
