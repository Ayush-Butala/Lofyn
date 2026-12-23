const fs=require("fs"),assert=require("assert/strict"),vm=require("vm");
class Element {
  constructor(tag){this.tagName=tag;this.childNodes=[];this._text="";this.className="";this.dataset={};this.style={};this.attrs={};this.listeners={};this.value="";this.hidden=false;this.disabled=false;}
  get textContent(){return this._text+this.childNodes.map(c=>c.textContent).join("")}
  set textContent(v){this._text=String(v);this.childNodes=[]}
  append(...items){for(let e of items){if(typeof e==="string"){e=new Element("#text");e.textContent=items[0]}e.parent=this;this.childNodes.push(e)}}
  replaceChildren(...items){this._text="";this.childNodes=[];this.append(...items)}
  add(e){this.append(e)}
  setAttribute(k,v){this.attrs[k]=String(v)}
  removeAttribute(k){delete this.attrs[k]}
  addEventListener(k,fn){(this.listeners[k]??=[]).push(fn)}
  async emit(k,e={}){for(const fn of this.listeners[k]||[])await fn({preventDefault(){},...e})}
  get classList(){let self=this;let list=()=>self.className.split(/\s+/).filter(Boolean);return {add(...xs){self.className=[...new Set([...list(),...xs])].join(" ")},remove(...xs){self.className=list().filter(x=>!xs.includes(x)).join(" ")},contains(x){return list().includes(x)},toggle(x,b){if(b===undefined)b=!this.contains(x);if(b)this.add(x);else this.remove(x)}}}
  querySelectorAll(q){return flatten(this).filter(e=>q==="[data-lock]"?"lock" in e.dataset:q==="[data-prompt]"?"prompt" in e.dataset:q===".folder-card[open]"?e.classList.contains("folder-card")&&e.open:q.startsWith(".")?e.classList.contains(q.slice(1)):e.tagName===q)}
  remove(){if(this.parent)this.parent.childNodes=this.parent.childNodes.filter(e=>e!==this)}
  focus(){} select(){} scrollIntoView(){} showModal(){this.open=true;} requestSubmit(){return this.emit('submit');}
}
function flatten(root){return root.childNodes.flatMap(c=>[c,...flatten(c)])}

