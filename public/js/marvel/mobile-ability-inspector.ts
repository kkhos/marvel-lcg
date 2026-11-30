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
export function appendAbilityReason(button: HTMLElement, reason: string): void {
    const detail = document.createElement('span');
    detail.className = 'mobile-ability-reason';
    detail.textContent = abilityFailureLabel(reason);
    button.append(detail);
}
export function renderAbilityInspector(container: HTMLElement, statuses: readonly AbilityStatus[], show: boolean): void {
    container.replaceChildren();
    container.hidden = !show;
    if (!show) return;
    const heading = document.createElement('strong');
    heading.textContent = '현재 능력 상태';
    container.append(heading);
    if (!statuses.length) {
        const detail = document.createElement('div');
        detail.className = 'mai-detail';
        detail.textContent = '현재 선택 가능한 능력 정보 없음 · 상세 사유 미제공';
        container.append(detail);
        return;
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
}
