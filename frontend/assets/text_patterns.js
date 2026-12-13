(function(root){
  'use strict';
  const topics=[
    ['Education',/\b(?:school|college|class(?:es)?|exams?|grades?|marks|study|studying|homework|assignments?|presentations?|revision)\b/i],
    ['Work and projects',/\b(?:work|jobs?|projects?|office|internships?|tasks?)\b/i],
    ['Hobbies and interests',/\b(?:hobbies|hobby|music|books?|movies?|sports?|games?|drawing|painting|reading|cooking)\b/i],
    ['Daily routines',/\b(?:morning|evening|breakfast|lunch|dinner|commute|routine|schedule|weekends?)\b/i],
    ['Family and friends',/\b(?:family|parents?|siblings?|friends?)\b/i]
  ];
  function analyze(messages){
    const texts=(Array.isArray(messages)?messages:[]).filter(m=>m?.role==='user'&&typeof m.content==='string'&&m.content.trim()).map(m=>m.content);
    const total=texts.length;
    return {user_turns:total,topics:topics.map(([label,pattern])=>{
      const count=texts.filter(text=>pattern.test(text)).length;
      return {label,matching_turns:count,percent:total?Math.round(count*1000/total)/10:null};
    })};
  }
  function visibleTopics(data){return (data?.topics||[]).filter(t=>Number.isFinite(t.percent)&&t.percent>0);}
  const api={analyze,visibleTopics};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.SentiraTextPatterns=api;
})(typeof globalThis!=='undefined'?globalThis:this);
