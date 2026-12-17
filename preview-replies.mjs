// Only exact, contextual responses may approve a pending desktop change.
export function previewReply(s, pending){
 const phrase=s.replace(/^please /,'').replace(/ please$/,'').replace(/\bwall paper\b/g,'wallpaper');
 if(!pending||pending==='details')return null;
 if(/^(?:no|no thanks|never mind|nevermind|cancel(?: it| that| preview| the changes| wallpaper)?|don't apply it)$/.test(phrase))return 'cancel';
 if(pending==='review')return null;
 if(pending==='gaming'){
  if(/^(?:game only|just the game|only the game|without discord)$/.test(phrase))return 'game only';
  if(/^(?:yes(?: apply(?: it)?)?|discord|with discord|open both|both)$/.test(phrase))return 'with discord';
  return null
 }
 if(pending!=='apply layout'){
  if(/^(?:another(?: one| wallpaper)?|next(?: one| wallpaper)?|something else|show me another one|try another|different one)$/.test(phrase))return 'another anime wallpaper';
  const style=phrase.match(/^(?:i want |give me |show me |something |if |maybe )?(?:an? |the )?(anime|northern light(?:ing)?s?|aurora|spring|train|sunset|rainy(?: office)?|dark|bright|lake|surprise me)(?: wallpaper)?$/);
  if(style)return style[1]+' wallpaper';
 }
 if(pending==='styles')return null;
 if(phrase===pending||/^(?:apply(?: it| this| that| the out| changes| the changes| this one)?|yes apply(?: it)?|set it|use this one)$/.test(phrase))return pending;
 if(pending==='apply wallpaper'&&/^(?:apply|set) (?:this|the|my) wallpaper$/.test(phrase))return pending;
 return null
}

export function voiceChoice(s){
 const phrase=s.replace(/^(?:(?:please|could you|can you|would you|just) )+/,'').replace(/ please$/,'');
 const match=phrase.match(/^(?:(?:change|switch|set|use|try|make|select|turn on) )?(?:(?:your|the|my) )?(?:voice )?(?:(?:to|into) )?(?:a |the )?(male|mail|female|female's|woman|man|girl|boy|feminine|masculine)(?: voice| mode| voice mode)?$/);
 if(!match||phrase==='mail'||phrase==='man'||phrase==='woman')return null;
 return /^(?:male|mail|man|boy|masculine)$/.test(match[1])?'male':'female'
}

// Spoken punctuation is opt-in via "dictate". Typed and quoted drafts stay literal.
export function spokenDraft(text){
 const prefix=text.match(/^dictate\s+/i);
 if(!prefix)return text;
 let body=text.slice(prefix[0].length);
 if(/^["'\u2018\u201c]/.test(body))return text;
 const marks={'full stop':'.','comma':',','question mark':'?','new line':'\n','exclamation mark':'!'};
 body=body.replace(/\s*\b(full stop|comma|question mark|new line|exclamation mark)\b[.,!?]?\s*/gi,
  (_,word)=>marks[word.toLowerCase()]+(word.toLowerCase()==='new line'?'':' ')).trim();
 body=body.replace(/(^|[.!?]\s+|\n)([a-z])/g,(_,space,c)=>space+c.toUpperCase());
 return prefix[0]+body
}
