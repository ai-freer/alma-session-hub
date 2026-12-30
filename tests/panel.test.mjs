import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Script } from 'node:vm';
import { activate, copyText, find, handle, createReader } from '../plugin/main.mjs';

const id = '00000000-0000-4000-8000-000000000002';
const item = { id, agent:'codex', title:'预算 /home/example/my project', project:'案例',
  mode:'cli', archived:false, when:'2025-01-01', cwd:'/private', body:'secret', segments:[] };
const thread = { ...item, agent:'alma', id:'Abcdef_123456', mode:'alma', segments:[item] };
const message = { type:'find', client:'a'.repeat(32), request:4, query:'案例' };
const read = async () => ({items:[thread], total:1, warnings:['/private/error']});

test('only active native CLI UUIDs become commands', () => {
  for (const [agent, prefix] of [['codex','codex resume'], ['agy','agy --resume'], ['claude','claude --resume']]) {
    assert.equal(copyText({...item, agent}), prefix+' '+id);
  }
  for (const change of [{archived:true},{archived:undefined},{mode:'gateway'},{mode:'desktop'},
    {agent:'constructor'},{id:'local_'+id},{id:id+'\n'},{id:id+';echo test'},{id:id.replace('-','')}]) {
    assert.equal(copyText({...item,...change}), change.id ?? id);
  }
});

test('tool caps results and projects only safe metadata', async () => {
  const result = await find({query:' 案例 ',agent:'codex'}, async args => {
    assert.deepEqual(args,{query:'案例',agent:'codex',limit:8});
    return {items:Array(20).fill({...item,segments:[thread]}),total:20,warnings:['/private/error']};
  });
  assert.equal(result.items.length,8);
  assert.equal(result.items[0].id,id);
  assert.doesNotMatch(JSON.stringify(result), /secret|\/|segments|cwd|resume|body/);
  for (const bad of [{query:' '},{query:'x'.repeat(257)},{query:'x',agent:'other'},null]) {
    assert.ok((await find(bad,read)).error);
  }
  assert.doesNotMatch(JSON.stringify(await find({query:'案例'}, async ()=>{throw Error('/private')})), /private/);
});

test('panel is scoped per client and request, retains segments without source contents', async () => {
  assert.equal(await handle({...message,client:'bad'},read),null);
  assert.equal(await handle({...message,type:'resume'},read),null);
  const result = await handle(message,read);
  assert.equal(result.client,message.client);
  assert.equal(result.request,message.request);
  assert.equal(result.items[0].segments[0].copy,'codex resume '+id);
  assert.doesNotMatch(JSON.stringify(result), /secret|private|Users/);
});

test('only a verified Alma thread can be opened', async () => {
  const opened=[];
  const open = async url=>opened.push(url);
  const request = {...message,type:'open',id:thread.id};
  await handle({...request,id:'../../junk'},read,open);
  await handle({...request,id:'other_thread'},read,open);
  await handle(request,async()=>({items:[{...item,id:thread.id}]}),open);
  assert.deepEqual(opened,[]);
  await handle(request,read,open);
  assert.deepEqual(opened,['alma://thread/'+thread.id]);
});

