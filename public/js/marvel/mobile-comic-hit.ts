/** Lightweight, visual-only comic hit effect for the flat mobile table. */
export type ComicDamage = {render_id:number;target_id:number;amount:number};

/** Cursor is independent of transient prompts, translations and DOM renders. */
export class ComicDamageCursor {
    private lastRender: number | null = null;
    reset() { this.lastRender = null; }
    consume(render: number, events: unknown): ComicDamage[] {
        if (!Number.isSafeInteger(render)) return [];
        const previous = this.lastRender;
        this.lastRender = render;
        // Initial sync, restart, replay/undo: establish a fresh baseline.
        if (previous === null || render <= previous || !Array.isArray(events)) return [];
        const seen = new Set<string>();
        return events.filter((e): e is ComicDamage => {
            if (!e || !Number.isSafeInteger(e.render_id) || e.render_id <= previous ||
                e.render_id > render || !Number.isSafeInteger(e.target_id) ||
                !Number.isSafeInteger(e.amount) || e.amount <= 0) return false;
            const key = e.render_id+':'+e.target_id;
            if (seen.has(key)) return false;
            seen.add(key);
            return true;
        }).sort((a,b)=>a.render_id-b.render_id);
    }
}

export function comicHitLabel(amount: number): string {
    if (!Number.isSafeInteger(amount) || amount < 1) return '';
    return amount >= 5 ? 'KA-BOOM!' : amount >= 3 ? 'BAM!' : 'POW!';
}

const SVG_NS = 'http://www.w3.org/2000/svg';
const BURST = 'M8 51 L33 35 22 11 58 21 76 2 92 22 128 5 137 28 179 10 181 34 211 32 197 51 222 66 192 76 204 103 169 95 149 119 125 100 96 119 81 99 43 111 48 86 13 91 28 70 3 65 Z';

export function showComicHit(card: HTMLElement | null, amount: number, fallbackRect?: DOMRect): HTMLElement | null {
    const label = comicHitLabel(amount);
    if (!label || !document.body.classList.contains('mobile-layout') ||
        document.hidden || new URLSearchParams(location.search).has('disable_animations')) return null;
    const vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
    const visible = (r: DOMRect | undefined): r is DOMRect => !!r && r.width>0 && r.height>0 &&
        r.right>0 && r.left<vw && r.bottom>0 && r.top<vh;
    const current = card?.isConnected && !card.classList.contains('hide') && !card.classList.contains('facedown')
        ? card.getBoundingClientRect() : undefined;
    const rect = visible(current) ? current : visible(fallbackRect) ? fallbackRect : undefined;
    if (!rect) return null;

    // The scene is transformed/scaled; anchor in viewport coordinates instead
    // of changing any card transform, selection class or engine timer.
    const width = Math.min(vw - 16, Math.max(112, Math.min(amount >= 5 ? 192 : 156, rect.width * (amount >= 5 ? 1.7 : 1.45))));
    const height = width * 120 / 224;
    if (width <= 0 || height > vh) return null;
    const x = Math.max(width / 2 + 6, Math.min(vw - width / 2 - 6, rect.left + rect.width / 2));
    // Keep the existing health delta at the card center; burst above it.
    const y = Math.max(height / 2 + 6, Math.min(vh - height / 2 - 6, rect.top + rect.height * .27));
    const burst = document.createElement('div');
    burst.className = 'mobile-comic-hit';
    burst.dataset.damage = String(amount);
    burst.dataset.tier = amount >= 5 ? 'heavy' : amount >= 3 ? 'medium' : 'light';
    burst.setAttribute('aria-hidden','true');
    // Inline essential positioning as a fallback if CSS is not yet loaded.
    Object.assign(burst.style,{position:'fixed',zIndex:'1000',pointerEvents:'none',left:x+'px',top:y+'px',width:width+'px',height:height+'px',transform:'translate(-50%,-50%)'});
    const svg = document.createElementNS(SVG_NS,'svg');
    svg.setAttribute('viewBox','0 0 224 120');
    svg.setAttribute('width','100%');svg.setAttribute('height','100%');
    const shadow = document.createElementNS(SVG_NS,'path');
    shadow.setAttribute('d',BURST);shadow.setAttribute('fill','#100d17');
    shadow.setAttribute('transform','translate(0 3)');
    const star = document.createElementNS(SVG_NS,'path');
    star.setAttribute('d',BURST);
    star.setAttribute('fill',amount >= 5 ? '#ff7048' : amount >= 3 ? '#ffbf38' : '#fff16c');
    star.setAttribute('stroke','#20151b');star.setAttribute('stroke-width','3');
    star.setAttribute('stroke-linejoin','round');
    const caption = document.createElementNS(SVG_NS,'text');
    caption.setAttribute('x','112');caption.setAttribute('y','67');
    caption.setAttribute('text-anchor','middle');
    caption.setAttribute('font-size',amount >= 5 ? '30' : '43');
    caption.setAttribute('font-weight','900');caption.setAttribute('font-style','italic');
    caption.setAttribute('font-family','Impact, Arial Black, system-ui, sans-serif');
    caption.setAttribute('fill',amount >= 5 ? '#fff9de' : '#21151b');
    caption.setAttribute('stroke',amount >= 5 ? '#21151b' : '#fff6c7');
    caption.setAttribute('stroke-width',amount >= 5 ? '2.5' : '1.5');
    caption.setAttribute('paint-order','stroke fill');
    caption.textContent = label;
    svg.append(shadow,star,caption);burst.append(svg);

    // Bound DOM growth for simultaneous damage, and always remove the effect
    // even when animationend is suppressed by a pause or reduced motion.
    const existing = document.querySelectorAll('.mobile-comic-hit');
    for (let i=0; i<existing.length-5; i++) existing[i].remove();
    document.body.append(burst);
    burst.addEventListener('animationend',()=>burst.remove(),{once:true});
    window.setTimeout(()=>burst.remove(),1000);
    return burst;
}
