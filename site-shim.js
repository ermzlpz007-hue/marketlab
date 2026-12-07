/* Market Lab website shim.
   Inside Claude, Market Lab asks Claude for a few extras (a database, a voice, downloads, the Coach).
   On a normal website this file answers those requests with plain browser features instead:
   - real prices come from data/prices.json (updated by the GitHub Action in .github/workflows)
   - progress is saved in the browser (Market Lab does this by itself when no database is offered)
   - "Read it to me" uses the browser's built-in voice
   - backups download as a .txt file
   - the Coach stays hidden unless SITE.coachUrl points at a server you run (see README.md) */
(function(){
  const SITE = window.SITE = Object.assign({coachUrl:null, pricesUrl:"data/prices.json"}, window.SITE||{});

  /* real prices: a tiny read-only stand-in for the two database reads Market Lab makes */
  let pricesPromise=null;
  function loadPrices(){
    if(!pricesPromise) pricesPromise = fetch(SITE.pricesUrl+"?d="+new Date().toISOString().slice(0,13), {cache:"no-cache"})
      .then(r=>{ if(!r.ok) throw new Error("HTTP "+r.status); return r.json(); });
    return pricesPromise;
  }
  window.siteRealDb = async function(){
    return {
      doc(path){ return { onSnapshot(next, fail){
        loadPrices().then(p=>{ const meta = path==="realmeta/latest" ? p.meta : null; next({exists:!!meta, data:()=>meta, metadata:{fromCache:false}}); }).catch(e=>fail&&fail(e));
        return ()=>{}; } }; },
      collection(path){ return { onSnapshot(next, fail){
        loadPrices().then(p=>{ const docs = path==="real" ? Object.values(p.docs).map(d=>({id:d.id, data:()=>d})) : []; next({docs, size:docs.length, empty:!docs.length, metadata:{fromCache:false}}); }).catch(e=>fail&&fail(e));
        return ()=>{}; } }; }
    };
  };

  /* "Read it to me" with the browser's own voice */
  function makeTTS(){
    if(!("speechSynthesis" in window)) return null;
    let listeners=[];
    const emit=(state,reason)=>listeners.forEach(fn=>{ try{ fn({state,reason}); }catch(e){} });
    return {
      speak(text, opts={}){
        return new Promise((resolve,reject)=>{
          speechSynthesis.cancel();
          const u=new SpeechSynthesisUtterance(String(text).slice(0,2000));
          u.lang = (opts.language==="es") ? "es-ES" : "en-US";
          u.rate = opts.rate || 1;
          u.onstart=()=>emit("speaking");
          u.onend=()=>{ emit("idle","completed"); resolve(); };
          u.onerror=e=>{ emit("idle","error"); reject({code:e.error||"error"}); };
          speechSynthesis.speak(u);
        });
      },
      stop(){ speechSynthesis.cancel(); emit("idle","viewer_stopped"); },
      onState(fn){ listeners.push(fn); return ()=>{ listeners=listeners.filter(x=>x!==fn); }; }
    };
  }

  /* backup codes download as a text file */
  const downloads = { async save({filename, data}){
    const blob = data instanceof Blob ? data : new Blob([String(data)], {type:"text/plain"});
    const a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=filename||"market-lab-backup.txt";
    document.body.appendChild(a); a.click(); setTimeout(()=>{ URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    return {status:"saved"};
  } };

  /* the Coach: only when SITE.coachUrl in config.js points at your Coach server (coach-server/README.md).
     The server streams one JSON object per line: {"t":"..."} pieces of text, then {"done":true,"stop":"..."},
     or {"error":"rate_limited"|"not_configured"|"error"}. */
  function makeSample(){
    if(!SITE.coachUrl) return null;
    const declined = ()=> document.documentElement.lang==="es"
      ? "Lo siento, con eso no puedo ayudarte. Prueba a preguntarlo de otra forma."
      : "Sorry, I can't help with that one. Try asking about it a different way.";
    const sample = async function(input, opts={}){
      let r;
      try{ r = await fetch(SITE.coachUrl, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({input}), signal:opts.signal}); }
      catch(e){ throw {code: e && e.name==="AbortError" ? "aborted" : "error"}; }
      if(!r.ok){
        let err={}; try{ err = await r.json(); }catch(e){}
        throw {code: r.status===429 ? "rate_limited" : (r.status===403 || err.error==="not_configured") ? "not_granted" : "error"};
      }
      const reader = r.body.getReader(), dec = new TextDecoder();
      let buf="", text="", stop=null;
      const handle = line => {
        if(!line.trim()) return;
        const m = JSON.parse(line);
        if(m.t){ text += m.t; if(opts.onText) opts.onText({text, delta:m.t}); }
        else if(m.done){ stop = m.stop; }
        else if(m.error){ throw {code: m.error==="rate_limited" ? "rate_limited" : m.error==="not_configured" ? "not_granted" : "error", text}; }
      };
      for(;;){
        const {value, done} = await reader.read();
        if(done) break;
        buf += dec.decode(value, {stream:true});
        let i; while((i = buf.indexOf("\n")) >= 0){ handle(buf.slice(0,i)); buf = buf.slice(i+1); }
      }
      handle(buf);
      if(stop==="refusal"){ text = declined(); if(opts.onText) opts.onText({text, delta:""}); }
      else if(stop===null) throw {code:"error", text};
      return {text, truncated: stop==="max_tokens"};
    };
    sample.json = async (input, opts) => JSON.parse((await sample(input, opts)).text);
    sample.limits = async()=>({});
    return sample;
  }

  const tts = makeTTS(), sample = makeSample();
  window.claude = { use: async name => ({tts, downloads, sample})[name] || null };
})();
