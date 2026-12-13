'use strict';
// Deliberately limited literal first-person wording matches, not a symptom classifier.
(function(root){
  const rules=[
    ['Worry', /^(?:(?:today|lately|recently)\s*,?\s*)?i(?:\s+(?:am|feel|felt)|'m)\s+(?:(?:a bit|a little|very|really|quite)\s+)?(?:worried|nervous|anxious)\b/i],
    ['Low mood', /^(?:(?:today|lately|recently)\s*,?\s*)?i(?:\s+(?:am|feel|felt)|'m)\s+(?:(?:a bit|a little|very|really|quite)\s+)?(?:sad|upset|down|low)\b/i],
    ['Tiredness', /^(?:(?:today|lately|recently)\s*,?\s*)?i(?:\s+(?:am|feel|felt)|'m)\s+(?:(?:a bit|a little|very|really|quite)\s+)?(?:tired|sleepy|exhausted)\b/i],
    ['Sleep difficulty', /^(?:(?:today|lately|recently)\s*,?\s*)?i(?:\s+(?:have|had|am having)|'m having)\s+(?:trouble|difficulty)\s+sleeping\b|^i\s+(?:can't|cannot|couldn't)\s+sleep\b/i],
    ['Concentration difficulty', /^(?:(?:today|lately|recently)\s*,?\s*)?i(?:\s+(?:have|had|am having)|'m having)\s+(?:trouble|difficulty)\s+(?:concentrating|focusing)\b|^i\s+(?:can't|cannot|couldn't)\s+(?:concentrate|focus)\b/i]
  ];
  function collect(messages){
    const found=new Map();
    for(const m of messages||[]){
      if(m?.role!=='user'||typeof m.content!=='string')continue;
      const input=m.content.replace(/[’‘]/g,"'").trim();
      // Skip quoted, hypothetical, question and reported-speech messages; accept only narrow first-person forms.
      if(/["“”`?]/.test(input)||/\b(?:if|suppose|imagine|pretend|quote|quoted|example|fictional|character|said|says|told|asked|used to|not anymore|no longer|rather than|but not|not really|no trouble|without|don't|do not|never)\b/i.test(input))continue;
      for(const clause of input.split(/[.!;\n]+/).map(s=>s.trim())){
        for(const [label,pattern] of rules){
          const match=clause.match(pattern);
          if(!match)continue;
          if(/\b(?:not|no|never)\b/i.test(clause.slice(match[0].length)))continue;
          // Record just the literal matched wording, not the entire conversation or a risk score.
          found.set(label,{label,wording:match[0].slice(0,100)});
        }
      }
    }
    return [...found.values()];
  }
  const conditionNames=[
    ['Depression', /\bdepression\b/i],
    ['Anxiety', /\banxiety\b/i],
    ['OCD', /\b(?:ocd|obsessive[- ]compulsive disorder)\b/i],
    ['PTSD', /\b(?:ptsd|post[- ]traumatic stress disorder)\b/i]
  ];
  function conditions(messages){
    const userText=(messages||[]).filter(m=>m?.role==='user'&&typeof m.content==='string').map(m=>m.content);
    return conditionNames.map(([label,pattern])=>({label,mentioned:userText.some(text=>pattern.test(text))}));
  }
  const api={collect,conditions};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.SentiraMentions=api;
})(typeof globalThis!=='undefined'?globalThis:this);
