import type { EffectDescriptor } from './data.js';
import { koHtml } from './ko-game.js';

// Read-only presentation of the current ask. Never infer legality from card
// text, exhaustion, statuses, or an absent engine option.
export type AbilityStatus = {label:string; state:'available'|'payment'|'blocked'|'unknown'; detail:string};
const reasons: Record<string,string> = {
    'no available resources for this cost':'이 비용에 사용할 수 있는 자원 후보가 없습니다.',
    'check pay':'자원 지불 조건을 충족하지 못했습니다.',
    'check target':'선택 대상 조건을 충족하지 못했습니다.',
    'update legal targets':'현재 유효한 대상 조건을 충족하지 못했습니다.',
    'no cost target':'비용으로 선택할 수 있는 대상이 없습니다.',
    'type count not enough':'필요한 대상 유형 또는 특성 조건을 충족하지 못했습니다.',
    'no filter targets':'조건에 맞는 대상이 없습니다.',
    'targets num':'필요한 대상 수 조건을 충족하지 못했습니다.',
    'max targets is 0':'선택 가능한 대상 조건을 충족하지 못했습니다.',
    'out of play':'현재 카드 위치에서는 이 능력을 사용할 수 없습니다.',
    'treat as blank':'카드 문구가 없는 것으로 취급됩니다.',
    'is removed':'게임에서 제거된 능력입니다.',
    'already processed in this message':'현재 처리 중인 사건에서 이미 해결한 능력입니다.',
    'already resolves defense ability':'현재 공격에서 방어 능력 사용 조건을 충족하지 못했습니다.',
    'engaged different player':'교전 중인 플레이어 조건을 충족하지 못했습니다.',
    'limitonceperround':'이번 라운드의 사용 제한에 도달했습니다.',
    'limitonceperroundperplayer':'이번 라운드의 플레이어별 사용 제한에 도달했습니다.',
    'limitonceperphase':'이번 단계의 사용 제한에 도달했습니다.',
    'limitonceperphaseperplayer':'이번 단계의 플레이어별 사용 제한에 도달했습니다.',
    'limitonceperevent':'이번 사건의 사용 제한에 도달했습니다.',
    'limitoncecardnameperevent':'이번 사건의 카드명별 사용 제한에 도달했습니다.'
};
export function abilityFailureLabel(reason: string): string {
    const key = String(reason || '').trim().toLowerCase();
    // Only exact known reasons are translated. Unknown internal callbacks
    // can contain hidden information and are not shown verbatim.
    return reasons[key] || '사용 불가 · 상세 사유 미제공';
}
export function abilityStatus(option: EffectDescriptor): AbilityStatus {
    const template = document.createElement('template');
    template.innerHTML = koHtml(option.name_with_space || option.name || '');
    const label = template.content.textContent?.trim() || '능력';
    if (option.failure_reason) return {label,state:'blocked',detail:abilityFailureLabel(option.failure_reason)};
    if (option.failure_reason !== '') return {label,state:'unknown',detail:'사용 가능 여부 미확인'};
    // Payment candidates are not a proof that the complete cost can be paid.
    // In particular, do not sum candidates: alternative resource abilities,
    // target-specific costs and special restrictions may overlap.
    const requiresPayment = Object.values(option.target_payment || {}).some(p =>
        typeof p.cost === 'string' && p.cost.split('|').some(cost => cost.trim() !== '' && !/^0+$/.test(cost.trim())));
    return requiresPayment
        ? {label,state:'payment',detail:'선택 가능 · 자원 지불 단계에서 비용 충족 여부 확인'}
        : {label,state:'available',detail:'현재 선택 가능'};
}
export function cardAbilityStatuses(options: readonly EffectDescriptor[] | undefined, objectId: number, step: string): AbilityStatus[] {
    if (!['card','effect'].includes(step) || !options?.length || !Number.isFinite(objectId)) return [];
    return options.filter(o => o.bind_id === objectId && o.name !== 'Cancel').map(abilityStatus);
}
// Printed conditions are informational, not engine failures. Only recognize
// explicit ability headers and form-only text, never arbitrary mentions.
export type PrintedCondition = {label:string; detail:string};
export function printedConditions(text:string, form:'Hero'|'AlterEgo'|'', askType:string): PrintedCondition[] {
    const plain=text.replace(/<br\s*\/?>|<\/(?:p|div)>|<hr\s*\/?>/gi,'\n').replace(/<[^>]*>/g,'');
    const rows:PrintedCondition[]=[];
    const add=(label:string,detail:string)=>{if(!rows.some(r=>r.label===label&&r.detail===detail))rows.push({label,detail});};
    const header=/(?:^|[\n]|[—–]\s*| -\s*)(?:[★⭐*]\s*)*(?:(Hero|Alter[- ]?Ego|히어로|일상)(?:\s+형태)?\s+)?(?:(Forced|강제)\s+)?(Interrupt|Response|Action|Resource|난입|반응|행동|자원)\s*(?:\([^)\n]*\))?\s*[:：]/gim;
    for(const m of plain.matchAll(header)){
        const prefix=(m[1]||'').toLowerCase(), type=m[3].toLowerCase();
        const required=/^(hero|히어로)$/.test(prefix)?'Hero':prefix?'AlterEgo':'';
        const timing=/^(interrupt|난입)$/.test(type)?'Interrupt':/^(response|반응)$/.test(type)?'Response':'';
        const label=[required==='Hero'?'히어로':required==='AlterEgo'?'일상':'',m[2]?'강제':'',timing==='Interrupt'?'난입':timing==='Response'?'반응':/^(resource|자원)$/.test(type)?'자원':'행동'].filter(Boolean).join(' ');
        if(required && form && required!==form) add(label,'현재 '+(form==='Hero'?'히어로':'일상')+' 형태 · '+(required==='Hero'?'히어로':'일상')+' 형태 필요');
        if(timing && !askType.toLowerCase().includes(timing.toLowerCase())) add(label,'발동 시점 대기 · 카드에 적힌 격발 조건이 충족될 때 선택할 수 있습니다.');
        else if(timing) add(label,'카드에 적힌 격발 조건을 확인하세요.');
        else if(required && !form) add(label,(required==='Hero'?'히어로':'일상')+' 형태에서 사용하는 능력입니다.');
        else if(/^(resource|자원)$/.test(type)) add(label,'자원 지불에 사용하는 능력입니다.');
    }
    const only=plain.match(/(?:^|\n)\s*(Hero form only|Alter[- ]?Ego form only|히어로 형태 전용|일상 형태 전용)\s*[.。]/i);
    if(only){
        const required=/^(hero|히어로)/i.test(only[1])?'Hero':'AlterEgo';
        if(!form||form!==required) add('형태 제한',(form?'현재 '+(form==='Hero'?'히어로':'일상')+' 형태 · ':'')+(required==='Hero'?'히어로':'일상')+' 형태 전용');
    }
    return rows;
}
export function appendAbilityReason(button: HTMLElement, reason: string): void {
    const detail = document.createElement('span');
    detail.className = 'mobile-ability-reason';
    detail.textContent = abilityFailureLabel(reason);
    button.append(detail);
}
export function renderAbilityInspector(container: HTMLElement, statuses: readonly AbilityStatus[], show: boolean, hints: readonly PrintedCondition[] = []): void {
    container.replaceChildren();
    container.hidden = !show;
    if (!show) return;
    const heading = document.createElement('strong');
    heading.textContent = '현재 능력 상태';
    container.append(heading);
    if (!statuses.length) {
        const detail = document.createElement('div');
        detail.className = 'mai-detail';
        detail.textContent = hints.length ? '현재 선택 가능한 능력 없음' : '현재 선택 가능한 능력 정보 없음 · 상세 사유 미제공';
        container.append(detail);
    }
    for (const status of statuses) {
        const row = document.createElement('div');
        row.className = 'mai-row';
        row.dataset.state = status.state;
        const label = document.createElement('div');
        label.className = 'mai-label';
        const icon = status.state === 'available' ? '✓' : status.state === 'blocked' ? '×' : '·';
        label.textContent = icon + ' ' + status.label;
        const detail = document.createElement('div');
        detail.className = 'mai-detail';
        detail.textContent = status.detail;
        row.append(label,detail);
        container.append(row);
    }
    if (hints.length) {
        const note=document.createElement('div');note.className='mai-condition-heading';note.textContent='카드 문구 기준 · 참고';container.append(note);
        for(const hint of hints){
            const row=document.createElement('div');row.className='mai-row';row.dataset.state='condition';
            const label=document.createElement('div');label.className='mai-label';label.textContent=hint.label;
            const detail=document.createElement('div');detail.className='mai-detail';detail.textContent=hint.detail;
            row.append(label,detail);container.append(row);
        }
    }
}
