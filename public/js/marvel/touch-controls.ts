import { koCard, koCardSource } from './ko-cards.js';
import { koStatusCard, koGeneratedCard } from './ko-status.js';
import { koTraitLabel } from './ko-traits.js';
import { MobileCardFocus } from './mobile-card-focus.js';
import { DiagnosticReport } from './diagnostic-report.js';
import { showComicHit } from './mobile-comic-hit.js';
import { Cards } from './cards.js';
import { Game } from './game.js';
import { ClassName } from './class_name.js';
import { Effect } from './effect.js';
import { SelectStep } from './select.js';
import { cardAbilityStatuses, renderAbilityInspector, printedConditions } from './mobile-ability-inspector.js';
import { CardImages } from '../module/card_images.js';
import { HoverCard } from './hover.js';
import { HistoryLog } from './history.js';
import { relatedRules, renderRelatedRules, createRuleDictionary } from './ko-rule-help.js';

type Gesture = {
    id: number; card: HTMLElement; x: number; y: number;
    timer: number; dragging: boolean; held: boolean;
};

// Touch is an input adapter, not a second game engine.
// A drop selects an existing action/target, never changes card ownership or zone.
export class TouchControls {
    static isTouchDevice() {
        return navigator.maxTouchPoints > 0 || matchMedia('(pointer: coarse)').matches;
    }

