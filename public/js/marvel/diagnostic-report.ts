// Local diagnostic capture. No telemetry or automatic upload.
type Entry = {at:string; kind:string; detail:unknown};
type NativeDiagnostics = {checkpoint:(json:string)=>void; save:(json:string)=>void};
export class DiagnosticReport {
    private static events: Entry[] = [];
    private static errors: Entry[] = [];
    private static comicEvents: Entry[] = [];
    private static world: unknown = null;
    private static ask: unknown = null;
    private static initialized = false;
    private static dialog: HTMLDialogElement | null = null;
    private static native(): NativeDiagnostics|undefined {
        return (window as unknown as {MarvelDiagnostics?:NativeDiagnostics}).MarvelDiagnostics;
    }
    private static bounded(value:unknown, max=12000):unknown {
        try {
            const raw=JSON.stringify(value);
            if (!raw) return null;
            return raw.length<=max ? JSON.parse(raw) : {truncated:true, preview:raw.slice(0,max)};
        } catch { return String(value).slice(0,max); }
    }
    static record(kind:string,detail:unknown=null) {
        this.events.push({at:new Date().toISOString(),kind,detail:this.bounded(detail,1500)});
        if(this.events.length>200) this.events.shift();
    }
    static recordComic(detail:unknown) {
        this.comicEvents.push({at:new Date().toISOString(),kind:'comic-hit',detail:this.bounded(detail,1500)});
        if(this.comicEvents.length>60)this.comicEvents.shift();
        this.record('comic-hit',detail);
    }
    static error(kind:string,detail:unknown) {
        this.errors.push({at:new Date().toISOString(),kind,detail:this.bounded(detail,4000)});
        if(this.errors.length>50) this.errors.shift();
        this.record(kind,detail);
    }
    static recordWorld(world:unknown) {
        this.world=this.bounded(world,450000);
        this.ask=null;
        const w=world as {phase?:string;render_id?:number;round_id?:number;event_name?:string;recent_damage?:unknown};
        this.record('world',{phase:w.phase,render:w.render_id,round:w.round_id,event:w.event_name,
            damageStream:Array.isArray(w.recent_damage)?w.recent_damage.length:null});
    }
    static recordAsk(ask:unknown) {
        this.ask=this.bounded(ask,160000);
        this.record('ask');
    }
    static init() {
        if(this.initialized) return;
        this.initialized=true;
        window.addEventListener('error',e=>this.error('js-error',{message:e.message,stack:e.error?.stack,source:e.filename?.split('?')[0],line:e.lineno}));
        window.addEventListener('unhandledrejection',e=>this.error('unhandled-rejection',e.reason instanceof Error?e.reason.stack:e.reason));
        for(const key of ['warn','error'] as const) {
            const original=console[key].bind(console);
            console[key]=(...args:unknown[])=>{
                this.error('console-'+key,args.map(a=>a instanceof Error?a.stack:a instanceof Event?{type:a.type}:typeof a==='object'?this.bounded(a,1200):a));
                original(...args);
            };
        }
        for(const type of ['pointerdown','pointerup','pointercancel','lostpointercapture','click']) {
            document.addEventListener(type,e=>{
                const target=e.target instanceof Element?e.target:null;
                const p=e as PointerEvent;
                const card=target?.closest<HTMLElement>('.card[data-id]');
                const button=target?.closest<HTMLElement>('button,[role=button]');
                this.record(type,{x:Math.round(p.clientX||0),y:Math.round(p.clientY||0),pointer:p.pointerType,
                    card:card?.dataset.id,target:button?.id||target?.id||target?.tagName,
                    button:button?.textContent?.trim().slice(0,100),
                    modal:target?.closest('dialog')?.id,step:document.body.dataset.selectionStep});
            },true);
        }
        document.addEventListener('mobile-prompt-reset',()=>this.record('prompt-reset'));
        document.addEventListener('visibilitychange',()=>this.record('visibility',document.visibilityState));
        new MutationObserver(records=>{
            for(const r of records) {
                const e=r.target as HTMLElement;
                if(e instanceof HTMLDialogElement) this.record('dialog',{id:e.id,open:e.open});
                else if(e===document.body) this.record('ui-step',{step:e.dataset.selectionStep,focus:e.dataset.focusPlayer});
            }
        }).observe(document.body,{subtree:true,attributes:true,attributeFilter:['open','data-selection-step','data-focus-player']});
        // In-memory native checkpoint is available if the renderer stops responding.
        if(this.native()) window.setInterval(()=>{try{this.native()?.checkpoint(JSON.stringify(this.snapshot()));}catch{}},3000);
    }
    static snapshot(note='') {
        const win=window as any, g=win.Game, e=win.Effect, w=g?.world_descriptor;
        const target=(x:Element|null)=>x instanceof HTMLElement?{id:x.id,hidden:x.hidden,disabled:(x as HTMLButtonElement).disabled,classes:x.className}:null;
        const selection=e?.select_effect_obj;
        return {schema:1,created_at:new Date().toISOString(),note:note.slice(0,2000),
            environment:{user_agent:navigator.userAgent,viewport:[innerWidth,innerHeight],pixel_ratio:devicePixelRatio,page:location.pathname},
            state:{phase:w?.phase,round:w?.round_id,render:w?.render_id,step:g?.current_step_id,
                asking:g?.asking_players,paused:g?.is_pause,lost_connection:g?.is_lost_connect,game_over:g?.game_over,
                selection_step:document.body.dataset.selectionStep,focus_player:document.body.dataset.focusPlayer,
                selected_effect:this.bounded(selection,24000),
                options:this.bounded(e?.response_json_ask?.options,100000),
                dialogs:Array.from(document.querySelectorAll('dialog[open]')).map(x=>x.id),
                buttons:['btn-ok','btn-end','right-side-bar-handle','option-buttons','touch-drop-zone','touch-drag-ghost'].map(id=>target(document.getElementById(id)))},
            history:(document.getElementById('history-text')?.innerText||document.getElementById('history-text')?.textContent||'').slice(-100000),
            last_world:this.world,last_ask:this.ask,events:[...this.events],errors:[...this.errors],comic_events:[...this.comicEvents]};
    }
    static async collect(note='',includeReplay=true) {
        const report:Record<string,unknown>=this.snapshot(note);
        if(includeReplay) {
            const abort=new AbortController(), timer=window.setTimeout(()=>abort.abort(),3500);
            try {
                const response=await fetch('/save_replay_data',{signal:abort.signal});
                if(!response.ok) throw new Error('HTTP '+response.status);
                const raw=await response.json();
                report.replay=this.bounded(typeof raw==='string'?JSON.parse(raw):raw,700000);
            } catch(e) {report.replay_error=String(e);}
            finally {clearTimeout(timer);}
        } else report.replay_omitted=true;
        return report;
    }
    static button() {
        const button=document.createElement('button');
        button.id='mobile-export-diagnostics';button.type='button';button.className='button';
        button.textContent='버그 신고용 로그 내보내기';button.onclick=()=>this.open();
        return button;
    }
    static open() {
        if(this.dialog?.open) return;
        if(!this.dialog) {
            const d=document.createElement('dialog');d.id='mobile-diagnostic-dialog';
            d.setAttribute('aria-label','버그 신고용 진단 파일');
            d.style.cssText='width:min(520px,90vw);max-height:85dvh;box-sizing:border-box;background:#172a23;color:#eef6f1;border:1px solid #83b79a;border-radius:12px;padding:12px;font:14px system-ui;overflow:auto';
            const title=document.createElement('h2');title.textContent='버그 신고용 진단 파일';
            const info=document.createElement('p');info.textContent='최근 200개 입력·UI 이벤트, 오류, 현재 게임 상태와 진행 기록을 저장합니다. 덱·선택 이력이 포함될 수 있으며 자동 전송하지 않습니다.';
            const note=document.createElement('textarea');note.placeholder='발생한 문제 (선택)';note.maxLength=2000;note.style.cssText='width:100%;height:64px;box-sizing:border-box';
            const label=document.createElement('label'), replay=document.createElement('input');replay.type='checkbox';replay.checked=true;label.append(replay,' 리플레이 포함');
            const status=document.createElement('p');status.setAttribute('role','status');
            const save=document.createElement('button');save.type='button';save.textContent='JSON 파일 내보내기';
            const close=document.createElement('button');close.type='button';close.textContent='닫기';close.onclick=()=>d.close();
            save.onclick=async()=>{
                save.disabled=true;status.textContent='진단 정보 수집 중…';
                try {
                    const report=await this.collect(note.value,replay.checked);
                    const json=JSON.stringify(report,null,2);
                    const native=this.native();
                    if(native){native.save(json);status.textContent='안드로이드 저장 위치를 선택하세요.';}
                    else {
                        const url=URL.createObjectURL(new Blob([json],{type:'application/json'}));
                        const a=document.createElement('a');a.href=url;a.download='marvel-bug-report-'+new Date().toISOString().replace(/[:.]/g,'-')+'.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
                        status.textContent='파일 저장 요청 완료';
                    }
                } catch(e) {status.textContent='내보내기 실패: '+String(e);}
                finally {save.disabled=false;}
            };
            for(const b of [save,close]) b.style.cssText='min-height:36px;margin:4px;padding:6px 10px;background:#30493e;color:white;border:1px solid #83b79a;border-radius:6px';
            d.append(title,info,note,label,status,save,close);document.body.append(d);this.dialog=d;
        }
        this.dialog.showModal();
    }
}