const path=require("path");
const html=fs.readFileSync(path.join(__dirname,"frontend/index.html"),"utf8"),script=fs.readFileSync(path.join(__dirname,"frontend/app.js"),"utf8"),mdScript=fs.readFileSync(path.join(__dirname,"frontend/markdown.js"),"utf8");
const storage=new Map();let ids,root;
global.window=global;window.innerWidth=1440;window.isSecureContext=true;
Object.defineProperty(global,"navigator",{value:{clipboard:{writeText:async t=>{global.copied=t}}},configurable:true});
global.localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v)),removeItem:k=>storage.delete(k)};
global.requestAnimationFrame=fn=>fn();
global.Option=class extends Element{constructor(t,v){super("option");this.textContent=t;this.value=v}};
global.confirm=()=>true;
let checks=0;function check(label,condition){assert.ok(condition,label);checks++;console.log("PASS:",label)}
const wait=()=>new Promise(r=>setTimeout(r,25));
let conversations=[{id:1,title:"Reports"}],folders=[{id:"f1",folder_name:"Reports",status:"ready"}],documents=[{id:"d1",filename:"alpha.txt",folder_id:"f1",status:"ready"}];
let history=[{role:"user",content:"Previous question"},{role:"assistant",content:"Previous answer",analysis:null}],submits=[],requests=[];
let modelOffline=false,docsOffline=false;
let reservationCounter=0,holdChat=false,cancelCurrent=null;
let holdUpload=false,cancelUpload=null,uploadCalls=0;
const limitNotice="\n\n**Response notice:** The response reached its generation limit. Ask me to continue from the last point, or ask a more specific question.";
let nextAnswer="Partial result."+limitNotice;
const snapshot={operation:"comparison",strategy:"targeted_retrieval",sources:[{source_id:"D1",source_name:"alpha.txt"}],document_count:1,coverage:{selected_documents:1,contributing_documents:1,semantic_coverage_verified:false}};
global.fetch=async (path,options={})=>{
 requests.push([path,options]);const method=options.method||"GET";let data;
 if(path==="/api/health")data={status:"ok"};
 else if(path==="/api/models"){if(modelOffline)return {ok:false,status:502,json:async()=>({detail:"Model service unavailable"})};data={models:[{name:"qwen2.5:3b",size:2e9},{name:"other:1b",size:1e9}]};}
 else if(path==="/api/conversations")data={conversations};
 else if(path==="/api/conversations/1/messages")data={messages:history};
 else if(path==="/api/conversations/1"&&method==="PATCH"){let title=JSON.parse(options.body).title;conversations[0]={...conversations[0],title};data={conversation:conversations[0]};}
 else if(path==="/api/conversations/1"&&method==="DELETE"){conversations=[];data={deleted:true};}
 else if(path==="/api/operations"&&method==="POST")data={id:"op"+(++reservationCounter)};
 else if(path.startsWith("/api/operations/")&&path.endsWith("/cancel")){
   if(cancelCurrent){cancelCurrent();cancelCurrent=null;}
   if(cancelUpload){cancelUpload();cancelUpload=null;}
   data={status:"stopping"};
 }
 else if(path.startsWith("/api/operations/"))data={status:"running",progress:"Embedding batch 1/3"};
 else if(path.endsWith("/documents")&&method==="POST"){
   uploadCalls++;
   if(holdUpload){await new Promise(resolve=>cancelUpload=resolve);return {ok:false,status:409,json:async()=>({detail:"Operation cancelled."})};}
   data={success:true};
 }
 else if(path.endsWith("/documents")){if(docsOffline)return {ok:false,status:500,json:async()=>({detail:"Documents unavailable"})};data={documents};}
 else if(path.endsWith("/folders"))data={folders};
 else if(path==="/api/chat"){
   let payload=JSON.parse(options.body);submits.push(payload);
   assert.ok(options.headers.get("X-Lofyn-Operation"));
   history.push({role:"user",content:payload.message});
   if(holdChat){await new Promise(resolve=>cancelCurrent=resolve);return {ok:false,status:409,json:async()=>({detail:"Operation cancelled."})};}
   history.push({role:"assistant",content:nextAnswer,analysis:null});
   data={conversation_id:1,response:nextAnswer,analysis:null};
 }
 else throw Error("Unexpected "+path+" "+method);
 return {ok:true,json:async()=>JSON.parse(JSON.stringify(data))};
};
async function boot(){
 root=new Element("html");const body=new Element("body");root.append(body);ids={};
 for(const m of html.matchAll(/<([a-z][\w-]*)([^>]*\bid="([^"]+)"[^>]*)>/gi)){const e=new Element(m[1]);if(/\bdata-lock\b/.test(m[2]))e.dataset.lock="";if(/\bhidden\b/.test(m[2]))e.hidden=true;ids[m[3]]=e;body.append(e);}
 global.document={createElement:t=>new Element(t),createElementNS:(_,t)=>new Element(t),createTextNode:t=>{const n=new Element("#text");n.textContent=t;return n},getElementById:id=>ids[id],documentElement:root,body,querySelectorAll:q=>root.querySelectorAll(q),addEventListener(){}};
 vm.runInThisContext(mdScript);vm.runInThisContext(script);await wait();
}

async function main(){
 await boot();
 await ids["conversation-list"].querySelectorAll(".open-chat")[0].emit("click");await wait();
 const buttons=()=>ids.messages.querySelectorAll(".continue-btn");
 check("No action on normal complete answer",buttons().length===0);
 ids["folder-select"].value="f1";await ids["folder-select"].emit("change");
 ids["message-input"].value="Explain the document";
 await ids["chat-form"].emit("submit");await wait();
 check("Truncated answer exposes action",buttons().length===1&&!buttons()[0].disabled);
 await boot();
 check("Latest truncated answer restored after refresh",buttons().length===1&&!buttons()[0].disabled);
 ids["message-input"].value="Unsent draft";
 nextAnswer="Remaining material.";
 const b=buttons()[0];
 const call=b.emit("click");
 check("Continue action locks while waiting",b.disabled);
 await call;await wait();
 check("One scoped continuation request",submits.length===2&&submits[1].message==="Continue from the last point."&&submits[1].conversation_id===1&&submits[1].folder_id==="f1");
 check("Unsent draft preserved",ids["message-input"].value==="Unsent draft");
 check("Old action removed after complete response",buttons().length===0);
 await boot();
 check("Historical truncation not clickable after later turn",buttons().length===0);
 nextAnswer="Partial again."+limitNotice;
 ids["message-input"].value="Another question";await ids["chat-form"].emit("submit");await wait();
 nextAnswer="Still partial."+limitNotice;
 await buttons()[0].emit("click");await wait();
 check("Another truncated answer can continue again",buttons().length===1);
 modelOffline=true;await boot();
 check("Offline model disables continuation",buttons().length===1&&buttons()[0].disabled);
 modelOffline=false;docsOffline=true;await boot();
 check("Failed document load disables continuation",buttons().length===1&&buttons()[0].disabled);
 docsOffline=false;await ids["refresh-docs"].emit("click");await wait();
 check("Document recovery re-enables continuation",!buttons()[0].disabled);
 check("Stop hidden while idle",ids["stop-button"].hidden);
 holdChat=true;ids["message-input"].value="Long chat";
 const chat=ids["chat-form"].emit("submit");await wait();
 check("Stop displayed during chat",!ids["stop-button"].hidden&&ids["stop-button"].textContent==="Stop generating");
 check("Send hidden while running",ids["send-button"].hidden);
 await ids["stop-button"].emit("click");await chat;await wait();
 check("Stop sent to backend",requests.some(([url])=>url.endsWith("/cancel")));
 check("Stop hidden and Send available after cleanup",ids["stop-button"].hidden&&!ids["send-button"].hidden&&!ids["send-button"].disabled);
 check("No cancelled assistant persisted",history.at(-1).role==="user");
 check("Cancelled question returned to draft",ids["message-input"].value==="Long chat");
 holdChat=false;nextAnswer="New answer";ids["message-input"].value="New question";
 await ids["chat-form"].emit("submit");await wait();
 check("New chat succeeds after stop",history.at(-1).content==="New answer");
 holdUpload=true;
 ids["files-input"].files=[new File(["one"],"a.txt"),new File(["two"],"b.txt")];
 await ids["files-input"].emit("change");
 ids["upload-dialog"].returnValue="confirm";await ids["upload-dialog"].emit("close");await wait();
 check("Cancel indexing displayed during file upload",ids["stop-button"].textContent==="Cancel indexing"&&!ids["stop-button"].hidden);
 await ids["stop-button"].emit("click");await wait();
 check("Remaining selected files not submitted after cancel",uploadCalls===1);
 check("File list refreshed and chat unlocked",ids["stop-button"].hidden&&!ids["send-button"].disabled);
 console.log("ALL "+checks+" CONTINUE AND STOP BUTTON CHECKS PASSED (mock DOM/HTTP)");
 await ids["dismiss-notice"].emit("click");
}
main().catch(e=>{console.error(e);process.exitCode=1;});
