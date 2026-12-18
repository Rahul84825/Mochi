// No HTTP listener. The Qt parent owns audio, windows and all desktop actions.
import {createInterface} from 'node:readline';
import {Practice} from './chess-practice.mjs';
import {alternatives,choose,route} from './mochi-router.mjs';

const emit=message=>process.stdout.write(JSON.stringify(message)+'\n');
const requests=new Map();
let serial=0;
function send(path,body){
 if(path==='delay'){emit({delay:Number(body)});return Promise.resolve()}
 return new Promise(resolve=>{
  requests.set(++serial,resolve);
  emit({id:serial,path,body})
 })
}
function dismissDesktop(cancel=true){
 if(!ui.pending)return;
 ui.pending=null;
 emit({dismiss:true});
 if(cancel)send('assistant','cancel preview')
}
function act(key,text,spoken=true,target=key){
 if(key==='nap'){ui.conversationUntil=0;dismissDesktop()}
 ui.state=key;
 const reply=text||(alternatives[key]?choose(key,alternatives[key]):'');
 emit({action:target,text:spoken?reply:''})
}
function desktopResult(result){
 act('idle',result.text);
 if(/^(Wallpaper applied|Icons sorted)/.test(result.text))ui.undoUntil=performance.now()+90000;
 ui.pending=result.gaming?'gaming':result.styles?'styles':result.preview?'apply wallpaper':
  result.confirm?'apply layout':result.review?'review':null;
 if(result.preview||result.review||result.service||result.text.length>190)emit({details:result})
}
const ui={
 state:'idle',desktop:true,wake:'Mochi',timeout:150,turn:0,thinking:false,
 undoUntil:0,conversationUntil:0,lastCall:-Infinity,practice:new Practice(),
 act,send,desktopResult,dismissDesktop,
 say:hint=>emit({hint}),guide:()=>emit({guide:true}),
 audio:on=>emit({voice:on?'on':'off'}),
 chooseVoice(mode){ui.turn++;emit({voice:mode});act('idle','How does this sound?')},
 touch(){},home(){emit({home:true})}
};
createInterface({input:process.stdin}).on('line',async line=>{
 try{
  const msg=JSON.parse(line);
  if(msg.id){
   requests.get(msg.id)?.({json:()=>msg.result});
   requests.delete(msg.id);
  }else if(msg.dismiss){
   dismissDesktop(false)
  }else{
   ui.state=msg.state;
   await route(ui,msg.text,msg.voice)
  }
 }catch{emit({hint:'Could not process that command. Please try again.'})}
});
