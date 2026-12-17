import {previewReply,voiceChoice,spokenDraft} from '../preview-replies.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';

test('spoken wallpaper approval stays bound to the visible preview',()=>{
 for(const phrase of ['apply','apply it','apply the out','apply the changes','yes apply it','apply the wallpaper']){
  assert.equal(previewReply(phrase,'apply wallpaper'),'apply wallpaper');
  assert.equal(previewReply(phrase,'details'),null);
  assert.equal(previewReply(phrase,'styles'),null)
 }
 for(const phrase of ['undo wallpaper','do not apply','apply layout','apply it later','yes']){
  assert.equal(previewReply(phrase,'apply wallpaper'),null)
 }
 assert.equal(previewReply('cancel it','apply wallpaper'),'cancel');
 assert.equal(previewReply('another one','apply wallpaper'),'another anime wallpaper');
 assert.equal(previewReply('anime','styles'),'anime wallpaper');
 assert.equal(previewReply('apply wallpaper','apply layout'),null)
});

test('spoken voice changes and gaming prompts',()=>{
 assert.equal(voiceChoice('change the voice into mail'),'male');
 assert.equal(voiceChoice('switch to a female voice'),'female');
 assert.equal(voiceChoice('type switch to male voice'),null);
 assert.equal(previewReply('with discord','gaming'),'with discord');
 assert.equal(previewReply('game only','gaming'),'game only');
 assert.equal(previewReply('apply','gaming'),null);
 assert.equal(previewReply('with discord','apply wallpaper'),null)
});

test('short answers depend on the active prompt',()=>{
 for(const answer of ['northern lights','the northern lights','northern lightings']){
  assert.match(previewReply(answer,'styles'),/wallpaper$/);
  assert.equal(previewReply(answer,'gaming'),null);
 }
 assert.equal(previewReply('yes apply','gaming'),'with discord');
 assert.equal(previewReply('yes apply','styles'),null);
 assert.equal(previewReply('yes apply',undefined),null);
});

test('speech cannot authorize a desktop review',()=>{
 for(const phrase of ['yes','apply','apply it','run once'])assert.equal(previewReply(phrase,'review'),null);
 assert.equal(previewReply('cancel','review'),'cancel')
});

test('spoken punctuation is restricted to dictation',()=>{
 assert.equal(spokenDraft('dictate hello comma Sam full stop see you question mark'),'dictate Hello, Sam. See you?');
 assert.equal(spokenDraft('type here brief comma'),'type here brief comma');
 assert.equal(spokenDraft('dictate "please say comma"'),'dictate "please say comma"')
});
