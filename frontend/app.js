"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const node = (tag, cls, value) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (value !== undefined) n.textContent = value;
    return n;
  };
  const {renderMarkdown, copyButton} = window.AyushRender;
  const state = {
    id: null, conversations: [], documents: [], folders: [], folderId: "",
    busy: false, modelReady: false, documentsReady: true, noticeTimer: null, pendingUpload: null
  };
  const historyPanel = $("history-panel"), docsPanel = $("documents-panel");
  const messages = $("messages"), input = $("message-input"), modelSelect = $("model-select");
  const selectedFolders = new Map();

  // Preferences are not required for normal operation (private mode, etc.).
  function getPref(key) {try {return localStorage.getItem(key);} catch {return null;}}
  function setPref(key,value) {try {localStorage.setItem(key,value);} catch {}}
  function removePref(key) {try {localStorage.removeItem(key);} catch {}}
  function activateConversation(id) {
    state.id=id;
    if(id===null)removePref("ayushai_active_conversation");
    else setPref("ayushai_active_conversation",String(id));
  }
  function folderKey(id){return "ayushai_folder_scope_"+id;}
  function rememberFolder(id,folderId){
    selectedFolders.set(id,folderId);
    if(folderId)setPref(folderKey(id),folderId);
    else removePref(folderKey(id));
  }
  function savedFolder(id){return selectedFolders.get(id)??getPref(folderKey(id))??"";}

  function setTheme(theme) {
    if(!["system","light","dark"].includes(theme))theme="system";
    if(theme==="system")document.documentElement.removeAttribute("data-theme");
    else document.documentElement.dataset.theme=theme;
    $("theme-select").value=theme;
    setPref("ayushai_theme",theme);
  }
  setTheme(getPref("ayushai_theme")||"system");
  $("theme-select").addEventListener("change",()=>setTheme($("theme-select").value));

  function detailText(value){
    if(typeof value==="string")return value;
    if(Array.isArray(value))return value.map(e=>e?.msg||String(e)).join("; ");
    return value?.message||"Please check the server and try again.";
  }
  async function api(url,options={}){
    let response;
    try{response=await fetch(url,options);}catch{throw Error("Cannot reach the local backend. Make sure Lofyn is running.");}
    let data=null;
    try{data=await response.json();}catch{}
    if(!response.ok){
      const error=Error(detailText(data?.detail||"Request failed ("+response.status+")."));
      error.status=response.status;
      throw error;
    }
    if(data===null)throw Error("The backend returned an unexpected response.");
    return data;
  }
  function notice(text,error=false){
    clearTimeout(state.noticeTimer);
    $("notice-text").textContent=text;
    $("notice").classList.toggle("error",error);
    $("notice").hidden=false;
    if(!error)state.noticeTimer=setTimeout(()=>$("notice").hidden=true,8000);
  }
  function clearNotice(){clearTimeout(state.noticeTimer);$("notice").hidden=true;}
  $("dismiss-notice").addEventListener("click",clearNotice);

  let busyTimer=null,busyStart=0,busyLabel="";
  let activeJob=null;
  const stopButton=$("stop-button");
  function cancelledError(){
    const error=Error("Operation cancelled.");error.status=409;return error;
  }
  function isCancelled(error){
    return error.status===409&&error.message==="Operation cancelled.";
  }
  function checkJob(){
    if(activeJob?.requested)throw cancelledError();
  }
  async function stopJob(){
    const job=activeJob;
    if(!job||job.stopping)return;
    job.requested=true;job.stopping=true;changeBusyLabel("Stopping safely");refreshLocks();
    if(!job.id)return; // Stop before submission or between files.
    try{
      await api("/api/operations/"+job.id+"/cancel",{method:"POST"});
    }catch(error){
      if(activeJob!==job)return;
      job.stopping=false;
      notice("Could not send the stop request. Try Stop again. "+error.message,true);
      refreshLocks();
    }
  }
  stopButton.addEventListener("click",stopJob);

  async function operationRequest(url,options){
    const job=activeJob;
    if(!job)throw Error("No active operation.");
    checkJob();
    const reservation=await api("/api/operations",{method:"POST"});
    const id=reservation.id;job.id=id;
    let polling=false;
    const poll=async()=>{
      if(polling||activeJob!==job||job.id!==id||job.requested)return;
      polling=true;
      try{
        const status=await api("/api/operations/"+id);
        if(activeJob===job&&job.id===id&&!job.requested&&status.status==="running"&&status.progress)
          changeBusyLabel((job.prefix?job.prefix+" · ":"")+status.progress);
      }catch{}finally{polling=false;}
    };
    try{
      if(job.requested){
        await api("/api/operations/"+id+"/cancel",{method:"POST"});
        throw cancelledError();
      }
      const headers=new Headers(options.headers||{});
      headers.set("X-Lofyn-Operation",id);
      const timer=setInterval(poll,1000);
      try{return await api(url,{...options,headers});}
      finally{clearInterval(timer);}
    }finally{
      if(job.id===id)job.id=null;
    }
  }
  function refreshLocks(){
    document.querySelectorAll("[data-lock]").forEach(b=>b.disabled=state.busy||b.dataset.blocked==="true");
    document.querySelectorAll(".continue-btn").forEach(b=>{
      b.disabled=state.busy||!state.modelReady||!state.documentsReady;
    });
    modelSelect.disabled=state.busy||!state.modelReady;
    $("send-button").disabled=state.busy||!state.modelReady||!state.documentsReady;
    $("send-button").hidden=!!activeJob;
    stopButton.hidden=!activeJob;
    stopButton.disabled=!activeJob||activeJob.stopping;
    stopButton.textContent=activeJob?.stopping?"Stopping…":activeJob?.kind==="index"?"Cancel indexing":"Stop generating";
    $("show-tree").disabled=state.busy||!state.modelReady||!state.documentsReady;
    $("folder-select").disabled=state.busy||!state.folders.some(f=>["ready","partial"].includes(f.status));
    $("refresh-docs").disabled=state.busy||state.id===null;
  }
  function setBusy(value,label="Working"){
    state.busy=value;
    clearInterval(busyTimer);
    const indicator=$("busy-indicator");
    indicator.hidden=!value;
    if(value){
      busyStart=Date.now();busyLabel=label;
      const update=()=>indicator.textContent=busyLabel+" · "+Math.floor((Date.now()-busyStart)/1000)+"s";
      update();busyTimer=setInterval(update,1000);
    }
    refreshLocks();
  }
  function changeBusyLabel(label){busyLabel=label;}
  async function locked(label,task,kind=null){
    if(state.busy)return;
    if(kind)activeJob={kind,id:null,requested:false,stopping:false};
    setBusy(true,label);
    try{await task();}
    catch(error){
      if(isCancelled(error))notice(kind==="index"?"Indexing cancelled. Completed files were kept.":"Generation stopped.");
      else notice(error.message,true);
    }
    finally{activeJob=null;setBusy(false);}
  }

  function setDocs(open,remember=true){
    docsPanel.hidden=!open;
    $("toggle-docs").setAttribute("aria-expanded",String(open));
    // Mobile drawers are transient; do not overwrite the desktop preference.
    if(remember&&window.innerWidth>820)setPref("ayushai_documents_open",open?"1":"0");
    if(open&&window.innerWidth<=820)setHistory(false);
  }
  function setHistory(open){
    historyPanel.classList.toggle("open",open);
    $("toggle-history").setAttribute("aria-expanded",String(open));
    if(open&&window.innerWidth<=820)setDocs(false,false);
  }
  $("toggle-history").addEventListener("click",()=>setHistory(!historyPanel.classList.contains("open")));
  $("close-history").addEventListener("click",()=>setHistory(false));
  $("toggle-docs").addEventListener("click",()=>setDocs(docsPanel.hidden));
  $("close-docs").addEventListener("click",()=>setDocs(false));
  setDocs(window.innerWidth>820&&getPref("ayushai_documents_open")==="1",false);
  document.addEventListener("keydown",e=>{
    if(e.key==="Escape"&&!$("upload-dialog").open&&!$("rename-dialog").open&&window.innerWidth<=820){setHistory(false);setDocs(false);}
  });

  function scrollLatest(force=true){
    const area=$("chat-area");
    if(force||area.scrollHeight-area.scrollTop-area.clientHeight<120)
      requestAnimationFrame(()=>{area.scrollTop=area.scrollHeight;});
  }
  function showWelcome(){
    messages.replaceChildren();
    $("welcome").hidden=false;
    $("chat-area").scrollTop=0;
  }
  function showConversation(){$("welcome").hidden=true;}
  const human=value=>String(value??"").replaceAll("_"," ").replace(/^./,s=>s.toUpperCase());
  function metric(label,value){
    const box=node("div","analysis-metric");
    box.append(node("span","",label),node("b","",String(value)));
    return box;
  }
  function makeAnalysis(analysis,historical=false){
    const details=node("details","analysis-details");
    const operation=analysis.operation?human(analysis.operation):"Document analysis";
    const strategy=human(analysis.strategy||analysis.analysis_mode||"Analysis");
    const summary=node("summary","",operation+" · "+strategy);
    const body=node("div","analysis-body"),grid=node("div","analysis-grid");
    if(historical)body.append(node("div","muted","Saved at the time of this answer. Source files may have changed or been removed since then."));
    if(analysis.document_count!=null)grid.append(metric("Selected files",analysis.document_count));
    const coverage=analysis.coverage||{};
    if(coverage.contributing_documents!=null)grid.append(metric("Files with evidence",coverage.contributing_documents+" / "+coverage.selected_documents));
    else if(coverage.processed_batches!=null)grid.append(metric("Batches processed",coverage.processed_batches+" / "+coverage.total_batches));
    if(analysis.total_model_calls!=null)grid.append(metric("Model calls",analysis.total_model_calls));
    if(analysis.total_duration_seconds!=null)grid.append(metric("Model time",Number(analysis.total_duration_seconds).toFixed(1)+" s"));
    if(analysis.total_input_tokens!=null)grid.append(metric("Input tokens",analysis.total_input_tokens));
    if(analysis.total_output_tokens!=null)grid.append(metric("Output tokens",analysis.total_output_tokens));
    if(analysis.response_complete!=null||coverage.response_complete!=null)grid.append(metric("Generation", (analysis.response_complete??coverage.response_complete)?"Complete":"Incomplete"));
    if(grid.childNodes.length)body.append(grid);
    const sources=node("div","analysis-sources"),rows=new Map();
    const manifest=Array.isArray(analysis.sources)?analysis.sources:analysis.filename?[{source_name:analysis.relative_path||analysis.filename}]:[];
    if(manifest.length){
      const heading=node("b","","Sources");sources.append(heading);
      for(const source of manifest){
        const id=source.source_id;
        const row=node("div","source-row");
        row.append(node("b","",(id?"["+id+"] ":"")+(source.source_name||source.relative_path||source.filename||"Source")));
        const status=(analysis.document_statuses||[]).find(x=>x.source_id===id);
        if(status?.status)row.append(node("div","file-status",human(status.status)));
        else if(source.information_available===false)row.append(node("div","file-status failed","Evidence unavailable"));
        if(id)rows.set(String(id).toUpperCase(),row);
        sources.append(row);
      }
      body.append(sources);
    }
    const citations=analysis.citations;
    if(citations?.citation_check_performed){
      const info=node("div","",citations.has_evidence_citations?"Citation identifiers detected; claim accuracy is not automatically verified.":"No bracketed evidence citations detected.");
      body.append(info);
    }
    const warnings=[...new Set([...(analysis.warnings||[]),...(coverage.warnings||[]),...(citations?.warnings||[])])];
    if(warnings.length){const list=node("ul","analysis-warnings");for(const warning of warnings)list.append(node("li","",warning));body.append(list);}
    if(analysis.quality?.potential_repetition_detected)body.append(node("div","muted","Potential repetition detected in the generated answer."));
    if(analysis.semantic_coverage_verified===false||coverage.semantic_coverage_verified===false)
      body.append(node("div","muted","Processing statistics do not verify semantic completeness."));
    details.append(summary,body);
    return {
      details, sourceIds:new Set(rows.keys()),
      onCitation(ids){
        details.open=true;
        for(const row of rows.values())row.classList.remove("focus");
        for(const id of ids)rows.get(id)?.classList.add("focus");
        rows.get(ids[0])?.scrollIntoView({block:"nearest",behavior:"auto"});
      }
    };
  }
  function hitGenerationLimit(content){
    // Recognize the persisted server notice, including older saved answers.
    const marker="\n\n**Response notice:** The response reached its generation limit. ";
    const text=String(content??"").replace(/\r\n/g,"\n");
    const index=text.lastIndexOf(marker);
    if(index<0)return false;
    const tail=text.slice(index+marker.length).trimEnd();
    return [
      "Ask a more specific question for additional details.",
      "Ask me to continue from the last point, or ask a more specific question."
    ].some(notice=>tail===notice||tail.startsWith(notice+"\n\n**Retrieval notice:**"));
  }
  function addMessage(role,content,{error=false,pending=false,analysis=null,model=null,scroll=true,historical=false}={}){
    // Never use an old response to continue a newer conversation turn.
    messages.querySelectorAll(".continue-btn").forEach(b=>b.remove());
    const message=node("article","message "+(role==="user"?"user":"assistant"));
    if(error)message.classList.add("error");
    if(role==="assistant"){
      const header=node("div","message-header");
      header.append(node("span","assistant-mark",""),node("span","","Lofyn"));
      if(model)header.append(node("small","",model));
      message.append(header);
    }
    const body=node("div","message-content");
    const meta=analysis&&typeof analysis==="object"&&!Array.isArray(analysis)?makeAnalysis(analysis,historical):null;
    if(role==="assistant"&&!error&&!pending)renderMarkdown(body,content,meta||{});
    else body.textContent=String(content??"");
    message.append(body);
    if(meta)message.append(meta.details);
    if(role==="assistant"&&!error&&!pending){
      const actions=node("div","message-actions");
      actions.append(copyButton(String(content??""),"Copy response"));
      if(hitGenerationLimit(content)){
        const button=node("button","copy-btn continue-btn","Continue generating");
        button.type="button";
        button.title="Continue this answer with the selected local model and document scope";
        button.disabled=state.busy||!state.modelReady||!state.documentsReady;
        button.addEventListener("click",()=>{
          if(state.busy||button.disabled)return;
          return sendMessage("Continue from the last point.",{preserveDraft:true});
        });
        actions.append(button);
      }
      message.append(actions);
    }
    messages.append(message);
    if(scroll)scrollLatest();
    return message;
  }

  function titleForCurrent(){
    return state.conversations.find(c=>Number(c.id)===state.id)?.title||"New conversation";
  }
  function renderHistory(){
    const query=$("history-search").value.trim().toLowerCase(),list=$("conversation-list");
    list.replaceChildren();
    const filtered=state.conversations.filter(c=>String(c.title||"New conversation").toLowerCase().includes(query));
    if(!filtered.length)list.append(node("p","empty-state",query?"No matching conversations.":"No conversations yet."));
    for(const c of filtered){
      const id=Number(c.id),title=c.title||"New conversation",row=node("div","conversation-item");
      const open=node("button","open-chat",title);open.type="button";open.title=title;open.dataset.lock="";
      if(id===state.id)open.setAttribute("aria-current","true");
      open.addEventListener("click",()=>openConversation(id));
      const del=node("button","icon-button danger delete-chat","×");del.type="button";del.dataset.lock="";
      del.setAttribute("aria-label","Delete "+title);del.title="Delete conversation";
      del.addEventListener("click",()=>removeConversation(id,title));
      const rename=node("button","icon-button rename-chat","✎");
      rename.type="button";rename.dataset.lock="";
      rename.setAttribute("aria-label","Rename "+title);rename.title="Rename conversation";
      rename.addEventListener("click",()=>openRename(id,title));
      row.append(open,rename,del);list.append(row);
    }
    $("chat-title").textContent=titleForCurrent();
    refreshLocks();
  }
  async function loadConversations(){
    const data=await api("/api/conversations");state.conversations=data.conversations||[];renderHistory();
  }
  $("history-search").addEventListener("input",renderHistory);
  $("refresh-history").addEventListener("click",()=>locked("Refreshing conversations",loadConversations));

  function resetDocumentState(){
    state.documents=[];state.folders=[];state.folderId="";state.documentsReady=true;renderDocuments();
  }
  // Used both during startup (already locked) and ordinary conversation changes.
  async function loadConversation(id){
    const data=await api("/api/conversations/"+id+"/messages");
    activateConversation(id);resetDocumentState();
    messages.replaceChildren();
    if(data.messages?.length){
      showConversation();
      for(const m of data.messages)addMessage(m.role,m.content,{
        scroll:false,analysis:m.analysis,historical:true
      });
    }else showWelcome();
    renderHistory();
    try{await loadDocuments();}
    catch(err){notice("Could not load documents. Open Files and refresh their list before sending a message. "+err.message,true);}
    setHistory(false);scrollLatest();
  }
  async function openConversation(id){
    if(state.busy||state.id===id)return;
    await locked("Opening conversation",async()=>{
      clearNotice();await loadConversation(id);
    });
    input.focus();
  }

  let renameTarget=null;
  const renameDialog=$("rename-dialog"),renameInput=$("rename-input");
  function openRename(id,title){
    if(state.busy)return;
    renameTarget=id;renameInput.value=title;
    renameDialog.returnValue="cancel";
    renameDialog.showModal();
    renameInput.focus();renameInput.select();
  }
  renameDialog.addEventListener("close",()=>{
    const id=renameTarget;renameTarget=null;
    if(renameDialog.returnValue!=="confirm"||id===null)return;
    const title=renameInput.value.trim().replace(/\s+/g," ");
    if(!title||title.length>120){notice("Enter a conversation name between 1 and 120 characters.",true);return;}
    locked("Renaming conversation",async()=>{
      const data=await api("/api/conversations/"+id,{
        method:"PATCH",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({title})
      });
      const renamed=data.conversation;
      if(renamed)state.conversations=state.conversations.map(c=>Number(c.id)===id?renamed:c);
      renderHistory();
      try{await loadConversations();}
      catch(err){notice("Name saved, but conversation list could not refresh: "+err.message,true);return;}
      notice("Conversation renamed.");
    });
  });
  async function createConversation(){
    const data=await api("/api/conversations",{method:"POST"});
    activateConversation(Number(data.id));resetDocumentState();
    state.conversations=[{id:state.id,title:data.title||"New conversation"},...state.conversations];
    renderHistory();
    try{await loadConversations();}catch(err){notice("Conversation created, but history could not refresh: "+err.message,true);}
    return state.id;
  }
  async function ensureConversation(){return state.id===null?createConversation():state.id;}
  $("new-chat").addEventListener("click",()=>locked("Creating conversation",async()=>{
    clearNotice();await createConversation();showWelcome();input.value="";resizeInput();setHistory(false);input.focus();
  }));
  async function removeConversation(id,title){
    if(state.busy||!confirm('Delete "'+title+'" including its indexed documents and messages? This cannot be undone.'))return;
    await locked("Deleting conversation",async()=>{
      await api("/api/conversations/"+id,{method:"DELETE"});
      selectedFolders.delete(id);removePref(folderKey(id));state.conversations=state.conversations.filter(c=>Number(c.id)!==id);
      if(state.id===id){activateConversation(null);resetDocumentState();showWelcome();}
      renderHistory();await loadConversations();notice("Conversation deleted.");
    });
  }

  function formatBytes(bytes){
    if(!Number.isFinite(Number(bytes)))return "";
    const n=Number(bytes);if(n<1024*1024)return Math.ceil(n/1024)+" KB";
    if(n<1024*1024*1024)return (n/(1024*1024)).toFixed(1)+" MB";
    return (n/(1024*1024*1024)).toFixed(1)+" GB";
  }
  function updateScope(){
    const folder=state.folders.find(f=>f.id===state.folderId);
    $("scope-label").textContent=folder?"Folder: "+folder.folder_name:"All attached documents";
    $("composer-scope").textContent=folder?"Searching "+folder.folder_name:"All files in this conversation";
    $("scope-help").textContent=folder?"Document retrieval is restricted to this folder.":"The assistant may retrieve evidence from any ready document here.";
    $("show-tree").hidden=!folder;
    $("folder-select").value=state.folderId;
    document.querySelectorAll(".folder-card").forEach(card=>card.classList.toggle("active-folder",card.dataset.id===state.folderId));
    refreshLocks();
  }
  function setFolder(id){
    if(id&&!state.folders.some(f=>f.id===id&&["ready","partial"].includes(f.status)))id="";
    state.folderId=id;
    if(state.id!==null)rememberFolder(state.id,id);
    updateScope();
    if(id)for(const card of document.querySelectorAll(".folder-card"))if(card.dataset.id===id)card.open=true;
  }
  $("folder-select").addEventListener("change",()=>setFolder($("folder-select").value));
  function shortType(doc){return String(doc.file_type||String(doc.filename||"").split(".").pop()||"FILE").slice(0,6);}
  function fileRow(doc){
    const row=node("div","file-row"),type=node("span","file-type",shortType(doc));
    const info=node("div"),name=doc.relative_path||doc.filename||"Document";
    const title=node("div","file-name",name);title.title=name;
    const status=node("div","file-status "+(doc.status||""),human(doc.status||"Unknown"));
    const del=node("button","icon-button danger","×");del.type="button";del.dataset.lock="";
    del.title="Delete "+name;del.setAttribute("aria-label","Delete "+name);
    if(doc.status==="uploading"){del.dataset.blocked="true";del.disabled=true;}
    del.addEventListener("click",()=>removeDocument(doc));
    info.append(title,status);row.append(type,info,del);return row;
  }
  function folderCard(folder){
    const card=node("details","folder-card");card.dataset.id=folder.id;
    if(folder.id===state.folderId){card.classList.add("active-folder");card.open=true;}
    const files=state.documents.filter(d=>d.folder_id===folder.id);
    const sum=node("summary","",folder.folder_name+" · "+files.length+" file"+(files.length===1?"":"s"));
    const contents=node("div","folder-contents"),toolbar=node("div","folder-toolbar");
    toolbar.append(node("span","file-status "+(folder.status||""),human(folder.status||"Unknown")));
    if(["ready","partial"].includes(folder.status)){
      const select=node("button","secondary-btn small","Use folder");select.type="button";select.dataset.lock="";
      select.addEventListener("click",()=>setFolder(folder.id));toolbar.append(select);
    }
    const del=node("button","icon-button danger","×");del.type="button";del.dataset.lock="";
    del.title="Delete folder "+folder.folder_name;del.setAttribute("aria-label",del.title);
    if(folder.status==="uploading"){del.dataset.blocked="true";del.disabled=true;}
    del.addEventListener("click",()=>removeFolder(folder));toolbar.append(del);contents.append(toolbar);
    if(!files.length)contents.append(node("p","empty-state","No indexed files."));
    for(const doc of files)contents.append(fileRow(doc));
    card.append(sum,contents);return card;
  }
  function renderDocuments(){
    const list=$("document-list"),scope=$("folder-select");
    const expanded=new Set([...list.querySelectorAll(".folder-card[open]")].map(c=>c.dataset.id));
    list.replaceChildren();scope.replaceChildren(new Option("All attached files",""));
    const ready=state.documents.filter(d=>d.status==="ready").length;
    $("file-count").textContent=String(ready);
    if(!state.documents.length&&!state.folders.length){
      list.append(node("p","empty-state",state.id===null?"Add files to start a document conversation.":"No documents attached yet. Add files or a folder to ask questions about them."));
    }
    for(const folder of state.folders){
      if(["ready","partial"].includes(folder.status))scope.append(new Option(folder.folder_name,folder.id));
      const card=folderCard(folder);if(expanded.has(folder.id))card.open=true;list.append(card);
    }
    const known=new Set(state.folders.map(f=>f.id));
    for(const doc of state.documents)if(!doc.folder_id||!known.has(doc.folder_id))list.append(fileRow(doc));
    if(state.folderId&&!state.folders.some(f=>f.id===state.folderId&&["ready","partial"].includes(f.status)))state.folderId="";
    updateScope();
  }
  async function loadDocuments(){
    if(state.id===null){resetDocumentState();return;}
    const id=state.id;
    state.documentsReady=false;refreshLocks();
    const [docs,folders]=await Promise.all([api("/api/conversations/"+id+"/documents"),api("/api/conversations/"+id+"/folders")]);
    if(state.id!==id)return;
    state.documents=docs.documents||[];state.folders=folders.folders||[];
    state.folderId=savedFolder(id);
    state.documentsReady=true;
    renderDocuments();
    // Never restore a folder that has been deleted or is no longer ready.
    rememberFolder(id,state.folderId);
  }
  $("refresh-docs").addEventListener("click",()=>locked("Refreshing documents",loadDocuments));
  async function removeDocument(doc){
    if(state.busy||doc.status==="uploading"||!confirm("Remove "+(doc.relative_path||doc.filename)+" from this conversation?"))return;
    await locked("Deleting document",async()=>{
      await api("/api/documents/"+encodeURIComponent(doc.id),{method:"DELETE"});
      notice("Document deleted.");await loadDocuments();
    });
  }
  async function removeFolder(folder){
    if(state.busy||folder.status==="uploading"||!confirm('Delete folder "'+folder.folder_name+'" and all its indexed files?'))return;
    await locked("Deleting folder",async()=>{
      await api("/api/folders/"+encodeURIComponent(folder.id),{method:"DELETE"});
      if(state.folderId===folder.id)setFolder("");
      notice("Folder deleted.");await loadDocuments();
    });
  }

  const userPicker=$("files-input"),folderPicker=$("folder-input"),dialog=$("upload-dialog");
  // Avoid bulk-transferring common generated folders and hidden files.
  // The backend remains authoritative for supported file types and limits.
  const ignoredDirs=new Set([".git",".venv","venv","node_modules","__pycache__",".pytest_cache",".mypy_cache",".idea",".vscode"]);
  function selectedFilePath(file,isFolder){return isFolder?(file.webkitRelativePath||file.name).replaceAll("\\","/"):file.name;}
  function openPicker(folder){
    if(state.busy)return;
    if(folder && !("webkitdirectory" in folderPicker)){notice("This browser does not support folder selection. Use Edge or Chromium, or attach files individually.",true);return;}
    const picker=folder?folderPicker:userPicker;picker.value="";picker.click();
  }
  ["attach-files","add-files","welcome-files"].forEach(id=>$(id).addEventListener("click",()=>openPicker(false)));
  ["attach-folder","add-folder","welcome-folder"].forEach(id=>$(id).addEventListener("click",()=>openPicker(true)));
  userPicker.addEventListener("change",()=>reviewUpload([...userPicker.files],false));
  folderPicker.addEventListener("change",()=>reviewUpload([...folderPicker.files],true));
  function reviewUpload(files,isFolder){
    if(state.busy||!files.length)return;
    let folderName="",filtered=files;
    if(isFolder){
      folderName=selectedFilePath(files[0],true).split("/")[0];
      filtered=files.filter(f=>{
        const parts=selectedFilePath(f,true).split("/").slice(1);
        return !parts.some(p=>p.startsWith(".")||ignoredDirs.has(p.toLowerCase()));
      });
    }
    if(!filtered.length){notice("No files remain after excluding hidden and generated folder contents.",true);return;}
    if(isFolder&&filtered.length>500){notice("This folder still contains more than 500 files. Choose a smaller folder or attach files individually.",true);return;}
    const total=filtered.reduce((n,f)=>n+f.size,0);
    state.pendingUpload={files:filtered,folderName,isFolder};
    $("upload-title").textContent=isFolder?"Review "+folderName:"Review files";
    $("upload-summary").textContent=filtered.length+" selected · "+formatBytes(total)+(filtered.length!==files.length?" · "+(files.length-filtered.length)+" excluded":"");
    const list=$("upload-list");list.replaceChildren();
    for(const f of filtered.slice(0,150))list.append(node("div","",selectedFilePath(f,isFolder)+" · "+formatBytes(f.size)));
    if(filtered.length>150)list.append(node("div","muted","… and "+(filtered.length-150)+" more files"));
    $("upload-note").textContent=isFolder?"Hidden files and common dependency folders are excluded. The server filters unsupported file types and enforces limits. Indexing may take several minutes.":"Files are stored and indexed locally. The server checks file type and the 25 MB per-file limit.";
    if(!dialog.showModal){if(confirm($("upload-summary").textContent+"\nIndex these files?"))uploadConfirmed(state.pendingUpload);state.pendingUpload=null;return;}
    dialog.returnValue="cancel";dialog.showModal();
  }
  dialog.addEventListener("close",()=>{
    const selection=state.pendingUpload;state.pendingUpload=null;
    if(dialog.returnValue==="confirm"&&selection)uploadConfirmed(selection);
  });
  async function uploadConfirmed(selection){
    await locked("Preparing upload",async()=>{
      clearNotice();
      const id=await ensureConversation();
      checkJob();
      setDocs(true);
      if(selection.isFolder){
        changeBusyLabel("Uploading and indexing folder");
        const form=new FormData();form.append("folder_name",selection.folderName);
        for(const f of selection.files){form.append("files",f,f.name);form.append("relative_paths",selectedFilePath(f,true));}
        let data;
        try{data=await operationRequest("/api/conversations/"+id+"/folders",{method:"POST",body:form});}
        finally{try{await loadDocuments();}catch(err){notice("Could not refresh documents: "+err.message,true);}}
        const folder=data.folder||{};
        if(data.success && folder.folder_id)setFolder(folder.folder_id);
        const success=folder.successful_count??0,failed=folder.failed_count??0,skipped=folder.skipped_count??0;
        const problems=[...(folder.failed_files||[]),...(folder.skipped_files||[])].slice(0,3).map(f=>typeof f==="string"?f:(f.relative_path||f.filename||"File")+(f.reason?": "+f.reason:""));
        notice("Folder: "+success+" indexed, "+failed+" failed, "+skipped+" skipped."+(problems.length?" "+problems.join("; "):""),!data.success||failed>0);
      }else{
        let success=0;const failures=[];
        try{
          for(let i=0;i<selection.files.length;i++){
            checkJob();
            const file=selection.files[i];
            activeJob.prefix=(i+1)+"/"+selection.files.length;
            changeBusyLabel("Indexing "+(i+1)+"/"+selection.files.length+": "+file.name);
            if(file.size===0||file.size>25*1024*1024){failures.push(file.name+": empty or over 25 MB");continue;}
            const form=new FormData();form.append("file",file,file.name);
            try{const result=await operationRequest("/api/conversations/"+id+"/documents",{method:"POST",body:form});if(result.success)success++;else failures.push(file.name+": indexing not confirmed");}
            catch(err){if(isCancelled(err))throw err;failures.push(file.name+": "+err.message);}
            checkJob();
          }
        }finally{
          try{await loadDocuments();if(success>0)setFolder("");}
          catch(err){notice("Could not refresh documents: "+err.message,true);}
        }
        // Standalone uploads lie outside a selected folder.
        notice(success+" file"+(success===1?"":"s")+" indexed"+(failures.length?". "+failures.length+" failed: "+failures.slice(0,4).join("; "):"."),failures.length>0);
      }
      input.focus();
    },"index");
  }

  async function loadModels(){
    modelSelect.replaceChildren(new Option("Loading…",""));state.modelReady=false;refreshLocks();
    const dot=$("engine-dot"),label=$("engine-status");
    dot.className="status-dot";label.textContent="Connecting…";
    try{
      const health=await api("/api/health");
      if(health.status!=="ok")throw Error("Backend is not ready.");
      const data=await api("/api/models");const models=data.models||[];
      modelSelect.replaceChildren();
      if(!models.length){modelSelect.add(new Option("No models installed",""));dot.className="status-dot error";label.textContent="No models installed";notice("No Ollama models found. Install a model in Ollama, then refresh the list.",true);}
      else{
        const saved=getPref("ayushai_selected_model");
        const modelNames=models.map(m=>m.name);
        for(const m of models){const opt=new Option(m.name,m.name);opt.title=formatBytes(m.size);modelSelect.add(opt);}
        modelSelect.value=modelNames.includes(saved)?saved:(modelNames.includes(data.default_model)?data.default_model:modelNames[0]);
        setPref("ayushai_selected_model",modelSelect.value);state.modelReady=true;
        dot.className="status-dot ready";label.textContent="Local engine ready";
      }
    }catch(err){modelSelect.replaceChildren(new Option("Models unavailable",""));dot.className="status-dot error";label.textContent="Engine unavailable";notice(err.message,true);}
    finally{refreshLocks();}
  }
  modelSelect.addEventListener("change",()=>setPref("ayushai_selected_model",modelSelect.value));
  $("refresh-models").addEventListener("click",()=>locked("Refreshing models",loadModels));

  function resizeInput(){
    input.style.height="auto";input.style.height=Math.min(input.scrollHeight,180)+"px";
  }
  async function sendMessage(text,{preserveDraft=false}={}){
    const question=String(text||"").trim();
    if(state.busy||!question)return;
    if(!state.modelReady||!modelSelect.value){notice("Choose an installed local model first.",true);return;}
    if(!state.documentsReady){notice("Refresh the document list before sending a message.",true);return;}
    if(question.length>20000){notice("The request exceeds the 20,000-character API limit.",true);return;}
    await locked("Generating response",async()=>{
      const model=modelSelect.value,id=await ensureConversation();
      checkJob();
      const folderId=state.folderId;
      showConversation();addMessage("user",question);
      if(!preserveDraft){input.value="";resizeInput();}
      const pending=addMessage("assistant","Thinking…",{pending:true,model});
      try{
        const payload={message:question,model,conversation_id:id};
        if(folderId)payload.folder_id=folderId;
        const data=await operationRequest("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
        pending.remove();activateConversation(Number(data.conversation_id));
        addMessage("assistant",data.response,{analysis:data.analysis,model});
      }catch(err){
        pending.remove();
        if(isCancelled(err)){
          try{await loadConversation(id);}
          catch(refreshError){notice("Generation stopped, but history could not refresh: "+refreshError.message,true);return;}
          if(!preserveDraft&&!input.value){input.value=question;resizeInput();}
          notice("Generation stopped. You can edit your question or send another.");
        }else addMessage("assistant","Could not complete the request: "+err.message+" The original request may have been saved; check the conversation before repeating it.",{error:true,model});
      }
      try{await loadConversations();}catch(err){notice("Could not refresh history: "+err.message,true);}
      scrollLatest();
    },"chat");
    input.focus();
  }
  $("chat-form").addEventListener("submit",e=>{e.preventDefault();sendMessage(input.value);});
  input.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("chat-form").requestSubmit();}});
  input.addEventListener("input",resizeInput);
  document.querySelectorAll("[data-prompt]").forEach(b=>b.addEventListener("click",()=>{input.value=b.dataset.prompt;resizeInput();input.focus();}));
  $("show-tree").addEventListener("click",()=>{if(state.folderId)sendMessage("Show project structure.");});

  async function start(){
    setBusy(true,"Connecting");
    try{
      // A model error should not prevent users from seeing existing conversations.
      let historyLoaded=false;
      await Promise.all([loadModels(),loadConversations().then(()=>{historyLoaded=true;}).catch(e=>notice(e.message,true))]);
      resetDocumentState();showWelcome();
      if(historyLoaded){
        const saved=Number(getPref("ayushai_active_conversation"));
        if(Number.isSafeInteger(saved)&&saved>0){
          if(state.conversations.some(c=>Number(c.id)===saved)){
            try{await loadConversation(saved);}
            catch(err){
              if(err.status===404)activateConversation(null);
              notice("Could not restore the last conversation: "+err.message,true);
            }
          }else activateConversation(null);
        }
      }
    }finally{setBusy(false);}
  }
  start();
})();
