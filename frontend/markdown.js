/* Small, offline renderer. Generated content is always added as text/DOM,
   never evaluated or injected as HTML. Common TeX expressions use MathML. */
"use strict";
(() => {
  const el = (tag, cls, value) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const appendText = (node, value) => node.append(document.createTextNode(value));

  async function copyText(text, button, original = "Copy") {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
      } else {
        const field = el("textarea");
        field.value = text;
        field.style.cssText = "position:fixed;left:-9999px;top:0";
        document.body.append(field);
        field.select();
        let result;
        try { result = document.execCommand("copy"); }
        finally { field.remove(); }
        if (!result) throw Error("Clipboard unavailable");
      }
      button.textContent = "Copied";
    } catch {
      button.textContent = "Copy failed";
    }
    clearTimeout(button._copyTimer);
    button._copyTimer = setTimeout(() => { button.textContent = original; }, 1600);
  }
  function copyButton(text, label = "Copy") {
    const button = el("button", "copy-btn", label);
    button.type = "button";
    button.addEventListener("click", () => copyText(text, button, label));
    return button;
  }

  const ns = "http://www.w3.org/1998/Math/MathML";
  function mn(tag, value) {
    const n = document.createElementNS(ns, tag);
    if (value !== undefined) n.textContent = value;
    return n;
  }
  const symbols = {
    alpha:"α",beta:"β",gamma:"γ",delta:"δ",epsilon:"ε",varepsilon:"ε",theta:"θ",
    lambda:"λ",mu:"μ",sigma:"σ",pi:"π",rho:"ρ",tau:"τ",phi:"φ",varphi:"φ",omega:"ω",
    Gamma:"Γ",Delta:"Δ",Theta:"Θ",Lambda:"Λ",Sigma:"Σ",Pi:"Π",Phi:"Φ",Omega:"Ω",
    infty:"∞",times:"×",cdot:"·",div:"÷",pm:"±",mp:"∓",leq:"≤",le:"≤",geq:"≥",
    ge:"≥",neq:"≠",approx:"≈",equiv:"≡",in:"∈",notin:"∉",forall:"∀",exists:"∃",
    subset:"⊂",subseteq:"⊆",supset:"⊃",cup:"∪",cap:"∩",rightarrow:"→",to:"→",
    leftarrow:"←",Rightarrow:"⇒",leftrightarrow:"↔",partial:"∂",nabla:"∇",
    sum:"∑",prod:"∏",int:"∫",oint:"∮",ldots:"…",cdots:"⋯",langle:"⟨",rangle:"⟩",
    vert:"|",lvert:"|",rvert:"|"
  };
  const functions = new Set(["log","ln","sin","cos","tan","exp","lim","max","min","det","mod","arg"]);
  function texToMath(tex, display) {
    if (tex.length > 2000 || /\\begin\b|\\end\b/.test(tex)) return null;
    let i = 0, depth = 0;
    const spaces = () => {while (/\s/.test(tex[i] || "") && i < tex.length) i++;};
    function command() {
      if (tex[i++] !== "\\") throw Error("Expected command");
      const m = tex.slice(i).match(/^[A-Za-z]+/);
      if (m) {i += m[0].length; return m[0];}
      if (i < tex.length) return tex[i++];
      throw Error("Incomplete command");
    }
    function rawGroup() {
      spaces();
      if (tex[i++] !== "{") throw Error("Expected braced text");
      const start = i; let level = 1;
      while (i < tex.length && level) {
        if (tex[i] === "{" && tex[i-1] !== "\\") level++;
        if (tex[i] === "}" && tex[i-1] !== "\\") level--;
        i++;
      }
      if (level) throw Error("Unclosed group");
      return tex.slice(start,i-1).replace(/\\([%$#&_{}])/g,"$1");
    }
    function group() {
      spaces();
      if (tex[i] === "{") {
        i++; const result = sequence("}");
        if (tex[i++] !== "}") throw Error("Unclosed group");
        return result;
      }
      return atom(false);
    }
    function atom(readNumber = true) {
      spaces();
      if (++depth > 24) throw Error("Too deep");
      let n;
      const c = tex[i];
      if (c === "{") n = group();
      else if (c === "\\") {
        const cmd = command();
        if (["frac","dfrac","tfrac"].includes(cmd)) {n=mn("mfrac"); n.append(group(),group());}
        else if (cmd === "sqrt") {n=mn("msqrt");n.append(group());}
        else if (["text","textrm","textbf","operatorname"].includes(cmd)) n=mn("mtext",rawGroup());
        else if (["mathrm","mathbf","mathit","mathbb","mathcal","boldsymbol"].includes(cmd)) {
          n=group();const variants={mathrm:"normal",mathbf:"bold",mathit:"italic",mathbb:"double-struck",mathcal:"script",boldsymbol:"bold-italic"};n.setAttribute("mathvariant",variants[cmd]);
        }
        else if (["left","right","big","Big","bigg","Bigg","displaystyle","textstyle","limits","nolimits"].includes(cmd)) {
          if (cmd==="left" || cmd==="right") {spaces();if(tex[i]==="."){i++;n=mn("mrow");}else n=atom(false);}
          else n=mn("mrow");
        }
        else if ([",",";",":","!"," ","quad","qquad"].includes(cmd)) {n=mn("mspace");n.setAttribute("width",cmd==="quad"?"1em":cmd==="qquad"?"2em":".16em");}
        else if (functions.has(cmd)) {n=mn("mi",cmd);n.setAttribute("mathvariant","normal");}
        else if (Object.hasOwn(symbols,cmd)) {
          const val=symbols[cmd];n=mn(/^[α-ωΑ-Ω]$/.test(val)?"mi":"mo",val);
        }
        else if (/^[%$#&_{}|]$/.test(cmd)) n=mn("mo",cmd);
        else throw Error("Unsupported TeX");
      } else if (c && /\d/.test(c)) {
        const val=readNumber?tex.slice(i).match(/^\d+(?:\.\d+)?/)[0]:c;i+=val.length;n=mn("mn",val);
      } else if (c && /[A-Za-zα-ωΑ-Ω]/.test(c)) {i++;n=mn("mi",c);}
      else if (c && !"}_^".includes(c)) {i++;n=mn("mo",c);}
      else throw Error("Unexpected math character");
      depth--;
      return n;
    }
    function sequence(end) {
      if (++depth>24) throw Error("Too deep");
      const row=mn("mrow");
      while (i<tex.length && tex[i]!==end) {
        spaces();if(i>=tex.length || tex[i]===end)break;
        const base=atom();spaces();
        let sub=null,sup=null;
        while(tex[i]==="_"||tex[i]==="^"){
          const script=tex[i++];const part=group();
          if(script==="_"){if(sub)throw Error("Duplicate subscript");sub=part;}
          else {if(sup)throw Error("Duplicate superscript");sup=part;}
          spaces();
        }
        if(sub||sup){const n=mn(sub&&sup?"msubsup":sub?"msub":"msup");n.append(base);if(sub)n.append(sub);if(sup)n.append(sup);row.append(n);}
        else row.append(base);
      }
      depth--;
      return row;
    }
    try {
      const math=mn("math");
      math.setAttribute("display",display?"block":"inline");
      math.setAttribute("aria-label",tex);
      const parsed=sequence(null);
      if(i!==tex.length) return null;
      math.append(parsed);
      return math;
    } catch { return null; }
  }
  function formula(tex, display) {
    const outer = el(display?"div":"span",display?"math-block":"math-inline");
    outer.title = tex;
    const parsed = texToMath(tex,display);
    if (parsed) outer.append(parsed);
    else outer.append(el("code","math-fallback", (display?"\\[":"\\(")+tex+(display?"\\]":"\\)")));
    return outer;
  }

  function renderInline(parent, text, options, depth=0) {
    if(depth>5){appendText(parent,text);return;}
    // Inline tokens are consumed in order, leaving all other characters literal.
    const pattern = /(`[^`\n]+`|\\\([^\n]+?\\\)|\$[^$\n]+\$|\*\*[^*\n]+\*\*|__[^_\n]+__|~~[^~\n]+~~|\*[^*\n]+\*|\b_[^_\n]+_\b|\[[^\]\n]+\]\([^)\s]+\)|\[D\d+(?:\s*,\s*D\d+)*\])/gi;
    let last=0;
    for(const m of text.matchAll(pattern)){
      appendText(parent,text.slice(last,m.index));const token=m[0];let node;
      if(token[0]==="`") node=el("code","",token.slice(1,-1));
      else if(token.startsWith("\\(")) node=formula(token.slice(2,-2),false);
      else if(token.startsWith("$")){
        const content=token.slice(1,-1);
        // Avoid interpreting ordinary prices as math.
        if(/\\|[=^_+*/]|^[A-Za-z](?:\s|$)/.test(content))node=formula(content,false);
      }
      else if(/^\[D\d+(?:\s*,\s*D\d+)*\]$/i.test(token)){
        const ids=token.slice(1,-1).split(",").map(id=>id.trim().toUpperCase());
        if(options?.onCitation && ids.every(id=>options.sourceIds?.has(id))){
          node=el("button","citation",token);node.type="button";
          node.title="View cited sources";node.addEventListener("click",()=>options.onCitation(ids));
        }
      } else if(token.startsWith("[")){
        const link=token.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
        if(link){
          try {const url=new URL(link[2]);if(["http:","https:"].includes(url.protocol)){
            node=el("a","",link[1]);node.href=url.href;node.target="_blank";node.rel="noopener noreferrer";
          }}catch{}
        }
      } else {
        const double=token.startsWith("**")||token.startsWith("__")||token.startsWith("~~");
        node=el(token.startsWith("~~")?"del":double?"strong":"em");
        renderInline(node,token.slice(double?2:1,double?-2:-1),options,depth+1);
      }
      if(node)parent.append(node);else appendText(parent,token);
      last=m.index+token.length;
    }
    appendText(parent,text.slice(last));
  }
  function highlight(code, content, language){
    // Lightweight highlighting, not a full grammar. All tokens remain text.
    if(content.length>24000 || !/^(python|py|javascript|js|typescript|ts|java|c|cpp|c\+\+|csharp|cs|go|rust|rs|sql|bash|sh|powershell|ps1|json|yaml|yml|ruby|rb)$/i.test(language)){
      code.textContent=content;return;
    }
    const pattern=/(\/\/[^\n]*|\/\*[\s\S]*?\*\/|#[^\n]*|'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|\b(?:def|class|return|if|else|elif|for|while|in|not|and|or|import|from|as|try|except|finally|raise|with|lambda|yield|pass|break|continue|True|False|None|function|const|let|var|new|this|async|await|throw|export|default|switch|case|public|private|static|void|int|float|double|bool|struct|include|using|null|true|false|SELECT|FROM|WHERE|JOIN|GROUP|ORDER|BY|INSERT|UPDATE|DELETE|CREATE|VALUES|AS)\b|\b\d+(?:\.\d+)?\b)/g;
    let i=0;
    for(const m of content.matchAll(pattern)){
      appendText(code,content.slice(i,m.index));
      const t=m[0],cls=t.startsWith("#")||t.startsWith("//")||t.startsWith("/*")?"comment":/^['"]/.test(t)?"string":/^\d/.test(t)?"number":"keyword";
      code.append(el("span","token-"+cls,t));i=m.index+t.length;
    }
    appendText(code,content.slice(i));
  }
  function codeBlock(content,language){
    const box=el("div","code-block"),header=el("div","code-header");
    header.append(el("span","",language||"text"),copyButton(content,"Copy code"));
    const pre=el("pre"),code=el("code");highlight(code,content,language);
    pre.append(code);box.append(header,pre);return box;
  }
  const listMatch=line=>line.match(/^(\s*)([-*+]|\d+[.)])\s+(.+)$/);
  const indent=s=>s.replace(/\t/g,"    ").length;
  const cells=line=>line.trim().replace(/^\|/,"").replace(/\|$/,"").split(/(?<!\\)\|/).map(x=>x.trim().replace(/\\\|/g,"|"));
  const tableSep=line=>line&&line.includes("|")&&cells(line).every(x=>/^:?-{3,}:?$/.test(x));
  function listBlock(lines,i,options,depth=0){
    const first=listMatch(lines[i]),level=indent(first[1]),ordered=/^\d/.test(first[2]);
    const list=el(ordered?"ol":"ul");if(ordered)list.start=parseInt(first[2],10);
    let last=null;
    while(i<lines.length){
      let match=listMatch(lines[i]);
      if(!match){
        if(!lines[i].trim() && i+1<lines.length){
          const next=listMatch(lines[i+1]);if(next&&indent(next[1])>=level){i++;continue;}
        }else if(last&&lines[i].trim()&&indent(lines[i].match(/^\s*/)[0])>level){
          last.append(el("br"));renderInline(last,lines[i].trim(),options);i++;continue;
        }
        break;
      }
      const ind=indent(match[1]);
      if(ind<level)break;
      if(ind>level&&last&&depth<8){const nested=listBlock(lines,i,options,depth+1);last.append(nested.node);i=nested.index;continue;}
      if(ind!==level || /^\d/.test(match[2])!==ordered)break;
      last=el("li");if(ordered)last.value=parseInt(match[2],10);renderInline(last,match[3],options);list.append(last);i++;
    }
    return {node:list,index:i};
  }
  function renderMarkdown(container,markdown,options={},blockDepth=0){
    container.replaceChildren();
    if(blockDepth>12){container.textContent=String(markdown??"");return;}
    const lines=String(markdown??"").replace(/\r\n?/g,"\n").split("\n");
    let i=0;
    const blocks=l=>/^\s{0,3}(#{1,6}\s|>\s?|[-*+]\s|\d+[.)]\s|`{3,}|~{3,}|---+$|\*\*\*+$|___+$)/.test(l)||/^\s*(\\\[|\$\$)/.test(l);
    while(i<lines.length){
      const line=lines[i],trim=line.trim();
      if(!trim){i++;continue;}
      const opener=line.match(/^\s{0,3}(`{3,}|~{3,})\s*([^\s`~]*)/);
      if(opener){
        const close=new RegExp("^\\s{0,3}"+opener[1][0]+"{"+opener[1].length+",}\\s*$"),body=[];i++;
        while(i<lines.length&&!close.test(lines[i]))body.push(lines[i++]);
        if(i<lines.length)i++;
        container.append(codeBlock(body.join("\n"),opener[2]));continue;
      }
      if(trim.startsWith("\\[")||trim.startsWith("$$")){
        const closing=trim.startsWith("$$")?"$$":"\\]";
        let math=trim.slice(2),ended=math.includes(closing);i++;
        while(!ended&&i<lines.length){math+="\n"+lines[i++];ended=math.includes(closing);}
        if(ended){const k=math.indexOf(closing);container.append(formula(math.slice(0,k),true));const tail=math.slice(k+2).trim();if(tail){const p=el("p");renderInline(p,tail,options);container.append(p);}}
        else container.append(el("p","math-fallback",trim.slice(0,2)+math));
        continue;
      }
      if(/^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line)){container.append(el("hr"));i++;continue;}
      const heading=line.match(/^\s{0,3}(#{1,6})\s+(.+)$/);
      if(heading){const h=el("h"+heading[1].length);renderInline(h,heading[2].replace(/\s+#+$/,""),options);container.append(h);i++;continue;}
      if(line.includes("|")&&tableSep(lines[i+1])){
        const headers=cells(line),align=cells(lines[i+1]).map(s=>s.startsWith(":")&&s.endsWith(":")?"center":s.endsWith(":")?"right":"left");
        const wrap=el("div","table-wrap"),table=el("table"),thead=el("thead"),tr=el("tr");
        for(let j=0;j<headers.length;j++){const th=el("th");th.scope="col";th.style.textAlign=align[j]||"left";renderInline(th,headers[j],options);tr.append(th);}
        thead.append(tr);table.append(thead);const tbody=el("tbody");i+=2;
        while(i<lines.length&&lines[i].includes("|")&&lines[i].trim()){
          const row=cells(lines[i++]),r=el("tr");
          for(let j=0;j<headers.length;j++){const td=el("td");td.style.textAlign=align[j]||"left";renderInline(td,row[j]||"",options);r.append(td);}tbody.append(r);
        }
        table.append(tbody);wrap.append(table);container.append(wrap);continue;
      }
      if(listMatch(line)){const parsed=listBlock(lines,i,options);container.append(parsed.node);i=parsed.index;continue;}
      if(/^\s{0,3}>\s?/.test(line)){
        const block=el("blockquote"),parts=[];
        while(i<lines.length&&/^\s{0,3}>\s?/.test(lines[i]))parts.push(lines[i++].replace(/^\s{0,3}>\s?/,""));
        renderMarkdown(block,parts.join("\n"),options,blockDepth+1);container.append(block);continue;
      }
      const paragraph=el("p"),body=[trim];i++;
      while(i<lines.length&&lines[i].trim()&&!blocks(lines[i])&&!listMatch(lines[i])&&!(lines[i].includes("|")&&tableSep(lines[i+1])))body.push(lines[i++].trim());
      body.forEach((part,j)=>{if(j)paragraph.append(el("br"));renderInline(paragraph,part,options);});container.append(paragraph);
    }
  }

  window.AyushRender = { renderMarkdown, copyButton, texToMath };
})();
