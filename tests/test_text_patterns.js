const assert=require('node:assert/strict');
const {analyze,visibleTopics}=require('../frontend/assets/text_patterns.js');
const u=content=>({role:'user',content});
assert.equal(analyze([]).topics[0].percent,null);
const result=analyze([u('I have an exam and a project.'),{role:'assistant',content:'Enjoy your hobbies.'},u('I am reading books.')]);
assert.equal(result.user_turns,2);
assert.deepEqual(result.topics.map(t=>t.percent),[50,50,50,0,0]);
assert.equal(analyze([u('exam exam exam')]).topics[0].matching_turns,1);
assert.equal(analyze([u('My exam is tomorrow.'),u('My college assignment is due.')]).topics[0].percent,100);
assert.equal(analyze([u(''),u('  '),{role:'assistant',content:'exam'}]).user_turns,0);
console.log('Text pattern checks passed. Assistant turns excluded; no health classification.');

assert.deepEqual(visibleTopics(result).map(t=>t.percent),[50,50,50]);
assert.deepEqual(visibleTopics(analyze([])),[]);
assert.deepEqual(visibleTopics(analyze([u("Hello!")])),[]);
