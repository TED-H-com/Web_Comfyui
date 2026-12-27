/* Same-origin local editing only. Each write names the reviewed project revision. */
class LocalEditStudio extends HTMLElement {
  connectedCallback() {
    this.className = "local-edit";
    this.setAttribute("data-i18n-ignore", "");
    this.onLanguage = () => this.draw();
    window.addEventListener("webcomfy:language", this.onLanguage);
    this.run(() => this.load());
  }
  disconnectedCallback() {
    this.epoch++;
    clearTimeout(this.timer);
    window.removeEventListener("webcomfy:language", this.onLanguage);
  }
  t(zh, en) { return document.documentElement.lang === "en" ? en : zh; }
  async call(path, data) {
    const options = data instanceof File ? {method:"POST", body:data, headers:{
      "Content-Type":"application/octet-stream", "X-Castle-Filename":encodeURIComponent(data.name),
    }} : data === undefined ? {} : {method:"POST", body:JSON.stringify(data)};
    return api("/api/production-studio" + path, options);
  }
  async run(action) {
    if (this.busy) return;
    const epoch = this.epoch = (this.epoch || 0) + 1;
    this.busy = true;
    clearTimeout(this.timer);
    this.inert = true;
    this.setAttribute("aria-busy","true");
    try {
      await action();
      if (this.isConnected && this.epoch === epoch) this.draw();
    } catch (error) {
      if (!this.isConnected || epoch !== this.epoch) return;
      this.querySelector(".edit-error")?.remove();
      this.prepend(h("div", {class:"edit-error", role:"alert"}, [error.message,
        this.button(this.t("重新載入","Reload"), () => this.load(this.project?.id))]));
      this.poll();
    } finally {
      this.busy = false;
      this.inert = false;
      this.removeAttribute("aria-busy");
    }
  }
  async load(id) {
    const catalog = await this.call("");
    id ||= catalog.projects[0]?.id;
    const [project, jobs] = id ? await Promise.all(["","/jobs"].map(async suffix =>
      (await this.call("/projects/"+id+suffix)).value)) : [null,[]];
    this.catalog = catalog;
    this.jobs = jobs;
    if (id !== this.project?.id) this.speech = this.plan = this.captionText = null;
    if (id !== this.project?.id || project?.revision !== this.project?.revision) this.trims = new Map();
    this.project = project;
  }
  async change(path, data) {
    const {id,revision} = this.project;
    const result = await this.call("/projects/"+id+"/"+path, {...data, revision});
    this.plan = null;
    await this.load(id);
    return result.value;
  }
  button(text, action, disabled=false, primary=false) {
    return h("button",{type:"button",class:primary?"primary":"ghost small",text,disabled,
      onclick:() => this.run(action)});
  }
  poll() {
    clearTimeout(this.timer);
    const active = job => job && ["running","queued"].includes(job.state);
    if (!active(this.speech) && !this.jobs?.some(active)) return;
    this.timer = setTimeout(() => {
      // A background refresh must not take focus from a field or interrupt playback.
      if (this.querySelector("input:focus,textarea:focus,select:focus") ||
          [...this.querySelectorAll("audio,video")].some(media => !media.paused)) {
        this.poll();
        return;
      }
      this.run(async () => {
      if (active(this.speech)) this.speech = (await this.call("/speech/"+this.speech.id)).value;
      if (this.project) this.jobs = (await this.call("/projects/"+this.project.id+"/jobs")).value;
      });
    }, 1600);
  }
  draw() {
    if (!this.catalog) return;
    const t = this.t.bind(this), button = this.button.bind(this);
    const {projects, assets, capabilities} = this.catalog;
    const p = this.project, doc = p?.document;
    const row = (...items) => h("div",{class:"edit-row"},items);
    const panel = (text,...items) => h("section",{},[h("h3",{text}), ...items]);
    const option = (text,value,selected) => h("option",{text,value,selected});
    const select = h("select",{"aria-label":t("作品","Project"),onchange:e => {
      const id = e.target.value;
      this.run(() => this.load(id));
    }}, projects.map(v => option(v.title,v.id,v.id === p?.id)));
    const title = h("input",{placeholder:t("新作品名稱","New project title"),maxlength:"160","aria-label":t("作品名稱","Project title")});
    title.value = this.draftTitle || "";
    title.oninput = () => { this.draftTitle = title.value; };
    const create = button(t("建立作品","Create project"),async () => {
      const name = title.value.trim();
      if (!name) throw Error(t("請輸入作品名稱","Enter a project title"));
      const created = await this.call("/projects",{title:name});
      this.draftTitle = "";
      await this.load(created.value.id);
    },false,true);
    const file = h("input",{type:"file",accept:"image/*,video/*,audio/*","aria-label":t("匯入素材","Import media"),
      onchange:() => {
        const media = file.files[0];
        if (media) this.run(async () => { await this.call("/assets",media); await this.load(p?.id); });
      }});
    const command = item => this.change("commands",{commands:[item]});
    const save = patch => this.change("save",{document:{...doc,...patch}});
    const pool = panel(t("本機素材","Local media"),file);
    for (const a of assets) {
      const src = "/api/production-studio/assets/"+a.id+"/file";
      const preview = a.kind === "image" ? h("img",{src,alt:a.name,loading:"lazy"}) :
        h(a.kind === "video"?"video":"audio",{src,controls:true,preload:"none"});
      const card = h("article",{},[preview,h("strong",{text:a.name})]);
      if (a.kind !== "audio") card.append(button(t("加入時間軸","Add to timeline"),() => command({op:"add",asset_id:a.id}),!p));
      if (a.has_audio) {
        card.append(button(t("設為配樂","Use as soundtrack"),() => save({soundtrack:{asset_id:a.id,offset:0,gain_db:-10,duck:true}}),!p));
        for (const engine of capabilities.speech.engines.filter(v => v.available)) {
          card.append(button(t("轉錄","Transcribe")+" · "+engine.label, async () => {
            this.speech = (await this.call("/assets/"+a.id+"/speech",{engine:engine.id})).value;
          },["running","queued"].includes(this.speech?.state)));
        }
        if (!capabilities.speech.available) card.append(h("small",{text:t("請先設定離線辨識引擎","Configure an offline transcription engine first")}));
      }
      pool.append(card);
    }
    const timeline = panel(t("分鏡與選片","Timeline & review"));
    if (!p || !doc.clips.length) timeline.append(h("p",{text:p?t("從素材加入圖片或影片。","Add an image or video from your media."):t("先建立作品，再加入素材。","Create a project to begin.")}));
    if (this.speech) {
      const job = this.speech;
      timeline.append(h("p",{role:"status",class:"edit-transcript",text:job.result?.heard || job.result?.error || job.state}));
    }
    doc?.clips.forEach((clip,index) => {
      const op = (action,values={}) => command({op:action,clip_id:clip.id,...values});
      const time = (key,label) => {
        const field = clip.id + "/" + key;
        return h("input",{type:"number",step:".01",min:0,value:this.trims.get(field) ?? clip[key],
          "aria-label":label,oninput:e => this.trims.set(field,e.target.value)});
      };
      const start=time("in",t("開始秒數","In point")),end=time("out",t("結束秒數","Out point"));
      const card = h("article",{},[
        h("strong",{text:(index+1)+" · "+clip.label}),
        row(button("↑",()=>op("move",{index:index-1}),index===0),button("↓",()=>op("move",{index:index+1}),index===doc.clips.length-1),
          button(t("移除","Remove"),()=>op("remove"))),
        row(start,"–",end,button(t("裁切","Trim"),()=>this.change("commands",{commands:[
          {op:"trim",clip_id:clip.id,in:Number(start.value),out:Number(end.value)},
          {op:"review",clip_id:clip.id,review:"pending"}]}))),
        button(clip.review==="keep"?t("✓ 已採用","✓ Kept"):t("採用此鏡","Keep shot"),
          ()=>op("review",{review:clip.review==="keep"?"pending":"keep"}),false,clip.review!=="keep"),
      ]);
      if (this.speech?.asset === clip.asset_id && this.speech.result?.words?.length) {
        card.append(button(t("預覽逐字字幕","Preview timed captions"),async () => {
          this.plan = (await this.call("/projects/"+p.id+"/speech-preview",{clip_id:clip.id,revision:p.revision,analysis_id:this.speech.id})).value;
        }));
      }
      timeline.append(card);
    });
    if (this.plan) timeline.append(h("p",{text:this.plan.document.source_captions.map(c=>c.text).join(" ")}),
      button(t("套用字幕","Apply captions"),async () => {
        await this.call("/projects/"+p.id+"/apply",{plan_id:this.plan.plan_id});
        this.plan = null;
        await this.load(p.id);
      }));
    const delivery = panel(t("字幕與輸出","Captions & export"));
    if (p) {
      const input=h("textarea",{placeholder:"SRT / VTT",rows:4,"aria-label":"SRT / VTT",oninput:e=>{this.captionText=e.target.value;}});
      input.value=this.captionText || "";
      const format=h("select",{"aria-label":t("輸出比例","Aspect ratio"),onchange:e=>{
        const value=e.target.value;
        this.run(()=>save({formats:[value]}));
      }},Object.entries(capabilities.render ? this.catalog.formats : {}).map(([id,size])=>option(size.join(" × "),id,doc.formats[0]===id)));
      if (doc.soundtrack) delivery.append(row(assets.find(a=>a.id===doc.soundtrack.asset_id)?.name,
        button(t("移除配樂","Clear soundtrack"),()=>save({soundtrack:null}))));
      delivery.append(input,row(button(t("匯入字幕","Import captions"),async () => {
        const captions=(await this.call("/subtitles",{text:input.value})).value;
        await save({captions});
        this.captionText="";
      }),h("small",{text:String(doc.captions.length+doc.source_captions.length)+t(" 段字幕"," cues")})),
        row(format,button(t("輸出 MP4","Export MP4"),()=>this.change("render",{}),
          !capabilities.render || !doc.clips.length || doc.clips.some(c=>c.review!=="keep"),true)));
      if (!capabilities.render || doc.clips.some(c=>c.review!=="keep")) delivery.append(h("p",{
        text:capabilities.render?t("請先逐鏡確認採用。","Review each shot before exporting."):t("需要 FFmpeg 和 ffprobe。","Install FFmpeg and ffprobe.")}));
      for (const job of this.jobs) {
        const card=h("article",{},[h("strong",{text:"v"+job.revision+" · "+(job.result?.error || job.state)})]);
        for (const out of job.result?.outputs || []) {
          card.append(h("video",{controls:true,src:out.url,preload:"metadata"}),
            row(...[[out.url,"MP4"],[out.subtitles_url,"SRT"],[job.result.receipt_url,"JSON"]].map(([url,name])=>h("a",{href:url,download:"",text:name}))));
        }
        if (["failed","interrupted","cancelled"].includes(job.state)) card.append(button(t("重試","Retry"),async ()=>{
          await this.call("/jobs/"+job.id+"/retry",{}); await this.load(p.id);
        }));
        delivery.append(card);
      }
    }
    this.replaceChildren(h("h2",{text:t("剪輯與成片","Edit & export")}),
      row(projects.length ? select : null,p ? "v"+p.revision : null,title,create),
      h("div",{class:"edit-columns"},[pool,timeline,delivery]));
    this.poll();
  }
}
customElements.define("local-edit-studio",LocalEditStudio);
