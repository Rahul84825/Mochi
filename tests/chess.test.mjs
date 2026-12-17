import test from 'node:test';
import assert from 'node:assert/strict';
import {Practice} from '../chess-practice.mjs';

test('spoken and typed openings, no accidental moves',()=>{
 const p=new Practice();
 assert.equal(p.command('e4'),null);
 for(const command of ['e4','pawn to e4','ponto e4','pawn to e four','e four','move e2 to e4','e2e4']){
  p.command('new chess game');
  assert.match(p.command(command),/e4 controls the center.*My move is/);
  assert.equal(p.game.history().length,2);
  const fen=p.game.fen();
  assert.match(p.command('repeat your move'),/Last move/);
  assert.equal(p.command('how was your day'),null);
  assert.equal(p.command('hello'),null);
  assert.match(p.command('pawn to e8'),/legal move/);
  assert.equal(p.game.fen(),fen)
 }
});
test('practice game, undo, castling, exit and play as Black',()=>{
 const p=new Practice();
 p.command('play a game of chess with me');
 p.command('e4');
 const fen=p.game.fen();
 assert.match(p.command('night to f three'),/knight from g1/);
 p.command('undo move');
 assert.match(p.command('92f3'),/knight from g1/);
 p.command('undo move');
 assert.equal(p.game.fen(),fen);
 p.command('nf3'); p.command('bishop to c4');
 assert.match(p.command('castle kingside'),/You played castle kingside/);
 p.command('stop chess');
 assert.equal(p.command('e4'),null);
 assert.match(p.command('play chess as black'),/My move is/);
 assert.equal(p.game.turn(),'b')
});
test('ambiguity, promotion and mate',()=>{
 const p=new Practice();p.command('play chess');
 p.game.load('4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1');
 assert.match(p.command('knight to d2'),/Which knight/);
 assert.match(p.command('knight from b1 to d2'),/You played knight/);
 p.game.load('4k3/P7/8/8/8/8/8/4K3 w - - 0 1');
 assert.match(p.command('pawn to a8 promote to rook'),/promoting to rook/);
 p.game.load('7k/8/5KQ1/8/8/8/8/8 w - - 0 1');
 assert.match(p.command('queen to g7'),/Checkmate. You won/);
 assert.equal(p.active,false)
});
