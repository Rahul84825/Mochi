import {previewReply,voiceChoice,spokenDraft} from './preview-replies.mjs';
import {Practice} from './chess-practice.mjs';
const practice=new Practice();
const $=id=>document.getElementById(id);
const icons={
 paw:'M4 10a2 3 -25 1 0 0 .1 M9 6a2 3 -10 1 0 0 .1 M15 6a2 3 10 1 0 0 .1 M20 10a2 3 25 1 0 0 .1 M6 18Q12 7 18 18Q20 23 12 21Q4 23 6 18Z',
 screen:'M3 4H21V17H3Z M12 17V21M8 21H16',
 mute:'M3 9H7L12 5V19L7 15H3Z M16 10L21 15M16 15L21 10',
 sound:'M3 9H7L12 5V19L7 15H3Z M16 9Q19 12 16 15 M19 6Q25 12 19 18',
 settings:'M3 7H8M12 7H21M3 17H13M17 17H21M8 7a2 2 0 1 0 4 0a2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
 mic:'M9 6a3 3 0 1 1 6 0V12a3 3 0 1 1-6 0Z M5 11a7 7 0 0 0 14 0M12 18V22',
 up:'M12 20V4M5 11L12 4L19 11',book:'M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20',
 wave:'M5 12L4 8Q4 6 6 7L9 12L7 4Q8 2 10 4L13 11L12 3Q13 1 15 3L17 11L18 6Q20 4 21 7V15Q19 23 11 21Q8 21 3 14Q2 11 5 12L9 15',
 jump:'M12 19V4L6 10M12 4L18 10M4 21H20',dance:'M9 18V6L20 3V15 M9 18a3 2 0 1 1-6 0a3 2 0 1 1 6 0M20 15a3 2 0 1 1-6 0a3 2 0 1 1 6 0',
 nap:'M20 15A9 9 0 0 1 9 3A9 9 0 1 0 20 15Z',
 portal:'M12 3a9 9 0 1 1-9 9a7 7 0 0 1 14 0a5 5 0 1 1-10 0a3 3 0 0 1 6 0'
};
function icon(key){
 return '<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="'+(key==='paw'?'currentColor':'none')+'"><path d="'+icons[key]+'"/></svg>'
}
document.querySelectorAll('i').forEach(i=>i.innerHTML=icon(i.dataset.icon));
const pet=$('pet'),ctx=pet.getContext('2d'),stage=$('stage'),bubble=$('bubble'),dialog=document.querySelector('dialog'),input=document.querySelector('input');
pet.width=448;pet.height=400;ctx.scale(4,4);
icons.inspect='M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0M15 15L22 22';
const actions={inspect:'Inspect',jump:'Jump',dance:'Dance',nap:'Nap',portal:'Portal'};
const messages={scratch:'',climb:'Finding a ledge.',point:'Over there.',fall:'',land:'',carry:'Hold on!',inspect:'Let me look for clues.',wave:'Hello there!',jump:'Clearing the ledge.',dance:'♫  ♬  ♫',nap:'Zzz…',portal:'See you on the other side!',wake:'I’m here!',love:'At your service.',run:'Following the trail!',hang:'Hanging out!',listen:'Listening…',speak:'Meow!',hide:'Bye for now!',idle:'Ready!'};
const durations={scratch:1800,climb:1400,inspect:2600,wave:2200,jump:850,dance:4000,portal:2100,wake:1100,love:2200,point:2000,land:240,run:2000,hang:5000,speak:3600,hide:1100};
let state='idle',start=performance.now(),last=start,desktop=false,sound=localStorage.voice!=='off',drag=null;
let wake=/^(jarvis|jarvin|santra)$/i.test(localStorage.wake||'')?'Mochi':localStorage.wake||'Mochi',timeout=Number(localStorage.timeout||150);
const home={x:50,y:59};
input.oninput=()=>last=performance.now();
function say(text){bubble.textContent=text;bubble.hidden=!text}
function voiceButton(){
 $('audio').innerHTML=icon(sound?'sound':'mute');
 $('audio').title='Turn voice '+(sound?'off':'on');
 $('audio').setAttribute('aria-label',$('audio').title);
 send('voice',sound?'on':'off').catch(()=>say('Voice service unavailable'))
}
voiceButton();
let voiceMode=localStorage.mochiVoice==='male'?'male':'female';
send('voice',voiceMode).catch(()=>say('Voice service unavailable'));
async function chooseVoice(mode){
 const id=++turn;thinking=false;
 try{
  await send('voice',mode);
  voiceMode=localStorage.mochiVoice=mode;
  if(id===turn)act('idle',mode==='female'?'Hi, I’m Mochi. How does this sound?':'Hey, it’s Mochi. How’s this voice?')
 }catch{say('I couldn’t change voices.')}
}
async function send(path,body){
 const res=await fetch('/'+path,{method:'POST',headers:{'X-Mochi':'1'},body});
 if(!res.ok)throw Error('Desktop service unavailable');return res
}
const alternatives={
 wave:['Hey there!','Hi! Good to see you.'],inspect:['Let me look for clues.','Something caught my eye.'],
 dance:['One little victory dance.','All right, give me a beat.'],jump:['Up I go!','Watch this.'],
 nap:['Time for a quick nap.','Five more minutes.'],run:['Following the trail.','Let’s take a stroll.'],
 portal:['See you on the other side.','Taking the scenic route.'],hide:['Going undercover.','Call me when you need me.'],
 love:['Right here.','At your service.'],point:['Over there.','That way.'],idle:['Right here.','Staying put.'],
 wake:['I’m listening.','Hey, what’s up?','Right here. What do you need?'],speak:['Meow.','Mrrrow.']
};
const lastLine={};
function choose(key,lines){
 const choices=lines.filter(line=>lastLine[key]!==line);
 return lastLine[key]=choices[Math.floor(Math.random()*choices.length)]
}
function act(key,text,spoken=true,target=key){
 if(state==='nap'&&key!=='wake')return;
 if(key==='nap'||state==='nap'){
  const napButton=$('actions').querySelector('[data-key="nap"]');
  napButton.lastChild.textContent=key==='nap'?'Wake':'Nap';
  for(const btn of $('actions').children)btn.disabled=key==='nap'&&btn!==napButton;
  if(key==='nap'){conversationUntil=0;dismissDesktop()}
 }
 if(!text&&alternatives[key])text=choose(key,alternatives[key]);
 if(key==='wake'){
  if(['hidden','hide'].includes(state)){
   home.x=19+Math.random()*62;
   home.y=40+Math.random()*23
  }else key='idle'
 }
 nextFidget=performance.now()+42000;
 if(key==='run'){walkFrom=home.x;direction=home.x>50?-1:1}
 state=key;last=start=performance.now();say(text||messages[key]);
 if(spoken&&(sound||desktop)&&key!=='listen'){
  const reply=text||messages[key];
  send('say',reply.slice(0,500)).catch(()=>say('Voice service unavailable'))
 }
 for(const el of $('actions').children)el.classList.toggle('active',el.dataset.key===key);
 if(desktop)send('action',target).catch(()=>say('Desktop connection lost'))
}
for(const [key,title] of Object.entries(actions)){
 const btn=document.createElement('button');btn.dataset.key=key;btn.innerHTML='<i>'+icon(key)+'</i>'+title;
 btn.onclick=()=>{turn++;thinking=false;act(key==='nap'&&state==='nap'?'wake':key)};$('actions').append(btn)
}
let nextFidget=performance.now()+42000;
let lastCall=-Infinity,conversationUntil=0,turn=0,thinking=false;
async function reason(question,id){
 thinking=true;
 last=performance.now();
 say('Let me think…');
 try{
  const result=await (await send('reason',question.slice(0,240))).json();
  if(id!==turn)return;
  conversationUntil=performance.now()+30000;
  act('idle',result.text||'I couldn’t get a local answer. Can you ask that another way?')
 }catch{
  if(id===turn)act('idle','The local chat model is unavailable. I can still use my basic commands.')
 }finally{if(id===turn)thinking=false}
}
// Only typed requests and explicitly addressed speech can reach Windows.
function desktopRequest(s){
 if(/^(?:i want to|i need to|let['\u2019]?s|time to|get ready to) (?:study|play games|game)$/.test(s))return true;
 if(/^(?:remember|roast me|be professional|save file|create|patch project|rollback project|set .+ provider|forget cached|run terminal command|lock computer|shutdown|restart computer|put my computer to sleep|enter standby|draft an email|explain .+ on my screen)\b/.test(s))return true;
 if(/^(?:dictate|prepare a message|approve sending|resume voice typing|stop voice typing|undo last insertion|take (?:a )?screenshot|check port|inspect (?:the |my |current )?project|explain (?:current project|your last action)|refresh installed apps|is .+ installed|what is my battery)\b/.test(s))return true;
 if(/^(?:stand|sit|land|hang|climb|jump|walk|dance|go to sleep|nap|wave|portal)\b/.test(s))return false;
 return /^(?:message|email|dm|draft|compose|put|move|left|right|on the left|on the right|openchat|open|reopen|load|launch|switch|start|snap|slide|split|minimize|maximize|restore|revert|sort|arrange|organize|organise|clean|tidy|apply|undo|cancel|no$|first$|second$|third$|show|list|read|analy[sz]e|describe|scan|search|find|google|calculate|solve|type|write|chat ?gpt|antigravity|notepad|change|edit|replace|clear|delete|erase|send|yes send|play|pause|next|previous|skip|volume|battery|system|cpu|memory|close|hide chat|help|what can you do|how much is|what is \d+)\b/.test(s)
  || /\b(?:(?:study|steady|studying|gaming|game) (?:mode|workspace|setup)|wallpaper|desktop|screen|active window|open apps|apps are open|windows are open|capabilities|battery|chatbox|chat box)\b/.test(s)
}
let undoUntil=0;
function desktopResult(result){
 if(/^(Wallpaper applied|Icons sorted)/.test(result.text))undoUntil=performance.now()+90000;
 const text=result.text;
 act('idle',text);
 if(result.service){
  modal('Review '+result.service+' draft','');
  dialog.dataset.desktop='details';
  const body=dialog.querySelector('article');
  const who=document.createElement('p'),editor=document.createElement('textarea');
  who.textContent=result.recipient?'To '+result.recipient:'Choose the recipient in the app.';
  editor.value=result.body;editor.rows=5;editor.style.width='100%';editor.setAttribute('aria-label','Unsent draft');
  const copy=document.createElement('button');copy.textContent='Copy draft';
  copy.onclick=async()=>{
   try{await navigator.clipboard.writeText(editor.value);copy.textContent='Copied'}
   catch{editor.select();copy.textContent='Press Ctrl+C to copy'}
  };
  const open=document.createElement('a');open.target='_blank';open.rel='noopener noreferrer';
  open.textContent=' Open inbox';
  if(result.service==='email'){
   open.textContent=' Open email draft';
   const address=/^[\w.+-]+@[\w.-]+\.[a-z]+$/i.test(result.recipient)?result.recipient:'';
   const update=()=>{open.href='mailto:'+address+'?body='+encodeURIComponent(editor.value)};
   editor.oninput=update;update()
  }else open.href=result.service==='instagram'?'https://www.instagram.com/direct/inbox/':'https://web.whatsapp.com/';
  body.append(who,editor,copy,open);return
 }
 if(result.review){
  modal('Review desktop action','');
  dialog.dataset.desktop='review';
  const body=dialog.querySelector('article');
  for(const value of [result.command,result.action.replaceAll('_',' '),result.target]){
   const line=document.createElement('p');line.textContent=value;body.append(line)
  }
  const cancel=document.createElement('button'),approve=document.createElement('button');
  cancel.textContent='Cancel';approve.textContent='Run once';
  cancel.onclick=()=>dismissDesktop();
  approve.onclick=async()=>{
   approve.disabled=true;dismissDesktop(false);
   const id=++turn;
   try{
    const response=await (await send('approve',result.review)).json();
    if(id===turn)desktopResult(response)
   }catch{if(id===turn)say('I lost contact. Check the action before retrying.')}
  };
  body.append(cancel,approve);cancel.focus();return
 }
 if(!result.gaming&&!result.preview&&!result.styles&&!result.confirm&&text.length<=190)return;
 modal(result.gaming?'Gaming mode':result.styles?'Choose a wallpaper':result.preview?'Wallpaper preview':result.confirm?'Desktop layout':'Desktop assistant','');
 const body=dialog.querySelector('article');
 if(result.preview){
  const pic=document.createElement('img');
  pic.src=result.preview;pic.alt='Suggested Windows wallpaper';pic.style.width='100%';pic.style.borderRadius='12px';body.append(pic)
 }
 const p=document.createElement('p');p.textContent=text;body.append(p);
 if(result.confirm||result.preview||result.styles||result.gaming){
  const options=result.gaming?['Game only','With Discord','Cancel']:result.styles?['Anime','Northern lights','Spring','Sunset','Rainy office','Cancel']:
   result.preview?['Apply wallpaper','Another one','Cancel']:['Apply layout','Cancel'];
  for(const label of options){
   const button=document.createElement('button');button.textContent=label;
   button.onclick=()=>command(label);
   body.append(button)
  }
 }
 dialog.dataset.desktop=result.gaming?'gaming':result.styles?'styles':result.preview?'apply wallpaper':result.confirm?'apply layout':'details'
}
function dismissDesktop(cancel=true){
 const pending=dialog.dataset.desktop;
 if(!pending)return;
 delete dialog.dataset.desktop;
 dialog.close();
 if(cancel&&pending!=='details')send('assistant','cancel preview').catch(()=>{})
}
dialog.addEventListener('cancel',()=>dismissDesktop());
async function command(raw,voice=false){
 let s=raw.toLowerCase().replace(/\bwall ?papers?\b/g,'wallpaper').replace(/[.,!?;:]+/g,' ').replace(/\s+/g,' ').trim();
 if(!s)return;
 s=s.replace(/^(?:(?:uh+|um+|erm+|so|well|okay|ok|actually|basically|you know|i mean)\s+)+/,'');
 const now=performance.now();
 const names=[wake.toLowerCase(),'mochi','mo chi','mochee','mochy','moji','mochie','moti','muchy','jarvis','jarvin','javis','jar vis','jarves','jervis','hijavis','hijavision','chat service'];
 let directed=false,desktopWake=false;
 while(s){
  const tail=s.replace(/^(?:hi|hello|hey|he|hay|yo|okay|ok)\s+/,'');
  const name=names.find(n=>tail===n||tail.startsWith(n+' '));
  if(!name)break;
  desktopWake ||= name===wake.toLowerCase()||['mochi','mo chi','mochee','mochy','mochie','moji'].includes(name);
  if(state==='nap'&&!desktopWake)break;
  directed=true;s=tail.slice(name.length).trim()
 }
 // A name at the end of a question addresses Mochi too. Never trim dictation.
 if(/^(?:what|why|how|who|when|where|explain|tell me)\b/.test(s)){
  const suffix=names.find(name=>s.endsWith(' '+name));
  if(suffix&&state!=='nap'){
   s=s.slice(0,-suffix.length).trim();
   raw=raw.trim().replace(/[\s.,!?;:]+$/,'').slice(0,-suffix.length).replace(/[\s.,!?;:]+$/,'');
   directed=true;
   desktopWake ||= suffix===wake.toLowerCase()||suffix==='mochi'
  }
 }
 // Filter before chess, dialogue, model requests and command dispatch.
 const sleepRequest=/^(?:(?:please|can you|could you|time to|just) )*(?:nap|take (?:a )?(?:little |quick )?nap|go (?:back )?to sleep|sleep(?: mode)?|rest)(?: (?:now|please))?$/.test(s);
 const wakeRequest=/^(?:(?:please|can you|could you|time to|hey) )*(?:wake(?: up)?|awake|awaken|get up|rise and shine|stop (?:sleeping|napping)|end nap|come back)(?: (?:now|please))*$/.test(s.replace(/ (?:mochi|mo chi)$/,''));
 const away=state==='hide'||state==='hidden';
 const undergo=/^(?:(?:please|can you|could you|just) )*(?:under ?go|go under(?:ground|cover)?|go under ground|hide|hide yourself|disappear|vanish|go away)(?: (?:now|please))*$/.test(s);
 if(undergo&&state!=='nap'){
  if(away||(voice&&!desktopWake))return;
  turn++;thinking=false;conversationUntil=0;
  dismissDesktop();
  return act('hide','',false)
 }
 if(away){
  if(voice&&!desktopWake&&!wakeRequest)return;
  if(!s||wakeRequest||/^(?:come out|appear|show yourself)$/.test(s)){
   turn++;thinking=false;lastCall=now;conversationUntil=now+30000;
   return act('wake')
  }
  act('wake','',false)
 }
 if(state==='nap'){
  if(sleepRequest||(!wakeRequest&&!directed))return;
  turn++;thinking=false;lastCall=now;
  if(wakeRequest||!s){conversationUntil=now+30000;return act('wake')}
  act('wake','',false)
 }else if(sleepRequest||wakeRequest){
  turn++;thinking=false;
  return act(sleepRequest?'nap':'wake')
 }
 const confirmation=dialog.open&&previewReply(s,dialog.dataset.desktop);
 if(dialog.open&&dialog.dataset.desktop==='styles'&&!confirmation&&s&&!desktopRequest(s)){
  say('Choose anime, northern lights, spring, sunset or rainy office.');
  return
 }
 const restoring=/^(?:undo|restore|revert)(?: it| (?:my |the |previous |old )*wallpaper)?$/.test(s);
 if(dialog.open&&dialog.dataset.desktop){
  // A separate wake word must not consume the pending question.
  if(!s&&directed)return;
  if(voice&&!desktopWake&&!confirmation&&!restoring)return;
  // The next desktop request consumes or replaces the server preview.
  dismissDesktop(false)
 }
 if(confirmation)s=confirmation;
 if(s==='show your panel'&&(!voice||desktopWake))return $('guide').click();
 const selectedVoice=voiceChoice(s);
 if(selectedVoice&&(!voice||desktopWake||/\bvoice\b/.test(s)))return chooseVoice(selectedVoice);
 const playing=practice.active;
 const chessReply=confirmation?null:practice.command(s);
 if(chessReply){
  turn++;thinking=false;
  if(desktop&&playing!==practice.active)send('delay',practice.active?'0':String(timeout)).catch(()=>{});
  return act('idle',chessReply)
 }
 const localRequest=!!confirmation||desktopRequest(s.replace(/^(?:(?:please|can you|could you|would you|just) )+/,''));
 const inChat=directed||!voice||now<conversationUntil;
 // Ambient speech may match only known conversational or action patterns.
 // Never ask the model to interpret an arbitrary background transcript.
 const social=/^(?:how|what|who|tell|why|can i tell|i have a joke|want to hear|hi\b|hello\b|hey\b|good\b|thank|knock knock|another|one more|make me laugh|i |i['’]?m |am |feeling |bored\b|by the way |just wondering |please |can you |could you )/i.test(s);
 const action=/^(?:(?:can you|please|could you|would you|will you|mochi|just|lets|let's)\s+)*(?:jump|hop|bounce|dance|play music|inspect|investigate|wave|walk|run|stroll|patrol|climb|stand|go to sleep|sleep|wake up|hide|portal|teleport|disappear|vanish|go away|point|nap|rest|stop|stay|sit|home|mute|unmute|help|search|hang|land|meow|pet|purr|speak|talk|come back|come out|appear|show yourself|voice|be quiet)\b/.test(s);
 const undoVoice=restoring&&(now<undoUntil||s.includes('wallpaper'));
 if(localRequest&&voice&&!desktopWake&&!confirmation&&!undoVoice){
  if(state!=='hidden'&&inChat)say('Say '+wake+' before a desktop command.');
  return
 }
 if(!inChat&&!social&&!action&&!confirmation&&!undoVoice)return;
 if(!inChat&&!confirmation&&state==='hidden'&&!/^(?:wake up|come back|come out|show yourself)$/.test(s))return;
 if(!s&&directed&&voice&&now-lastCall<2200&&state!=='hidden')return;
 const id=++turn;
 thinking=false;
 if(directed)conversationUntil=now+30000;
 if(!s&&directed){
  lastCall=now;
  return act('wake')
 }
 if(/^(?:wake(?: up)?|come back|come out|appear|show yourself)$/.test(s))return act('wake');
 if(/^(?:mute|voice off|be quiet|stop talking)$/.test(s)){sound=false;localStorage.voice='off';voiceButton();act('idle','Voice off',false);return}
 if(/^(?:unmute|voice on)$/.test(s)){sound=true;localStorage.voice='on';voiceButton();act('speak','Voice on');return}
 // Match the first command word after wake words without rewriting any dictation.
 const tokens=[...raw.matchAll(/[^\s.,!?;:]+/g)];
 const first=tokens[tokens.length-s.split(' ').length];
 const question=confirmation|| (directed&&first?raw.slice(first.index):raw.trim());
 if(localRequest){
  const timer=setTimeout(()=>{if(id===turn)say('Checking...')},350);
  try{
   const result=await (await send('assistant',voice?spokenDraft(question):question)).json();
   if(id!==turn)return;
   if(result.text)return desktopResult(result)
  }catch{
   if(id===turn)act('idle','I lost contact with the desktop assistant.');
   return
  }finally{clearTimeout(timer)}
 }
 if(/what time|tell me the time/.test(s))return act('speak','It’s '+new Date().toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}));
 if(/what (?:day|date)|today.?s date/.test(s))return act('speak',new Date().toLocaleDateString([],{weekday:'long',month:'long',day:'numeric'}));
 try{
  const result=await (await send('chat',s.slice(0,240))).json();
  if(id!==turn)return;
  if(result.text){
   conversationUntil=performance.now()+30000;
   return act('idle',result.text)
  }
 }catch{if(inChat)say('The local chat service is unavailable.')}
 if(id!==turn)return;
 const ask=()=>{if(inChat)return reason(question,id);say('Say '+wake+' before an open question.');last=start=performance.now()};
 if(/^(?:do not|don.t|dont|never)\b/.test(s))return act('idle','Okay, I’ll stay put.');
 if(!action)return ask();
 const surfaces=[[/search (?:bar|box|field)|google search/,'search'],[/message (?:area|box|section)|chat ?box|composer/,'message'],[/web preview|preview pane/,'preview'],[/video|youtube/,'video'],[/channels?|sidebar/,'channel'],[/desktop (?:icon|file|folder)s?|app icon|(?:file|folder)s? on (?:the |my )?desktop|folder icon|(?:sit|stand|land|climb) (?:on|above|onto) (?:a |the |my )?(?:folder|file|icon)/,'icon']];
 const match=surfaces.find(([re])=>re.test(s));
 if(match||/\bclimb\b/.test(s)){
  if(!desktop)return act('idle','Enable Desktop mode to climb onto apps.',false);
  return act('climb','Looking for a ledge.',false,match?.[1]||'climb')
 }
 const rules=[
 [/\bpoint\b/,'point'],
 [/\b(hide|disappear|go away|vanish)\b/,'hide'],[/\b(portal|teleport)\b/,'portal'],
 [/\b(wake|come back|come out|appear|show yourself)\b/,'wake'],[/\b(sleep|nap|rest)\b/,'nap'],
 [/\b(dance|music|party)\b/,'dance'],[/\b(hang|search bar|address bar)\b/,'hang'],
 [/\b(run|walk|stroll|patrol|tabs?|chase)\b/,'run'],[/\b(jump|hop|bounce)\b/,'jump'],
 [/\b(hello|hi|wave|hey there)\b/,'wave'],[/\b(pet|purr|love|heart|cute)\b/,'love'],
 [/\b(meow|speak|talk)\b/,'speak'],[/\b(stop|stay|sit|home)\b/,'idle']
 ];
 const result=rules.find(([re])=>re.test(s));
 if(!result&&/\b(inspect|investigate|clues?|chrome|detective|search)\b/.test(s))return act('inspect');
 if(result){
  if(s==='home'){home.x=50;home.y=59}
  act(result[1])
 }
 else return ask()
}
document.querySelector('form').onsubmit=e=>{e.preventDefault();command(input.value);input.value=''};
const gate=document.querySelector('.gate'),gc=gate.getContext('2d');
let walkFrom=50,direction=1;
function hitGate(){
 const band=gate.getBoundingClientRect(),box=pet.getBoundingClientRect();
 return Math.abs(home.x*innerWidth/100-band.left-band.width/2)<band.width*.45 &&
        Math.abs(box.top+box.height*.52-band.top-band.height/2)<Math.max(140,innerHeight*.3)
}
pet.onpointerdown=e=>{
 if(e.button!==0||drag||dropping)return;
 turn++;thinking=false;
 pet.setPointerCapture(e.pointerId);
 drag={x:e.clientX,y:e.clientY,ox:home.x,oy:home.y,held:false};
 last=performance.now()
};
pet.onpointermove=e=>{
 if(!drag)return;
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
 if(!drag.held&&Math.hypot(dx,dy)<5)return;
 if(!drag.held){
  drag.held=true;say('');
  if(state!=='nap'){document.body.classList.add('carrying');state='carry'}
  start=performance.now()
 }
 home.x=drag.ox+dx*100/innerWidth;home.y=drag.oy+dy*100/innerHeight;
 stage.style.left=home.x+'%';stage.style.top=home.y+'%';
 const hot=state!=='nap'&&hitGate();
 gate.classList.toggle('hot',hot);
 if(hot){
  const band=gate.getBoundingClientRect();
  stage.style.top=Math.min(home.y*innerHeight/100,band.top+band.height/2-pet.offsetHeight*.05)+'px'
 }
};
let dropping=false;
function release(e,cancel=false){
 if(!drag)return;
 const picked=drag;drag=null;
 const into=state!=='nap'&&!cancel&&hitGate();
 document.body.classList.remove('carrying');
 gate.classList.remove('hot');
 if(!picked.held){if(!cancel)act('love');return}
 if(cancel){home.x=picked.ox;home.y=picked.oy;act('idle','Ready',false);return}
 const box=pet.getBoundingClientRect(),band=gate.getBoundingClientRect();
 const floor=document.querySelector('section').getBoundingClientRect().top-8;
 const y=into?band.top+band.height/2:floor;
 const x=into?band.left+band.width/2:Math.max(box.width*.4,Math.min(innerWidth-box.width*.4,box.left+box.width/2));
 const origin=Math.min(box.top,y-box.height*.84);
 const distance=y-origin-(into?0:box.height*.84);
 const started=performance.now(),duration=Math.max(160,Math.sqrt(Math.max(0,distance)/1550)*1000);
 dropping=true;
 if(into)gate.classList.add('drop');
 function fall(now){
  const f=Math.min(1,(now-started)/duration);
  const top=origin+distance*f*f;
  const cx=box.left+box.width/2;
  stage.style.left=(cx+(x-cx)*Math.min(1,f*3))+'px';
  stage.style.top=(top+box.height*.8)+'px';
  drawCat(ctx,state==='nap'?'nap':'fall',now/1000);
  if(into)ctx.clearRect(0,Math.max(0,(y-top)*100/box.height),112,100);
  if(f<1)return requestAnimationFrame(fall);
  dropping=false;gate.classList.remove('drop');
  if(into){
   home.x=picked.ox;home.y=picked.oy;
   if(state!=='carry')return;
   state='hidden';ctx.clearRect(0,0,112,100);say(wakeHint());
   if(desktop)send('action','hide');
   if(sound)send('say','Going undercover.')
  }else{
   home.x=x*100/innerWidth;home.y=(floor-box.height*.04)*100/innerHeight;
   if(state==='carry'){state='land';start=last=now}
  }
 }
 requestAnimationFrame(fall)
}
pet.onpointerup=e=>release(e);
pet.onpointercancel=e=>release(e,true);
pet.onkeydown=e=>{if(['Enter',' '].includes(e.key))act('love')};
$('audio').onclick=()=>{
 sound=!sound;localStorage.voice=sound?'on':'off';voiceButton();
 if(sound&&state!=='nap')act('speak','Detective Mochi, at your service.')
};
let listening=false,session=0;
function wakeHint(){return (listening?'Say ':'Type ')+wake+' to call me back'}
async function microphone(enabled){
 const id=++session;
 listening=enabled;
 if(state==='hidden')say(wakeHint());
 $('mic').title=enabled?'Stop local listening':'Start local listening';
 $('mic').classList.toggle('live',enabled);
 $('mic').setAttribute('aria-pressed',enabled);
 $('hearing').textContent=enabled?'Starting local Whisper...':'Mic off · Tap the mic to listen';
 let body=enabled?'on':'off',heard='';
 try{
  do{
   const result=await (await send('mic',body)).json();
   if(id!==session||!enabled)return;
   if(result.phrase){
    const before=turn;
    command(result.phrase,true);
    if(turn!==before)heard=result.phrase.slice(0,80)
   }
   if(state==='nap')heard='';
   $('hearing').textContent=result.status+(heard?' / '+heard:'');
   if(!result.status.startsWith('Starting')&&!result.status.startsWith('Listening'))break;
   if(!heard&&result.status.startsWith('Listening'))$('hearing').textContent=(state==='nap'?'Napping \u00b7 Say ':'Listening locally \u00b7 Say ')+wake;
   body='poll';await new Promise(done=>setTimeout(done,300))
  }while(id===session)
 }catch{if(id===session)$('hearing').textContent='Local microphone unavailable'}
 if(id===session){listening=false;$('mic').classList.remove('live');$('mic').setAttribute('aria-pressed','false')}
}
$('mic').onclick=()=>{localStorage.mochiMic=listening?'off':'on';microphone(!listening)};
if(localStorage.mochiMic!=='off')microphone(true);
else $('hearing').textContent='Mic off · Tap the mic to listen';
window.addEventListener('pageshow',e=>{if(e.persisted&&localStorage.mochiMic!=='off')microphone(true)});
window.addEventListener('pagehide',()=>{if(listening)fetch('/mic',{method:'POST',headers:{'X-Mochi':'1'},body:'off',keepalive:true})});
function modal(title,markup){
 dialog.querySelector('strong').textContent=title;dialog.querySelector('article').innerHTML=markup;dialog.showModal()
}
$('close').onclick=()=>dialog.dataset.desktop?dismissDesktop():dialog.close();
$('settings').onclick=()=>{
 modal('Companion settings','<label>Wake name<input id="name" maxlength="16"></label><label>Voice<select id="voiceChoice"><option value="female">Amy · Female</option><option value="male">Ryan · Male</option></select></label><label>Hide after<select id="delay"><option value="15">15s demo</option><option value="120">2 minutes</option><option value="150">2½ minutes</option><option value="180">3 minutes</option><option value="0">Never</option></select></label><p>Say your wake name before desktop commands and open questions. Local AI runs on this PC. Local Whisper starts with this page. Tap the mic to stop. Your choice is saved. Closing the page stops listening.</p><button id="reset">Center Mochi</button>');
 $('voiceChoice').value=voiceMode;
 $('voiceChoice').onchange=e=>chooseVoice(e.target.value);
 $('name').value=wake;$('delay').value=timeout;
 $('name').onchange=e=>{wake=localStorage.wake=e.target.value.trim()||'Mochi'};
 $('delay').onchange=e=>{timeout=Number(localStorage.timeout=e.target.value);last=performance.now();if(desktop)send('delay',String(timeout))};
 $('reset').onclick=()=>{home.x=50;home.y=59;dialog.close();if(state!=='nap')act('wake')}
};
$('guide').onclick=()=>{
 modal('Try a command','<p>Click a phrase, type it, or say your wake name. Drag Mochi to move or click to pet.</p><div id="examples"></div><p>Drag the desktop cat over any app. Release it above the lower-left ring to hide it. Call it back here with your wake name.</p>');
 for(const phrase of ['Hey '+wake,wake+', undergo','Switch to a female voice','Switch to a male voice','Start study mode','Start study mode and today we will learn Python',"Start study mode, open Notepad and don't open Antigravity",'Start gaming mode','Open this project in Antigravity','Open Chrome and search for photosynthesis',"What's photosynthesis?",'What apps are open?','Read my screen','List my desktop icons','Suggest an anime wallpaper','Sort my desktop','Battery status','How are you doing?','How was your day?','I’m feeling bored','How is your day going so far?','Suggest a fun ten-minute study break','Play chess with me','Pawn to e4','Repeat your move','Undo move','Stop chess','Tell me a joke','Another one','Knock knock','Tell me a fun fact','Stand on a desktop folder','Inspect','Who are you?','What time is it?','Wave','Walk','Point','Climb','Stand on the search bar','Sit on the message box','Climb the channels','Stand on the video','Stand on a desktop icon','Hang from the search bar','Purr','Meow','Go to sleep','Disappear','Wake up','Sit']){
  const btn=document.createElement('button');btn.textContent=phrase;btn.onclick=()=>{dialog.close();command(phrase)};$('examples').append(btn)
 }
};
let ready=false;
async function sprites(){
 await artworkReady;
 for(const key of [...Object.keys(messages),"gate","sleepCarry"]){
  const strip=document.createElement('canvas');strip.width=112*24;strip.height=100;
  const c=strip.getContext('2d');
  for(let i=0;i<24;i++){
   c.save();c.translate(i*112,0);c.beginPath();c.rect(0,0,112,100);c.clip();
   drawCat(c,key,i/12,i/23);c.restore()
  }
  await send('sprite/'+key,await new Promise(done=>strip.toBlob(done)))
 }
 ready=true
}
$('desktop').title='Toggle Windows overlay';$('desktop').setAttribute('aria-label',$('desktop').title);
$('desktop').onclick=async()=>{
 const button=$('desktop');button.disabled=true;
 try{
  if(!desktop&&!ready)await sprites();
  if(!desktop)await send('delay',practice.active?'0':String(timeout));
  await send('overlay',desktop?'off':'on');desktop=!desktop;localStorage.mochiOverlay=desktop?'on':'off';
  button.setAttribute('aria-pressed',desktop);button.querySelector('span').textContent=desktop?'Exit desktop':'Desktop mode';
  if(desktop&&state==='nap')await send('action','nap');
  if(!turn)act('idle',desktop?'Desktop mode is on.':'I’m back!',false)
 }catch{say('Start the local Windows app')}finally{button.disabled=false}
};
window.addEventListener('pagehide',()=>{if(desktop)fetch('/overlay',{method:'POST',headers:{'X-Mochi':'1'},body:'off',keepalive:true})});
if(location.hash==='#desktop'||localStorage.mochiOverlay==='on')$('desktop').click();
let previous=0,previousIdleWidth=0,previousIdleHeight=0;
function frame(now){
 requestAnimationFrame(frame);
 if(drag?.held||dropping){
  gc.clearRect(0,0,112,100);ring(gc,now/1000,gate.classList.contains('hot')||dropping)
 }
 if(dropping)return;
 if(state==='hidden'){
  if(stage.style.left!=='50%'){stage.style.left='50%';stage.style.top='59%'}
  bubble.style.marginLeft='0px';pet.style.pointerEvents='none';return
 }
 if(now-previous<(state==='idle'?65:16))return;
 previous=now;
 if(!drag&&!practice.active&&timeout&&now-last>timeout*1000&&!['hidden','hide','listen','nap'].includes(state)&&!dialog.open){
  // Desktop interactions reset their own idle timer, independently of this preview.
  state='hide';start=now;say('')
 }
 if(!thinking&&state==='idle'&&!drag&&now>nextFidget&&!dialog.open){
  nextFidget=now+42000;state='scratch';start=now
 }
 let elapsed=now-start,progress=elapsed/(durations[state]||Infinity);
 if(progress>=1){
  state=state==='hide'?'hidden':'idle';progress=0;start=now;elapsed=0;
  if(state==='hidden')pet.style.pointerEvents='none';
  say(state==='hidden'?wakeHint():'');
  for(const b of $('actions').children)b.classList.remove('active')
 }
 if(state==='nap'&&elapsed>3000&&!bubble.hidden)say('');
 if(!thinking&&state==='idle'&&elapsed>Math.max(7500,bubble.textContent.length*68)&&!bubble.hidden)say('');
 if((state==='idle'||state==='nap')&&elapsed>7600&&!drag&&previousIdleWidth===innerWidth&&previousIdleHeight===innerHeight)return;
 previousIdleWidth=innerWidth;previousIdleHeight=innerHeight;
 if(drag?.held){drawCat(ctx,state==='nap'?'sleepCarry':'carry',elapsed/1000);return}
 if(state==='run')home.x=walkFrom+direction*Math.min(22,Math.max(0,(direction>0?81-walkFrom:walkFrom-19)))*progress;
 const x=home.x;
 stage.style.left=x+'%';
 const width=bubble.offsetWidth;
 const center=x*innerWidth/100;
 const safeCenter=Math.max(width/2+8,Math.min(innerWidth-width/2-8,center));
 bubble.style.marginLeft=(safeCenter-center)+'px';stage.style.top=home.y+'%';
 pet.style.pointerEvents=state==='hidden'?'none':'auto';
 drawCat(ctx,state,elapsed/1000,progress,state==="run"&&direction<0)
}
artworkReady.then(()=>requestAnimationFrame(frame)).catch(()=>say("Detective sprite unavailable"));
