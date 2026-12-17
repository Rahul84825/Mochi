// Local practice partner. Only announced moves change the board.
import {Chess} from './vendor/chess.mjs';

const names={p:'pawn',n:'knight',b:'bishop',r:'rook',q:'queen',k:'king'};
const values={p:100,n:315,b:325,r:500,q:900,k:0};
const files={ay:'a',bee:'b',be:'b',see:'c',sea:'c',dee:'d',ee:'e',eff:'f',gee:'g',aitch:'h'};
const ranks=['zero','one','two','three','four','five','six','seven','eight'];

function describe(m){
 if(m.isKingsideCastle())return 'castle kingside';
 if(m.isQueensideCastle())return 'castle queenside';
 return names[m.piece]+' from '+m.from+(m.captured?' takes on ':' to ')+m.to+
  (m.promotion?', promoting to '+names[m.promotion]:'')+(m.san.endsWith('+')?', check':'')
}

function resolve(game,s){
 const moves=game.moves({verbose:true});
 s=s.replace(/^(?:i |my move is |please |now |play |move |my |the )+/,'');
 const direct=moves.filter(m=>[m.lan,m.san.replace(/[+#]$/,'').toLowerCase()].includes(s.replace(/[+#]$/,'')));
 if(direct.length)return direct;
 s=s.replace(/^(?:i |my move is |i'd like to |please |now |play |move |my |the )+/,'')
  .replace(/\bnight\b/g,'knight').replace(/\b(?:ate|eight)\b/g,'8')
  .replace(/\bfor\b/g,'4').replace(/\b(?:ay|bee|be|see|sea|dee|ee|eff|gee|aitch)\b/g,x=>files[x])
  .replace(/\b(?:one|two|three|four|five|six|seven)\b/g,x=>ranks.indexOf(x))
  .replace(/([a-h])[\s-]+([1-8])/g,'$1$2').replace(/ (?:please|check|checkmate)$/,'');
 if(/^castle(?: (?:king|queen) ?side)?$/.test(s))
  return moves.filter(m=>s.includes('queen')?m.isQueensideCastle():m.isKingsideCastle());
 const parts=s.match(/^(?:(pawn|knight|rook|bishop|queen|king|[nbrqk])\s*)?(?:from )?([a-h][1-8]|[a-h])?\s*(to |takes |captures |x)?(?:on )?([a-h][1-8])(?:\s*(?:promote (?:to )?|equals |=)?(queen|rook|bishop|knight|[qrbn]))?$/);
 if(!parts)return [];
 const [,piece,from,verb,to,promotion]=parts;
 const matches=(id,name)=>id===name||names[id]===name;
 return moves.filter(m=>m.to===to&&(!from||m.from.startsWith(from))&&
  (piece?matches(m.piece,piece):from?.length===2||m.piece==='p')&&
  (!verb||verb==='to '||m.captured)&&(promotion?matches(m.promotion,promotion):!m.promotion||m.promotion==='q'))
}

// Look one reply ahead. Prefer development and central pawns over aimless checks.
function gain(m){
 if(m.san.endsWith('#'))return 100000;
 let score=(values[m.captured]||0)+(m.promotion?values[m.promotion]-100:0);
 if(m.isKingsideCastle()||m.isQueensideCastle())score+=65;
 if('nb'.includes(m.piece)&&'18'.includes(m.from[1]))score+=21;
 if(/^[de][45]$/.test(m.to)&&m.piece==='p')score+=32;
 if(/^[c-f][3-6]$/.test(m.to))score+=10;
 if(m.piece==='k'&&!m.captured)score-=15;
 if(m.san.endsWith('+'))score+=5;
 return score
}

function chooseMove(game){
 let best=-Infinity, choice;
 for(const m of game.moves({verbose:true})){
  game.move(m);
  const responses=game.moves({verbose:true});
  const score=gain(m)-Math.max(0,...responses.map(gain));
  game.undo();
  if(score>best){best=score;choice=m}
 }
 return choice
}

export class Practice {
 game=null;
 side='w';
 get active(){return !!this.game&&!this.game.isGameOver()}
 finish(){
  if(this.game.isCheckmate())return this.game.turn()===this.side?'Checkmate. I won.':'Checkmate. You won!';
  if(this.game.isDraw())return this.game.isStalemate()?'Stalemate. Draw.':'The game is drawn.';
  return ''
 }
 reply(){
  const move=this.game.move(chooseMove(this.game));
  return ('My move is '+describe(move)+'. '+this.finish()).trim()
 }
 command(s){
  if(/^(?:please |can we |can you |let['’]?s |i want to )*(?:(?:start|play|new|restart)(?: a)?(?: new)? )?(?:(?:game|match) of )?chess(?: game| match)?(?: with me)?(?: as (?:white|black))?$/.test(s)){
   if(this.active&&!/\b(?:new|restart)\b/.test(s))return 'We’re already playing. Say “new chess game” to reset.';
   this.game=new Chess();
   this.side=s.endsWith('black')?'b':'w';
   return this.side==='w'?'You’re White. Tell me your move, like pawn to e4.':'You’re Black. '+this.reply()
  }
  if(!this.game)return null;
  // Short chess utterances can be fused into words or digits by tiny.en.
  s=s.replace(/^(?:ponto|pon to|pawn two|pawn 2|pawn too|pawned to)\s*(?=[a-h])/,'pawn to ')
     .replace(/^(?:92|9 to|night 2|knight two)\s*([a-h][1-8])$/,'knight to $1');
  if(/^(?:stop|end|quit|exit) chess(?: game)?$/.test(s)){
   this.game=null;return 'Chess practice ended.'
  }
  if(/^(?:repeat(?: (?:your|last|the last) move)?|what was your move|your move)$/.test(s)){
   const move=this.game.history({verbose:true}).at(-1);
   return move?'Last move was '+describe(move)+'.':'You move first.'
  }
  if(/^(?:undo(?: (?:my |last |chess )?move)?|take back|take that back)$/.test(s)){
   if(this.game.history().length<=(this.side==='b'?1:0))return 'No move of yours to undo yet.';
   this.game.undo();
   if(this.game.turn()!==this.side)this.game.undo();
   return 'Taken back. Your turn.'
  }
  if(!/^(?:(?:i |my move is |i'd like to |please |now |play |move |my |the )+)?(?:pawn\b|night\b|knight\b|bishop\b|rook\b|queen\b|king\b|castle\b|(?:[nbrqk]?[a-h][1-8]|[a-h]x[a-h][1-8]|[a-h][ -](?:[1-8]|one|two|three|four|for|five|six|seven|eight|ate)\b)|(?:ay|bee|be|see|sea|dee|ee|eff|gee|aitch) [1-8a-z]|o-o)/.test(s))return null;
  if(!this.active)return this.finish()+' Say new chess game to play again.';
  const matches=resolve(this.game,s);
  if(!matches.length)return 'I couldn’t match a legal move. Try saying the starting and ending squares.';
  if(matches.length>1)return 'Which '+names[matches[0].piece]+'? From '+matches.map(m=>m.from).join(' or ')+'?';
  const move=this.game.move(matches[0]);
  const note=move.san==='e4'&&this.game.history().length===1?'Nice opening! e4 controls the center. ':'You played '+describe(move)+'. ';
  return note+(this.finish()||this.reply())
 }
}
