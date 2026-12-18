import {previewReply,voiceChoice,spokenDraft} from './preview-replies.mjs';
export const alternatives={
 wave:['Hey there!','Hi! Good to see you.'],inspect:['Let me look for clues.','Something caught my eye.'],
 dance:['One little victory dance.','All right, give me a beat.'],jump:['Up I go!','Watch this.'],
 nap:['Time for a quick nap.','Five more minutes.'],run:['Following the trail.','Let’s take a stroll.'],
 portal:['See you on the other side.','Taking the scenic route.'],hide:['Going undercover.','Call me when you need me.'],
 love:['Right here.','At your service.'],point:['Over there.','That way.'],idle:['Right here.','Staying put.'],
 wake:['I’m listening.','Hey, what’s up?','Right here. What do you need?'],speak:['Meow.','Mrrrow.']
};
const lastLine={};
export function choose(key,lines){
 const choices=lines.filter(line=>lastLine[key]!==line);
 return lastLine[key]=choices[Math.floor(Math.random()*choices.length)]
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
async function reason(ui,question,id){
 const {act,say,send}=ui;
 ui.thinking=true;
 ui.touch();
 say('Let me think…');
 try{
  const result=await (await send('reason',question.slice(0,240))).json();
  if(id!==ui.turn)return;
  ui.conversationUntil=performance.now()+30000;
  act('idle',result.text||'I couldn’t get a local answer. Can you ask that another way?')
 }catch{
  if(id===ui.turn)act('idle','The local chat model is unavailable. I can still use my basic commands.')
 }finally{if(id===ui.turn)ui.thinking=false}
}
export async function route(ui,raw,voice=false){
 const {act,send,say,practice,wake,desktop,timeout,chooseVoice,dismissDesktop,desktopResult}=ui;
 let state=ui.state;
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
  ui.turn++;ui.thinking=false;ui.conversationUntil=0;
  dismissDesktop();
  return act('hide','',false)
 }
 if(away){
  if(voice&&!desktopWake&&!wakeRequest)return;
  if(!s||wakeRequest||/^(?:come out|appear|show yourself)$/.test(s)){
   ui.turn++;ui.thinking=false;ui.lastCall=now;ui.conversationUntil=now+30000;
   return act('wake')
  }
  act('wake','',false);state=ui.state
 }
 if(state==='nap'){
  if(sleepRequest||(!wakeRequest&&!directed))return;
  ui.turn++;ui.thinking=false;ui.lastCall=now;
  if(wakeRequest||!s){ui.conversationUntil=now+30000;return act('wake')}
  act('wake','',false);state=ui.state
 }else if(sleepRequest||wakeRequest){
  ui.turn++;ui.thinking=false;
  return act(sleepRequest?'nap':'wake')
 }
 const confirmation=ui.pending&&previewReply(s,ui.pending);
 if(ui.pending==='styles'&&!confirmation&&s&&!desktopRequest(s)){
  say('Choose anime, northern lights, spring, sunset or rainy office.');
  return
 }
 const restoring=/^(?:undo|restore|revert)(?: it| (?:my |the |previous |old )*wallpaper)?$/.test(s);
 if(ui.pending){
  // A separate wake word must not consume the pending question.
  if(!s&&directed)return;
  if(voice&&!desktopWake&&!confirmation&&!restoring)return;
  // The next desktop request consumes or replaces the server preview.
  dismissDesktop(false)
 }
 if(confirmation)s=confirmation;
 if(s==='show your panel'&&(!voice||desktopWake))return ui.guide();
 const selectedVoice=voiceChoice(s);
 if(selectedVoice&&(!voice||desktopWake||/\bvoice\b/.test(s)))return chooseVoice(selectedVoice);
 const playing=practice.active;
 const chessReply=confirmation?null:practice.command(s);
 if(chessReply){
  ui.turn++;ui.thinking=false;
  if(desktop&&playing!==practice.active)send('delay',practice.active?'0':String(timeout)).catch(()=>{});
  return act('idle',chessReply)
 }
 const localRequest=!!confirmation||desktopRequest(s.replace(/^(?:(?:please|can you|could you|would you|just) )+/,''));
 const inChat=directed||!voice||now<ui.conversationUntil;
 // Ambient speech may match only known conversational or action patterns.
 // Never ask the model to interpret an arbitrary background transcript.
 const social=/^(?:how|what|who|tell|why|can i tell|i have a joke|want to hear|hi\b|hello\b|hey\b|good\b|thank|knock knock|another|one more|make me laugh|i |i['’]?m |am |feeling |bored\b|by the way |just wondering |please |can you |could you )/i.test(s);
 const action=/^(?:(?:can you|please|could you|would you|will you|mochi|just|lets|let's)\s+)*(?:jump|hop|bounce|dance|play music|inspect|investigate|wave|walk|run|stroll|patrol|climb|stand|go to sleep|sleep|wake up|hide|portal|teleport|disappear|vanish|go away|point|nap|rest|stop|stay|sit|home|mute|unmute|help|search|hang|land|meow|pet|purr|speak|talk|come back|come out|appear|show yourself|voice|be quiet)\b/.test(s);
 const undoVoice=restoring&&(now<ui.undoUntil||s.includes('wallpaper'));
 if(localRequest&&voice&&!desktopWake&&!confirmation&&!undoVoice){
  if(state!=='hidden'&&inChat)say('Say '+wake+' before a desktop command.');
  return
 }
 if(!inChat&&!social&&!action&&!confirmation&&!undoVoice)return;
 if(!inChat&&!confirmation&&state==='hidden'&&!/^(?:wake up|come back|come out|show yourself)$/.test(s))return;
 if(!s&&directed&&voice&&now-ui.lastCall<2200&&state!=='hidden')return;
 const id=++ui.turn;
 ui.thinking=false;
 if(directed)ui.conversationUntil=now+30000;
 if(!s&&directed){
  ui.lastCall=now;
  return act('wake')
 }
 if(/^(?:wake(?: up)?|come back|come out|appear|show yourself)$/.test(s))return act('wake');
 if(/^(?:mute|voice off|be quiet|stop talking)$/.test(s)){ui.audio(false);act('idle','Voice off',false);return}
 if(/^(?:unmute|voice on)$/.test(s)){ui.audio(true);act('speak','Voice on');return}
 // Match the first command word after wake words without rewriting any dictation.
 const tokens=[...raw.matchAll(/[^\s.,!?;:]+/g)];
 const first=tokens[tokens.length-s.split(' ').length];
 const question=confirmation|| (directed&&first?raw.slice(first.index):raw.trim());
 if(localRequest){
  const timer=setTimeout(()=>{if(id===ui.turn)say('Checking...')},350);
  try{
   const result=await (await send('assistant',voice?spokenDraft(question):question)).json();
   if(id!==ui.turn)return;
   if(result.text)return desktopResult(result)
  }catch{
   if(id===ui.turn)act('idle','I lost contact with the desktop assistant.');
   return
  }finally{clearTimeout(timer)}
 }
 if(/what time|tell me the time/.test(s))return act('speak','It’s '+new Date().toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}));
 if(/what (?:day|date)|today.?s date/.test(s))return act('speak',new Date().toLocaleDateString([],{weekday:'long',month:'long',day:'numeric'}));
 try{
  const result=await (await send('chat',s.slice(0,240))).json();
  if(id!==ui.turn)return;
  if(result.text){
   ui.conversationUntil=performance.now()+30000;
   return act('idle',result.text)
  }
 }catch{if(inChat)say('The local chat service is unavailable.')}
 if(id!==ui.turn)return;
 const ask=()=>{if(inChat)return reason(ui,question,id);say('Say '+wake+' before an open question.');ui.touch()};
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
  if(s==='home'){ui.home()}
  act(result[1])
 }
 else return ask()
}