test('manifest, page, activation and disposal use only the expected capabilities', async () => {
  const manifest = JSON.parse(readFileSync(new URL('../plugin/manifest.json',import.meta.url)));
  assert.equal(manifest.id,'alma-session-hub');
  assert.equal(manifest.version,'0.1.0');
  assert.deepEqual(manifest.contributes.tools.map(t=>t.id),['find']);
  let html, tool, count=0;
  const disposable = {dispose(){count++}};
  const plugin = await activate({id:manifest.id,
    tools:{register(name,t){tool=name;return disposable}},
    ui:{createPanel(options){html=options.html;return {...disposable,onMessage(){return disposable}}},
      createStatusBarItem(){return {...disposable,show(){}}}},
    commands:{register(){return disposable}}});
  assert.equal(tool,'find');
  assert.doesNotMatch(html,/innerHTML|setInterval|fetch\(|https?:\/\//);
  new Script(html.match(/<script>([\s\S]+?)<\/script>/)[1]);
  plugin.dispose();
  assert.equal(count,5);
});

test('reader uses fixed process, stdin, bounded output, timeout and minimal environment', async () => {
  let observed;
  const reader=createReader((bin,args,options,callback)=>{
    observed={bin,args,options};
    return {stdin:{on(){},end(data){observed.data=data;queueMicrotask(()=>callback(null,'{"items":[]}'))}}};
  });
  await reader.read({query:'hello'});
  assert.deepEqual(JSON.parse(observed.data),{query:'hello'});
  assert.equal(observed.args[0],'-B');
  assert.match(observed.args.at(-1),/inventory\.py$/);
  assert.ok(observed.options.timeout>0 && observed.options.maxBuffer>0 && !observed.options.shell);
  assert.ok(Object.keys(observed.options.env).every(k=>['HOME','PATH','LANG','PYTHONUTF8','PYTHONNOUSERSITE'].includes(k)));
  reader.dispose();
  await assert.rejects(reader.read({}));
});

test('panel bridge requests whole-project filtering, ignores stale replies and copies only on click', async () => {
  const html = readFileSync(new URL('../plugin/panel.html',import.meta.url),'utf8');
  class Element {
    constructor(text='',value='') { this.textContent=text; this.value=value; this.children=[]; }
    append(...nodes) { this.children.push(...nodes); }
    replaceChildren(...nodes) { this.children=nodes; }
    get childElementCount() { return this.children.length; }
  }
  const fields = new Map(Array.from(html.matchAll(/ id="(\w+)"/g), m=>[m[1],new Element()]));
  const get=id=>fields.get(id);
  const sent=[], clipboard=[];
  let receive;
  new Script(html.match(/<script>([\s\S]+?)<\/script>/)[1]).runInNewContext({
    window:{scrollTo(){}}, crypto, Option:Element,
    document:{getElementById:get,createElement:()=>new Element()},
    navigator:{clipboard:{writeText:async value=>clipboard.push(value)}},
    alma:{postMessage:m=>sent.push(m),onMessage:fn=>{receive=fn}}
  });
  assert.equal(sent.length,1);
  const projects=[{project:'案例',projectId:'codex:123'}];
  const data=async input=>({...await read(input),projects});
  receive(await handle(sent[0],data));
  get('project').value='codex:123';
  get('agent').value='codex';
  get('agent').onchange();
  assert.equal(sent.length,2);
  const response = await handle(sent[1], async params=>{
    assert.equal(params.projectId,'codex:123');
    assert.equal(params.agent,'codex');
    return data(params);
  });
  receive(response);
  receive({...response,request:sent[0].request,items:[]});
  receive({...response,client:'x'.repeat(32),items:[]});
  assert.equal(get('list').children.length,1);
  const details = get('list').children[0].children.at(-1);
  details.open=true;
  details.ontoggle();
  assert.deepEqual(clipboard,[]);
  await details.children[1].children.at(-1).children.at(-1).onclick();
  assert.deepEqual(clipboard,['codex resume '+id]);
  assert.equal(sent.length,2);
});

test('chat search refuses without affirmative local consent, before reading', async()=>{
  let calls=0;
  const dispatch=(await import('../plugin/main.mjs')).consentedFind;
  const inventory=async()=>{calls++;return {items:[],total:0}};
  for (const ask of [undefined,async()=>false,async()=>{throw Error('closed')},async()=>'no']) {
    const result=await dispatch({query:'demo'},inventory,ask);
    assert.equal(result.error,'consent_required');
  }
  assert.equal(calls,0);
  await dispatch({query:'demo'},inventory,async()=>true);
  assert.equal(calls,1);
});
