import test from 'node:test';
import assert from 'node:assert/strict';
import {personLanes} from '../src/personLanes.js';

test('同一人员原始与追加申报上下连续，保留每条申报和人员固定顺序',()=>{
  const entries=[{id:'first',person_id:'u1'},{id:'second-person',person_id:'u2'},
    {id:'third-person',person_id:'u3'},{id:'append',person_id:'u1'}];
  const before=structuredClone(entries),lanes=personLanes(entries);
  assert.deepEqual(lanes.map(l=>[l.personId,l.startRow,l.rows]),[['u1',0,2],['u2',2,1],['u3',3,1]]);
  assert.deepEqual(lanes[0].entries.map(e=>e.id),['first','append']);
  assert.deepEqual(entries,before);
});

test('不按姓名合并人员，不丢失缺日期、停用或重复记录',()=>{
  const entries=[{id:'a',person_id:'u1',status:'withdrawn'},{id:'b',person_id:'u2'},
    {id:'c',person_id:'u1',duplicate:'duplicate'}];
  const lanes=personLanes(entries);
  assert.equal(lanes.length,2);assert.deepEqual(lanes[0].entries.map(e=>e.id),['a','c']);
  assert.deepEqual(personLanes([]),[]);
});
