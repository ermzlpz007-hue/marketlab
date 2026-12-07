/* Market Lab website shim.
   Inside Claude, Market Lab asks Claude for a few extras (a database, a voice, downloads, the Coach).
   On a normal website this file answers those requests with plain browser features instead:
   - real prices come from data/prices.json (updated by the GitHub Action in .github/workflows)
   - progress is saved in the browser, or with a Google account once sign-in is set up in config.js (README.md)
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

  /* Google sign-in (optional): with SITE.firebase set in config.js, people can sign in with Google
     and their progress is saved to their account in Firebase, so it follows them to any device.
     Market Lab already knows how to save to an online account; these two stand-ins plug Firebase into it. */
  const tr = (en, es) => document.documentElement.lang === "es" ? es : en;
  // which Google account the progress kept in this browser belongs to, so it never ends up in someone else's account
  const ACCOUNT_KEY = "marketlab-account";
  const lsGet = k => { try{ return localStorage.getItem(k); }catch(e){ return null; } };
  const lsSet = (k, v) => { try{ v==null ? localStorage.removeItem(k) : localStorage.setItem(k, v); }catch(e){} };
  // the app reads this to show "Sign in with Google" links: null = sign-in isn't set up, "out" or "in"
  const account = window.siteAccount = {state:null};
  const withTimeout = (p, ms) => Promise.race([Promise.resolve(p).catch(()=>false), new Promise(r=>setTimeout(()=>r(false), ms))]);
  let fbPromise = null;
  function loadFirebase(){
    if(!SITE.firebase) return Promise.resolve(null);
    if(!fbPromise) fbPromise = (async()=>{
      const base = SITE.firebaseBase || "https://www.gstatic.com/firebasejs/13.4.0/";
      const [appM, authM, fsM] = await Promise.all([import(base+"firebase-app.js"), import(base+"firebase-auth.js"), import(base+"firebase-firestore.js")]);
      const app = appM.initializeApp(SITE.firebase);
      const auth = authM.getAuth(app);
      await auth.authStateReady();
      account.state = auth.currentUser ? "in" : "out";
      return {auth, db: fsM.getFirestore(app), authM, fsM};
    })().catch(e=>{ console.warn("Google sign-in couldn't load", e); return null; });
    return fbPromise;
  }
  const progressRef = (fb, path) => fb.fsM.doc(fb.db, path);
  async function cloudUser(){
    const fb = await loadFirebase(); const u = fb && fb.auth.currentUser;
    if(!u) return null;
    lsSet(ACCOUNT_KEY, u.uid);
    return {
      isOwner: async()=>false,
      can: async()=>true,
      id: async()=>u.uid,
      me: async()=>({id:u.uid, name:u.displayName||""})
    };
  }
  async function cloudDb(){
    const fb = await loadFirebase(); if(!fb || !fb.auth.currentUser) return null;
    // progress is stored as one JSON text field, so any shape of saved data fits Firestore's rules
    return { collection(path){ return { doc(id){ const ref = progressRef(fb, path+"/"+id); return {
      async get(){ const s = await fb.fsM.getDoc(ref); const d = s.exists() ? s.data() : null;
        return {exists: !!(d && d.json), data: ()=> d && d.json ? JSON.parse(d.json) : undefined}; },
      async set(obj){ await fb.fsM.setDoc(ref, {json: JSON.stringify(obj), xp: obj.xp||0, updated: fb.fsM.serverTimestamp()}); }
    }; } }; } };
  }

  const googleProvider = fb => { const p = new fb.authM.GoogleAuthProvider(); p.setCustomParameters({prompt:"select_account"}); return p; };
  const authError = c =>
    c==="auth/popup-closed-by-user" || c==="auth/cancelled-popup-request" ? "" :
    c==="auth/popup-blocked" ? tr("Your browser blocked the Google window. Allow pop-ups for this site, then try again.","Tu navegador bloqueó la ventana de Google. Permite las ventanas emergentes en esta web y vuelve a intentarlo.") :
    ["auth/unauthorized-domain","auth/operation-not-allowed","auth/configuration-not-found","auth/invalid-api-key"].includes(c) ? tr("Google sign-in isn't fully set up on this website yet.","El inicio de sesión con Google aún no está del todo preparado en esta web.") :
    c==="auth/user-mismatch" ? tr("That's a different Google account. Choose the one you're signed in with.","Esa es otra cuenta de Google. Elige la cuenta con la que has iniciado sesión.") :
    tr("That didn't work. Check your connection and try again.","No ha funcionado. Revisa tu conexión y vuelve a intentarlo.");

  function authDialog(fb){
    document.getElementById("auth-dialog")?.remove();
    document.getElementById("drawer")?.remove(); // the Settings panel, if it's open
    const u = fb.auth.currentUser, P = window.siteProgress;
    const notSaving = u && P && P.kind()==="browser";
    const d = document.createElement("div"); d.className="drawer"; d.id="auth-dialog";
    const inner = u ? `
      <h2>${tr("Your account","Tu cuenta")}</h2>
      <p>${tr("Signed in as","Has iniciado sesión como")} <b data-name></b>.${notSaving ? "" : " "+tr("Your progress saves to your Google account automatically.","Tu progreso se guarda solo en tu cuenta de Google.")}</p>
      ${notSaving ? `<p class="small confirm">${tr("Your progress couldn't reach your account just now, so for the moment it's saved in this browser. Reload the page to try again.","Tu progreso no ha podido llegar a tu cuenta ahora mismo, así que de momento se guarda en este navegador. Vuelve a cargar la página para intentarlo de nuevo.")}</p>` : ""}
      <label class="small"><input type="checkbox" id="auth-clear"> ${tr("When I sign out, also remove my progress from this browser (choose this on a shared computer). It stays in your account.","Al cerrar sesión, borrar también mi progreso de este navegador (elígelo en un ordenador compartido). Se queda en tu cuenta.")}</label>
      <div class="row"><button class="btn" id="auth-out">${tr("Sign out","Cerrar sesión")}</button><button class="btn quiet" id="auth-close">${tr("Close","Cerrar")}</button></div>
      <div class="stack small" style="gap:8px;border-top:1px solid var(--line);padding-top:14px">
        <b>${tr("Delete my account","Borrar mi cuenta")}</b>
        <span class="muted">${tr("This deletes your Market Lab account and the progress saved in it. Your Google account itself isn't touched. Google asks you to confirm it's you first. The progress in this browser stays, so you can keep going without an account.","Esto borra tu cuenta de Market Lab y el progreso guardado en ella. Tu cuenta de Google no se toca. Antes, Google te pide que confirmes que eres tú. El progreso de este navegador se queda, así que puedes seguir sin cuenta.")}</span>
        <button class="btn quiet" id="auth-delete" style="justify-self:start">${tr("Delete my account","Borrar mi cuenta")}</button>
        <div id="auth-confirm" hidden class="confirm"><span>${tr("Are you sure? This can't be undone.","¿Seguro? No se puede deshacer.")}</span><div class="row"><button class="btn" id="auth-delete-yes">${tr("Yes, delete it","Sí, borrarla")}</button><button class="btn quiet" id="auth-delete-no">${tr("Keep it","Conservarla")}</button></div></div>
      </div>` : `
      <h2>${tr("Sign in with Google","Inicia sesión con Google")}</h2>
      <p>${tr("Signing in saves your progress online with your Google account, so it follows you to any phone, tablet or computer. You don't have to: Market Lab works the same without an account.","Al iniciar sesión, tu progreso se guarda en internet con tu cuenta de Google, así que te sigue a cualquier teléfono, tableta u ordenador. No es obligatorio: Market Lab funciona igual sin cuenta.")}</p>
      <ul class="small" style="margin:0;padding-left:1.2em;display:grid;gap:6px">
        <li>${tr("Market Lab keeps your progress, plus the name, email address and profile picture Google shares, so it knows which progress is yours. It never sees your password.","Market Lab guarda tu progreso, más el nombre, el correo y la foto de perfil que comparte Google, para saber qué progreso es tuyo. Nunca ve tu contraseña.")}</li>
        <li>${tr("You need to be at least 13 to sign in, or older in some countries (14 in Spain, 16 in Germany). If you're younger, keep using Market Lab without an account.","Tienes que tener al menos 13 años para iniciar sesión, o más en algunos países (14 en España, 16 en Alemania). Si eres menor, sigue usando Market Lab sin cuenta.")}</li>
        <li>${tr("You can delete your account and progress at any time.","Puedes borrar tu cuenta y tu progreso cuando quieras.")}</li>
      </ul>
      <label class="small"><input type="checkbox" id="auth-age"> ${tr("I'm old enough to sign in","Tengo edad suficiente para iniciar sesión")}</label>
      <div class="row"><button class="btn" id="auth-go" disabled>${tr("Continue with Google","Continuar con Google")}</button><button class="btn quiet" id="auth-close">${tr("Cancel","Cancelar")}</button></div>`;
    d.innerHTML = `<div class="drawer-in" role="dialog" aria-modal="true" aria-label="${tr("Account","Cuenta")}" data-notr>${inner}<p class="small" id="auth-msg" role="status"></p></div>`;
    document.body.appendChild(d);
    const $d = s => d.querySelector(s), msg = t => { $d("#auth-msg").textContent = t; };
    if(u) $d("b[data-name]").textContent = u.displayName || tr("your Google account","tu cuenta de Google");
    const close = ()=>{ d.remove(); document.getElementById("auth-btn")?.focus(); };
    d.addEventListener("click", e=>{ if(e.target===d) close(); });
    d.addEventListener("keydown", e=>{ if(e.key==="Escape") close(); });
    $d("#auth-close").addEventListener("click", close);
    if(!u){
      $d("#auth-age").addEventListener("change", e=>{ $d("#auth-go").disabled = !e.target.checked; });
      $d("#auth-go").addEventListener("click", async ()=>{
        $d("#auth-go").disabled = true; msg(tr("Opening Google…","Abriendo Google…"));
        try{
          const cred = await fb.authM.signInWithPopup(fb.auth, googleProvider(fb));
          // progress in this browser that belongs to a different account stays in that account, not this one
          const prev = lsGet(ACCOUNT_KEY);
          if(prev && prev !== cred.user.uid) lsSet("marketlab", null);
          lsSet(ACCOUNT_KEY, cred.user.uid);
          location.reload();
        }catch(e){ msg(authError(e && e.code || "")); $d("#auth-go").disabled = false; }
      });
      $d("#auth-age").focus();
    } else {
      $d("#auth-out").addEventListener("click", async ()=>{
        const clear = $d("#auth-clear").checked;
        $d("#auth-out").disabled = true; msg(tr("Saving your progress…","Guardando tu progreso…"));
        const saved = await withTimeout(P && P.saveNow(), 8000);
        if(clear && !saved){
          msg(tr("Couldn't save your latest progress to your account, so it hasn't been removed from this browser. Check your connection and try again, or untick the box to sign out and keep it here.","No se pudo guardar tu último progreso en tu cuenta, así que no se ha borrado de este navegador. Revisa tu conexión y vuelve a intentarlo, o desmarca la casilla para cerrar sesión y conservarlo aquí."));
          $d("#auth-out").disabled = false; return;
        }
        if(P) P.stop();
        if(clear){ lsSet("marketlab", null); lsSet(ACCOUNT_KEY, null); }
        try{ await fb.authM.signOut(fb.auth); }catch(e){}
        location.reload();
      });
      $d("#auth-delete").addEventListener("click", ()=>{ $d("#auth-confirm").hidden=false; $d("#auth-delete-yes").focus(); });
      $d("#auth-delete-no").addEventListener("click", ()=>{ $d("#auth-confirm").hidden=true; });
      $d("#auth-delete-yes").addEventListener("click", async ()=>{
        const yes = $d("#auth-delete-yes"); yes.disabled = true;
        msg(tr("Google will ask you to confirm it's you…","Google te pedirá que confirmes que eres tú…"));
        try{
          // Google only lets an account be deleted right after a fresh sign-in
          await fb.authM.reauthenticateWithPopup(u, googleProvider(fb));
          msg(tr("Deleting…","Borrando…"));
          if(P) P.stop();
          const gone = await withTimeout(fb.fsM.deleteDoc(progressRef(fb, "data/users/"+u.uid+"/progress")).then(()=>true), 10000);
          if(!gone) throw {code:"network"};
          await fb.authM.deleteUser(u); // this also signs out
          lsSet(ACCOUNT_KEY, null); // the progress left in this browser now belongs to no account
          location.reload();
        }catch(e){ msg(authError(e && e.code || "")); yes.disabled = false; }
      });
      $d("#auth-out").focus();
    }
  }
  function setupAuthButton(){
    if(!SITE.firebase) return;
    // "Sign in with Google" links inside the app
    document.addEventListener("click", e=>{
      if(!e.target.closest || !e.target.closest("[data-signin]")) return;
      e.preventDefault(); loadFirebase().then(fb=>{ if(fb) authDialog(fb); });
    });
    loadFirebase().then(fb=>{
      const btn = document.getElementById("auth-btn");
      if(!fb || !btn) return;
      const u = fb.auth.currentUser, label = u ? ["Account","Cuenta"] : ["Sign in","Iniciar sesión"];
      btn.dataset.en = label[0]; btn.textContent = tr(label[0], label[1]); btn.hidden = false;
      if(u) btn.title = u.displayName || "";
      btn.addEventListener("click", ()=>authDialog(fb));
      window.dispatchEvent(new Event("resize")); // let the top bar re-fit around the new button
    });
  }
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded", setupAuthButton); else setupAuthButton();

  const tts = makeTTS(), sample = makeSample();
  window.claude = { use: async name => name==="db" ? cloudDb() : name==="user" ? cloudUser() : (({tts, downloads, sample})[name] || null) };
})();
