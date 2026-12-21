import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import worker from './dist/server/index.js'
const read=name=>readFileSync(name,'utf8')
const [cases,evaluate]=new Function(read('assets/cases.js')+'\n'+read('assets/screen.js')+'\nreturn [cases,evaluate]')()
for(const c of cases){
 const actual=evaluate(c,c.rate-c.spread/100)
 assert.equal(actual.status,c.status)
 assert.ok(Math.abs(actual.now-c.now)<1e-8)
}
const db=new DatabaseSync(':memory:')
db.exec(read('drizzle/0000_workspace.sql'))
const DB={prepare(sql){const q=db.prepare(sql);return {bind(...args){return {first:()=>q.get(...args),run:()=>({meta:q.run(...args)})}}}}}
const origin='https://example.org'
function request(owner,record){
 const headers={origin,'content-type':'application/json'}
 if(owner)headers['oai-authenticated-user-id']=owner
 const body=JSON.stringify(record)
 if(body)headers['content-length']=String(body.length)
 return worker.fetch(new Request(origin+'/api/workspace',{method:body?'PUT':'GET',body,headers}),{DB})
}
const deal=Object.fromEntries('name ev e debt sub subRate oldR spread amort sweep tx maxLev minCover growth conversion x h'.split(' ').map(k=>[k,cases[2][k]]))
const data={owner:'test',revision:0,deals:[deal]}
assert.equal((await request()).status,401)
assert.equal((await request('test',data)).status,200)
assert.equal((await request('test',data)).status,409)
assert.equal((await request('other',data)).status,403)
assert.deepEqual((await (await request('other')).json()).deals,[])
assert.deepEqual((await (await request('test')).json()).deals,[deal])
assert.equal((await request('test',{...data,revision:1,deals:[]})).status,200)
assert.equal((await request('test',{...data,revision:2,deals:[{...deal,debt:999}]})).status,400)
globalThis.fetch=async()=>Response.error()
assert.equal((await worker.fetch(new Request(origin+'/api/sofr'))).status,503)
console.log('Model parity, storage, isolation, stale revisions, validation and feed failure passed')

const archive = new Function(read('assets/archive.js')+'\nreturn archive')()
const fixtures = new Function('archive','document',read('assets/notes.js'))
let notes
fixtures({mount:(_,rows)=>{notes=rows}}, {getElementById:()=>null})
assert.equal(archive.retrieve('Which deal needed a leadership handover?',notes)[0].name,'Project Vertex')
assert.deepEqual(archive.retrieve('Project UnknownCo hurdle',notes),[])
assert.deepEqual(archive.retrieve('Who needed a leadership handover?',[]),[])
console.log('Archive citations, unknown names and empty archive passed')