    static init() {
        MobileCardFocus.init();
        const style = document.createElement('style');
        style.textContent = `
            #scene .card { touch-action: none; -webkit-user-select: none; user-select: none; -webkit-touch-callout: none; }
            /* Mobile identity HUD is sufficient; don't cover the card with desktop hover details. */
            body.mobile-layout #scene .card.type-hero .info .hover-only,
            body.mobile-layout #scene .card.type-alter-ego .info .hover-only { display: none !important; }
            #touch-preview { background: #172a23; color: white; border: 1px solid #83b79a; border-radius: 12px;
                position: fixed; inset: 0; margin: auto; box-sizing: border-box; width: fit-content;
                height: fit-content; max-width: 90vw; max-height: 90dvh; padding: 10px; overflow: auto; }
            #touch-preview, #touch-preview * { -webkit-user-select: none; user-select: none; -webkit-touch-callout: none; }
            #touch-preview::backdrop { background: #000b; }
            #touch-preview img { display: block; height: min(74vh, 600px); max-width: 78vw; object-fit: contain; margin: auto; }
            #touch-preview .touch-card-body { display:flex; gap:16px; align-items:center; }
            #touch-preview .touch-card-body img { max-width:42vw; height:min(65dvh,500px); flex:0 0 auto; }
            #touch-preview .touch-card-text { width:min(42vw,450px); min-width:0; max-height:65dvh; overflow:auto; font:15px/1.5 system-ui,sans-serif; white-space:pre-wrap; overflow-wrap:anywhere; }
            #touch-preview .touch-card-title { display:block; font-size:19px; margin-bottom:8px; }
            #touch-preview .touch-card-source { display:block; color:#b9d4c3; font-size:11px; margin-top:10px; }
            #touch-preview .touch-buttons { display: flex; gap: 8px; justify-content: center; margin-top: 6px; }
            #touch-preview button, #touch-pile .touch-pile-close { min-height: 44px; padding: 5px 16px;
                font: 700 15px/1.25 system-ui,sans-serif; color: #f1f6f3; background: #30493e;
                border: 1px solid #83b79a; border-radius: 7px; }
            #touch-preview button[hidden] { display: none !important; }
            #touch-preview .rule-help {white-space:normal;margin-top:12px;padding-top:8px;border-top:1px solid #527b63;font:13px/1.4 system-ui}
            #touch-preview .rule-help-chips {display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}
            #touch-preview .rule-help-chips button {min-height:32px;font-size:12px;padding:4px 8px}
            #touch-preview .rule-help-chips button[aria-expanded=true] {background:#426c50;border-color:#a5e5c6}
            #touch-preview .rule-help-detail {margin-top:6px;padding:8px;background:#243e31;border-radius:6px}
            #mobile-rule-dictionary {position:fixed;inset:0;margin:auto;box-sizing:border-box;width:min(620px,90vw);max-height:85dvh;padding:12px;background:#172a23;color:#e8f1eb;border:1px solid #83b79a;border-radius:12px;font:14px/1.4 system-ui;overflow:hidden}
            #mobile-rule-dictionary[open] {display:flex;flex-direction:column;gap:8px}
            #mobile-rule-dictionary::backdrop {background:#0009}
            #mobile-rule-dictionary header {display:flex;align-items:center;justify-content:space-between;gap:10px}
            #mobile-rule-dictionary h2 {font:750 18px system-ui;margin:0}
            #mobile-rule-dictionary button,#mobile-settings-rule-help {min-height:36px;padding:5px 10px;background:#30493e;color:#e8f1eb;border:1px solid #83b79a;border-radius:6px;font:700 13px system-ui}
            #mobile-rule-dictionary input {width:100%;box-sizing:border-box;background:#10251e;color:white;border:1px solid #83b79a;border-radius:6px;padding:8px;font:16px system-ui}
            #mobile-rule-dictionary .rule-dictionary-list {overflow:auto;min-height:0}
            #mobile-rule-dictionary details {border-bottom:1px solid #527b63;padding:8px 4px}
            #mobile-rule-dictionary summary {cursor:pointer;font-weight:700}
            #mobile-rule-dictionary p {margin:7px 0 3px;color:#d3e8da}

            #touch-pile { position:fixed; inset:0; margin:auto; box-sizing:border-box; width:min(80vw,760px);
                height:fit-content; max-height:85dvh; padding:10px; overflow:hidden; background:#172a23;
                color:#f1f6f3; border:1px solid #83b79a; border-radius:12px; font:14px/1.3 system-ui,sans-serif; }
            #touch-pile[open] { display:flex; flex-direction:column; gap:6px; }
            #touch-pile::backdrop { background:#0008; }
            #touch-pile .touch-pile-header { display:flex; flex:0 0 auto; align-items:center; justify-content:space-between;
                gap:8px; padding:0 2px 6px; border-bottom:1px solid #527b63; }
            #touch-pile .touch-pile-title { margin:0; padding:0; color:inherit; font:750 18px/1.3 system-ui,sans-serif; }
            #touch-pile .touch-pile-close { flex:none; min-height:36px; padding:4px 10px; font-size:13px; }
            #touch-pile .touch-pile-list { display:flex; gap:10px; min-height:0; overflow-x:auto; overflow-y:hidden;
                touch-action:pan-x; padding:6px 2px; }
            #touch-pile .touch-pile-list > button { flex:0 0 auto; background:transparent; border:0; padding:2px;
                cursor:pointer; touch-action:pan-x; }
            #touch-pile .touch-pile-list img { height:min(48dvh,230px); width:auto; display:block; }
            #touch-drag-ghost { position: fixed; pointer-events: none; z-index: 2147483646; width: 86px; height: 120px;
                background: #263e33 center / contain no-repeat; border: 2px solid #a5e5c6; border-radius: 6px; opacity: .86;
                transform: translate(-50%, -70%); }
            #touch-drop-zone { position: fixed; z-index: 2147483645; top: 8px; left: 50%; transform: translateX(-50%);
                background: #263e33; border: 2px dashed #a5e5c6; border-radius: 10px; color: white;
                padding: 14px 24px; font: bold 16px Arial; }
        `;
        document.head.append(style);
        const dialog = document.createElement('dialog');
        dialog.id = 'touch-preview';
        dialog.setAttribute('aria-label', '카드 미리보기');
        // A card long press can continue over the newly opened dialog in WebView.
        dialog.addEventListener('contextmenu', e => e.preventDefault());
        dialog.addEventListener('selectstart', e => e.preventDefault());
        const img = document.createElement('img');
        img.alt = '카드 미리보기';
        const controls = document.createElement('div');
        controls.className = 'touch-buttons';
        const flip = document.createElement('button');
        flip.type = 'button'; flip.textContent = '뒤집기';
        const close = document.createElement('button');
        close.type = 'button'; close.textContent = '닫기';
        controls.append(flip, close);
        const body = document.createElement('div');
        body.className = 'touch-card-body';
        const description = document.createElement('div');
        description.className = 'touch-card-text';
        const name = document.createElement('strong');
        name.className = 'touch-card-title';
        const text = document.createElement('div');
        const source = document.createElement('small');
        source.className = 'touch-card-source';
        const live = document.createElement('div');live.className='touch-live-info';
        live.style.cssText='white-space:pre-wrap;color:#b7dfc7;margin:8px 0;font-size:13px';
        const rules=document.createElement('section');rules.className='rule-help';rules.hidden=true;
        const dictionary=createRuleDictionary();
        const abilityInspector=document.createElement('section');
        abilityInspector.className='mobile-ability-inspector';abilityInspector.hidden=true;
        description.append(name,live,abilityInspector,text,rules,source);
        body.append(img,description);
        dialog.append(body, controls);
        document.body.append(dialog);
        let previewFront = '', previewBack = '', showingBack = false;
        let previewId = '', previewName = '', previewType = '';
        let previewObjectId = -1;
        function refreshAbilityInspector() {
            const step=SelectStep.getStep();
            const current=Cards.getCard(previewObjectId);
            const options=Effect.response_json_ask?.options;
            const show=document.body.classList.contains('mobile-layout') && !showingBack &&
                !!current?.isVisible() && current.card_id===previewId && !previewGenerated &&
                previewType!=='StatusCard' && !!options?.length && ['card','effect'].includes(step);
            const statuses=show?cardAbilityStatuses(options,previewObjectId,step):[];
            let hints:ReturnType<typeof printedConditions>=[];
            // Only show fallback conditions for visible player-owned cards with
            // no engine option; never use the other player's identity in co-op.
            if(show && !statuses.length && current && current.control_player>=0 &&
                (current.is_in_hand || current.is_in_play) && !current.is_dealt_card){
                const identities=Game.world_descriptor?.players[current.control_player]?.area_hero.filter(
                    c=>c.is_face_up&&c.is_in_play&&(c.card_type==='Hero'||c.card_type==='AlterEgo'))||[];
                const type=identities.length===1?identities[0].card_type:'';
                const form=type==='Hero'||type==='AlterEgo'?type:'';
                const original=Cards.getOriginalText(previewId);
                hints=printedConditions(original,form,Effect.response_json_ask?.ability_type||'');
                if(!hints.length)hints=printedConditions(Cards.getText(previewId),form,Effect.response_json_ask?.ability_type||'');
            }
            renderAbilityInspector(abilityInspector,statuses,show,hints);
        }
        document.addEventListener('mobile-prompt-reset',()=>{if(dialog.open)renderAbilityInspector(abilityInspector,[],false);});
        // Refresh after prompt/step changes without adding a second modal or
        // changing input handlers. Existing previews are read-only.
        new MutationObserver(()=>{if(dialog.open)refreshAbilityInspector();}).observe(document.body,{attributes:true,attributeFilter:['data-selection-step']});
        let liveDescription = '';
        let previewInfo:Record<string,number>={};
        let previewGenerated: ReturnType<typeof koGeneratedCard>;
        function updateDescription() {
            const id = showingBack ? previewBack : previewId;
            live.textContent=showingBack?'':liveDescription;
            // Never infer or reveal a hidden card's name from its object ID.
            const status = showingBack ? undefined : koStatusCard(previewType, previewName);
            const generated = showingBack ? undefined : previewGenerated;
            const translated = status ?? generated ?? koCard(id);
            name.textContent = translated?.name ?? (showingBack ? '뒷면' : previewName);
            refreshAbilityInspector();
            const raw = translated?.text ?? (showingBack ? '' : Cards.getText(id));
            const plain = raw.replace(/<hr\s*\/?\s*>/gi,'\n────\n').replace(/<br\s*\/?\s*>/gi,'\n').replace(/<[^>]*>/g,'');
            text.textContent = plain || (translated ? '추가 능력 설명 없음' : '표시할 설명 없음');
            renderRelatedRules(rules,showingBack?[]:relatedRules(Cards.getText(id)||'',plain,previewInfo));
            description.scrollTop=0;
            source.textContent = generated ? '시나리오 특수 카드 · 규칙 안내' : status ? '부가 상태 카드 · 정발판 규칙서 대조 완료' : translated?.text !== undefined ? (koCardSource(id) === 'verified' ? '정발판 효과 대조 완료 · 자원 기호는 문자로 표시' : koCardSource(id) === 'imported' ? '추가 한글팩 · 정발판 실물 대조 권장' : koCardSource(id) === 'community' ? 'MarvelCDB 한국어 데이터 · 실물 대조 권장' : koCardSource(id) === 'reprint' ? '재수록 카드 · 원본 번역 적용' : '한국어 번역 초안 · 원본 카드와 대조 권장') : '원문 / 미번역';
        }
        close.onclick = () => dialog.close();
        dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
        dialog.addEventListener('close', () => CardImages.setImage(img, ''));
        flip.onclick = () => {
            showingBack = !showingBack;
            CardImages.setImage(img, showingBack ? previewBack : previewFront);
            updateDescription();
        };
        function preview(card: HTMLElement) {
            const data = Cards.getCard(Number(card.dataset.id));
            if (!data || !data.isVisible() || !data.pic_id) return;
            const labels:Record<string,string>={health:'체력',k_health:'체력',attack:'공격',scheme:'음모',thwart:'저지',defense:'방어',recover:'회복',hand_size:'손 크기',stunned:'기절',confused:'혼란',tough:'강인함',retaliate:'반격'};
            liveDescription=data.is_in_play?Object.entries(data.info).filter(([k,v])=>labels[k]&&Number.isFinite(v)&&(!['stunned','confused','tough','retaliate'].includes(k)||v>0)).map(([k,v])=>labels[k]+' '+v).join(' · '):'';
            if(data.is_in_play){const traits=Object.keys(data.traits).map(koTraitLabel).join(' · ');if(traits)liveDescription+='\n특성: '+traits;}
            previewInfo=data.is_in_play?data.info:{};
            previewObjectId = Number(card.dataset.id);
            previewId = data.card_id;
            previewName = data.name;
            previewType = data.card_type;
            previewGenerated = koGeneratedCard(data.card_type, data.card_id, data.name, data.is_in_play);
            previewFront = previewGenerated ? (data.down_card_id || data.pic_id) : data.pic_id;
            previewBack = data.down_card_id;
            showingBack = false;
            flip.hidden = !!previewGenerated || previewType === 'StatusCard' || !previewBack || previewBack === previewFront;
            flip.disabled = flip.hidden;
            window.getSelection()?.removeAllRanges();
            if (!dialog.open) dialog.showModal();
            CardImages.setImage(img, previewFront);
            updateDescription();
        }

        const pile = document.createElement('dialog');
        pile.id = 'touch-pile';
        const pileHeader = document.createElement('header');
        pileHeader.className = 'touch-pile-header';
        const pileTitle = document.createElement('h3');
        pileTitle.id = 'touch-pile-title';
        pileTitle.className = 'touch-pile-title';
        pile.setAttribute('aria-labelledby', pileTitle.id);
        const pileList = document.createElement('div');
        pileList.className = 'touch-pile-list';
        const pileClose = document.createElement('button');
        pileClose.type = 'button';
        pileClose.className = 'touch-pile-close';
        pileClose.textContent = '닫기 ×';
        pileClose.onclick = () => pile.close();
        pileHeader.append(pileTitle, pileClose);
        pile.append(pileHeader, pileList);
        document.body.append(pile);
        pile.addEventListener('close', () => {
            pileList.querySelectorAll('img').forEach(image => CardImages.setImage(image, ''));
            pileList.replaceChildren();
        });
        pile.onclick = e => { if (e.target === pile) pile.close(); };
        const pileGroups = [
            {id:'reserve', title:'예비 카드', label:'예비', areas:['area-removed','removed-pool']},
            {id:'nemesis', title:'숙적 카드', label:'숙적', areas:['nemesis-pool']},
            {id:'advanced', title:'다음 빌런·음모 단계', label:'다음 단계', areas:['area-advanced']},
            {id:'victory', title:'승점 카드', label:'승점', areas:['victory-display']},
        ];
        const pileParents = pileGroups.flatMap(g=>g.areas.map(id=>document.getElementById(id)!));
        const activePileCard = '.card:is(.highlight-effect,.forced-action-effect,.highlight-targets,.highlight-pay,.selected,.select-card-pay,.being-searching,.peeking,.activating,.looking-at)';
        const pileIsActive = () => pileParents.some(parent=>parent.querySelector(activePileCard));
        function openPile(ids:string[], title:string) {
            if (dialog.open || settings.open || pile.open || performance.now() < suppressUntil) return;
            const parents = ids.map(id=>document.getElementById(id)!);
            if (parents.some(parent=>parent.querySelector(activePileCard))) return;
            const cards = parents.flatMap(parent=>Array.from(parent.querySelectorAll<HTMLElement>('.card[data-id]')));
            const visible = cards.filter(card=>Cards.getCard(Number(card.dataset.id))?.isVisible());
            parents.forEach(parent=>parent.classList.remove('clicked'));
            HoverCard.set(null);
            pileTitle.textContent = title;
            pileList.replaceChildren();
            for (const card of visible) {
                const data = Cards.getCard(Number(card.dataset.id))!;
                const button = document.createElement('button');
                button.type = 'button';
                const image = document.createElement('img');
                image.alt = koCard(data.card_id)?.name ?? data.name;
                button.append(image);
                CardImages.setImage(image, data.pic_id);
                button.onclick = () => preview(card);
                pileList.append(button);
            }
            if (!visible.length) {
                const empty=document.createElement('p');
                empty.textContent='현재 확인할 수 있는 카드가 없습니다.';
                pileList.append(empty);
            }
            pile.showModal();
        }
        if (document.body.classList.contains('mobile-layout')) {
            const bar=document.createElement('nav');
            bar.id='mobile-pile-bar';
            bar.setAttribute('aria-label','별도 보관 카드');
            const buttons=pileGroups.map(group=>{
                const button=document.createElement('button');
                button.type='button'; button.id='mobile-pile-'+group.id;
                button.hidden=true;
                button.setAttribute('aria-haspopup','dialog');
                button.onclick=()=>openPile(group.areas,group.title);
                bar.append(button);
                return button;
            });
            document.body.append(bar);
            const refresh=()=>{
                const active=pileIsActive();
                document.body.classList.toggle('mobile-piles-collapsed',!active);
                let any=false;
                pileGroups.forEach((group,i)=>{
                    const count=group.areas.reduce((n,id)=>n+(Number(document.getElementById(id)?.dataset.total_cards)||0),0);
                    const button=buttons[i];
                    button.hidden=count===0;
                    const label=group.label+' '+count;
                    if(button.textContent!==label)button.textContent=label;
                    any = any || count>0;
                });
                bar.hidden=active||!any;
            };
            const observer=new MutationObserver(refresh);
            for(const parent of pileParents) observer.observe(parent,{
                childList:true,subtree:true,attributes:true,attributeFilter:['class','data-total_cards','data-id']
            });
            refresh();
        }
        // Retain original pile inspection when the board is temporarily expanded.
        document.addEventListener('click', e => {
            if (!(e.target instanceof Element)) return;
            const parent = e.target.closest<HTMLElement>('#nemesis-pool,#removed-pool,#area-removed,#area-advanced,#victory-display');
            if (!parent || dialog.open || settings.open || pile.open || performance.now() < suppressUntil) return;
            if (parent.querySelector(activePileCard)) return;
            const group=pileGroups.find(g=>g.areas.includes(parent.id));
            if (!group || !Number(parent.dataset.total_cards)) return;
            e.preventDefault(); e.stopImmediatePropagation();
            openPile([parent.id],group.title);
        }, true);
        const ghost = document.createElement('div');
        ghost.id = 'touch-drag-ghost'; ghost.hidden = true;
        const zone = document.createElement('div');
        zone.id = 'touch-drop-zone'; zone.hidden = true; zone.textContent = '여기에 놓아 카드 선택';
        document.body.append(ghost, zone);

        let gesture: Gesture | null = null;
        let suppressCard: HTMLElement | null = null;
        let suppressUntil = 0;
        function suppress(card: HTMLElement) {
            suppressCard = card;
            suppressUntil = performance.now() + 800;
        }
        function cardAt(target: EventTarget | null): HTMLElement | null {
            return target instanceof Element ? target.closest<HTMLElement>('#scene .card[data-id]') : null;
        }
        function selectable(card: HTMLElement) {
            return [ClassName.highlight_effect, ClassName.forced_action_effect, ClassName.highlight_target, ClassName.highlight_pay]
                .some(name => card.classList.contains(name));
        }
        function stop() {
            const g = gesture;
            gesture = null;
            if (g) {
                clearTimeout(g.timer);
                try { if (g.card.hasPointerCapture(g.id)) g.card.releasePointerCapture(g.id); }
                catch { /* The pointer or card may already have been removed. */ }
            }
            ghost.hidden = true; zone.hidden = true;
            CardImages.setBackground(ghost, 'background-image', '');
        }
        document.addEventListener('pointerdown', e => {
            if (e.pointerType !== 'touch' && e.pointerType !== 'pen') return;
            if (!e.isPrimary) { if (gesture) { suppress(gesture.card); stop(); } return; }
            // Recover a lost pointerup from the previous gesture without eating
            // the first deliberate tap on the new prompt.
            if (gesture) {
                console.warn('[mobile touch] stale pointer recovered', document.body.dataset.selectionStep);
                stop();
            }
            suppressCard = null;
            suppressUntil = 0;
            const card = cardAt(e.target);
            if (!card || document.querySelector('dialog[open]') || (e.target as Element).closest('button,input,a,.auto-activate')) return;
            const g: Gesture = { id: e.pointerId, card, x: e.clientX, y: e.clientY, timer: 0, dragging: false, held: false };
            gesture = g;
            g.timer = window.setTimeout(() => {
                if (gesture !== g) return;
                if (!card.isConnected || document.querySelector('dialog[open]')) { stop(); return; }
                g.held = true;
                suppress(card);
                preview(card);
            }, 480);
        }, true);
        document.addEventListener('pointermove', e => {
            const g = gesture;
            if (!g || g.id !== e.pointerId || g.held) return;
            if (!g.dragging && Math.hypot(e.clientX - g.x, e.clientY - g.y) > 12) {
                clearTimeout(g.timer);
                g.dragging = true;
                suppress(g.card);
                const data = Cards.getCard(Number(g.card.dataset.id));
                const visible = data?.isVisible();
                if (visible && data) CardImages.setBackground(ghost, 'background-image', data.pic_id);
                else if (data?.down_card_id) CardImages.setBackground(ghost, 'background-image', data.down_card_id);
                ghost.hidden = false;
                zone.hidden = !selectable(g.card);
                try { if (g.card.isConnected) g.card.setPointerCapture(e.pointerId); }
                catch { stop(); return; }
            }
            if (g.dragging) {
                e.preventDefault();
                ghost.style.left = `${e.clientX}px`;
                ghost.style.top = `${e.clientY}px`;
            }
        }, { capture: true, passive: false });
        document.addEventListener('pointerup', e => {
            const g = gesture;
            if (!g || e.pointerId !== g.id) return;
            if (!g.dragging && !g.held) { stop(); return; } // normal browser click is the tap
            e.preventDefault();
            suppress(g.card);
            const hit = document.elementFromPoint(e.clientX, e.clientY);
            const target = cardAt(hit);
            const inZone = hit === zone || !!hit?.closest('#touch-drop-zone');
            const inPlay = !!hit?.closest('#area-play');
            const canSelect = g.card.isConnected && selectable(g.card);
            const canTarget = !!target && target !== g.card && SelectStep.isTargets()
                && Effect.select_effect_obj?.bind_id === Number(g.card.dataset.id)
                && target.classList.contains(ClassName.highlight_target);
            stop();
            if (g.dragging && !g.held) {
                if (canTarget && target?.isConnected) Effect.onCardClick(target, false, false, true);
                else if (canSelect && (inZone || inPlay)) Effect.onCardClick(g.card, false, false, true);
            }
        }, { capture: true, passive: false });
        document.addEventListener('pointercancel', e => {
            if (gesture?.id === e.pointerId) { suppress(gesture.card); stop(); }
        }, true);
        document.addEventListener('lostpointercapture', e => {
            if (gesture?.id === e.pointerId) { suppress(gesture.card); stop(); }
        }, true);
        document.addEventListener('click', e => {
            if (performance.now() < suppressUntil && suppressCard
                && (cardAt(e.target) === suppressCard || (e.target instanceof Element && e.target.closest('#scene')))) {
                e.preventDefault(); e.stopImmediatePropagation();
                suppressUntil = 0;
            }
        }, true);
        document.addEventListener('contextmenu', e => {
            if (cardAt(e.target) && (gesture || (e as PointerEvent).pointerType === 'touch')) {
                e.preventDefault(); e.stopImmediatePropagation();
            }
        }, true);
        // Put the existing settings controls into a top-layer modal. Their IDs,
        // listeners and game preferences remain intact. showModal makes the board
        // inert, so dismissing the settings cannot also confirm a game action.
        HistoryLog.initMobile();
        const settings = document.createElement('dialog');
        settings.id = 'mobile-settings-dialog';
        settings.setAttribute('aria-label', '게임 설정');
        const sidebar = document.getElementById('right-side-bar');
        const sidebarHandle = document.getElementById('right-side-bar-handle');
        if (sidebar && sidebarHandle) {
            const header = document.createElement('div');
            header.className = 'mobile-settings-header';
            const title = document.createElement('strong');
            title.textContent = '게임 설정';
            const closeSettings = document.createElement('button');
            closeSettings.type = 'button';
            closeSettings.textContent = '닫기 ×';
            const ruleButton=document.createElement('button');ruleButton.id='mobile-settings-rule-help';ruleButton.type='button';ruleButton.textContent='규칙 사전';ruleButton.onclick=dictionary.open;
            header.append(title, ruleButton, closeSettings);
            sidebar.classList.remove('clicked', 'side-bar');
            sidebar.classList.add('mobile-settings-controls');
            document.body.append(sidebarHandle, settings);
            settings.append(header, sidebar);
            sidebar.prepend(DiagnosticReport.button());
            const comicTest=document.createElement('button');
            comicTest.type='button';comicTest.className='button';comicTest.id='mobile-comic-test';
            comicTest.textContent='공격 이펙트 테스트';
            comicTest.onclick=()=>{
                settings.close();
                for (const [i,amount] of [2,4,8].entries()) window.setTimeout(()=>{
                    const card=[...document.querySelectorAll<HTMLElement>('#area-villain .card:not(.hide):not(.facedown)')]
                        .find(e=>e.getBoundingClientRect().width>0);
                    const node=showComicHit(card??null,amount,new DOMRect(innerWidth/2-40,innerHeight/2-40,80,80));
                    DiagnosticReport.recordComic({test:true,amount,result:node?'shown':'not-shown'});
                },i*1050);
            };
            sidebar.prepend(comicTest);
            sidebar.append(MobileCardFocus.toggleButton());
            sidebarHandle.setAttribute('role', 'button');
            sidebarHandle.setAttribute('tabindex', '0');
            sidebarHandle.setAttribute('aria-expanded', 'false');
            sidebarHandle.setAttribute('aria-controls', settings.id);
            const openSettings = () => {
                if (settings.open) return;
                if (gesture) { suppress(gesture.card); stop(); }
                // Clear only desktop hover state, not the game selection.
                HoverCard.set(null);
                settings.showModal();
                sidebarHandle.setAttribute('aria-expanded', 'true');
            };
            sidebarHandle.addEventListener('click', e => {
                e.preventDefault(); e.stopPropagation(); openSettings();
            });
            sidebarHandle.addEventListener('keydown', e => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault(); openSettings();
                }
            });
            closeSettings.onclick = () => settings.close();
            settings.addEventListener('click', e => {
                // The backdrop targets the modal itself, not the game board.
                e.stopPropagation();
                if (e.target === settings) {
                    const rect = settings.getBoundingClientRect();
                    if (e.clientX < rect.left || e.clientX > rect.right ||
                        e.clientY < rect.top || e.clientY > rect.bottom) {
                        e.preventDefault();
                        settings.close();
                    }
                }
            });
            // A modal makes every element outside itself inert. Give each
            // in-game modal its own entry point to the SAME settings dialog.
            // Do not dismiss the underlying mandatory choice or change its step.
            const addSettingsEntries = () => {
                for (const modal of document.querySelectorAll<HTMLDialogElement>('dialog[open]')) {
                    if (modal === settings || modal.id === 'mobile-diagnostic-dialog' || modal.querySelector('.mobile-modal-settings')) continue;
                    const button = document.createElement('button');
                    button.type = 'button';
                    button.className = 'mobile-modal-settings';
                    button.textContent = '설정';
                    button.setAttribute('aria-controls', settings.id);
                    button.addEventListener('click', e => {
                        e.preventDefault(); e.stopPropagation(); openSettings();
                    });
                    const controls = modal.querySelector('.touch-buttons,.mobile-history-header,.touch-pile-header,:scope > header');
                    if (controls) controls.append(button);
                    else modal.append(button);
                }
            };
            new MutationObserver(records => {
                if (records.some(r => r.target instanceof HTMLDialogElement)) addSettingsEntries();
            }).observe(document.body, {subtree:true, attributes:true, attributeFilter:['open']});
            addSettingsEntries();
            settings.addEventListener('close', () => {
                sidebarHandle.setAttribute('aria-expanded', 'false');
                const underlying = Array.from(document.querySelectorAll<HTMLDialogElement>('dialog[open]')).pop();
                if (underlying) underlying.querySelector<HTMLElement>('.mobile-modal-settings')?.focus({preventScroll:true});
                else sidebarHandle.focus({ preventScroll: true });
            });
            // History is a separate existing game overlay; reveal it after the
            // user explicitly opens it, rather than leaving it behind settings.
            sidebar.addEventListener('click', e => {
                const target = e.target instanceof Element ? e.target.closest('button') : null;
                if (target && (target.textContent?.trim() === '기록' || target.matches('.do-save,.do-load') || target.textContent?.trim() === '빠른 저장') && settings.open) settings.close();
            });
        }
        const resetGesture = () => {
            if (gesture) suppress(gesture.card);
            stop();
        };
        window.addEventListener('blur', resetGesture);
        window.addEventListener('pagehide', resetGesture);
        document.addEventListener('visibilitychange', () => { if (document.hidden) resetGesture(); });
        document.addEventListener('mobile-prompt-reset', resetGesture);
        document.addEventListener('close', resetGesture, true);
        // Native modal dialogs make the board inert. Do not carry a board
        // gesture into a new mandatory choice or other dialog.
        new MutationObserver(() => {
            if (gesture && (document.querySelector('dialog[open]') && !gesture.held || !gesture.card.isConnected)) resetGesture();
        }).observe(document.body, {subtree:true, childList:true, attributes:true, attributeFilter:['open']});
        (window as unknown as { MarvelTouch: { back: () => boolean } }).MarvelTouch = {
            back: () => {
                // The visible DOM dialog is the source of truth for native back.
                // Settings/its child dialogs are above the ability popup.
                // Back must never accidentally cancel the underlying choice.
                if(dictionary.dialog.open && !settings.open){dictionary.dialog.close();return true;}
                const diagnostics = document.querySelector<HTMLDialogElement>('#mobile-diagnostic-dialog[open]');
                if (diagnostics) { diagnostics.close(); return true; }
                if (settings.open) {
                    if (dictionary.dialog.open && dictionary.dialog.contains(document.activeElement)) dictionary.dialog.close();
                    else settings.close();
                    return true;
                }
                if(dictionary.dialog.open){dictionary.dialog.close();return true;}
                if (HistoryLog.isOpen()) { HistoryLog.close(); return true; }
                if (dialog.open) { dialog.close(); return true; }
                if (pile.open) { pile.close(); return true; }
                const prompt=document.getElementById('mobile-prompt-dialog') as HTMLDialogElement|null;
                if(prompt?.open){prompt.close();return true;}
                const forecast=document.getElementById('mobile-forecast-dialog') as HTMLDialogElement|null;
                if(forecast?.open){forecast.close();return true;}
                const ability = document.querySelector<HTMLDialogElement>('#mobile-ability-choice-dialog[open]');
                if (ability) {
                    ability.dispatchEvent(new Event('mobile-ability-back'));
                    return true;
                }
                const result = document.querySelector('#game-over-box-container');
                if (result?.querySelector('#game-over-box.active') && !result.classList.contains('minimize')) {
                    result.classList.add('minimize'); return true;
                }
                if (gesture) { suppress(gesture.card); stop(); return true; }
                const sidebar = document.querySelector('#right-side-bar.clicked');
                if (sidebar) { sidebar.classList.remove('clicked'); return true; }
                return false;
            },
        };
    }
}
