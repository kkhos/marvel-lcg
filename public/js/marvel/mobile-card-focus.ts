// Mobile presentation only: preserve engine coordinates and card identity.
export class MobileCardFocus {
    private static key = 'marvel.mobile.dynamicCardFocus';
    private static enabled = true;
    private static phase = 'neutral';
    private static playerCount = 0;
    private static turnPlayer = -1;

    static init() {
        try { this.enabled = localStorage.getItem(this.key) !== 'off'; } catch {}
        this.apply();
    }

    static setPhase(phase: string, playerCount = this.playerCount) {
        this.playerCount = playerCount;
        const turn = /^Player (\d+) Turn$/.exec(phase);
        this.turnPlayer = turn ? Number(turn[1]) - 1 : -1;
        this.phase = /^Player(?: \d+)? Turn$/.test(phase) ? 'player' :
            ['Main Scheme Place Threat','Enemy Activation','Deal Encounter Cards','Reveal Encounter Cards'].includes(phase)
                ? 'villain' : 'neutral';
        this.apply();
    }

    private static apply() {
        if (document.body.classList.contains('mobile-layout')) {
            document.body.dataset.cardFocus = this.enabled ? this.phase : 'off';
            // Seat numbers in World.GetPhaseText() match WorldDescriptor.players.
            // Do not use the manually selected viewing player as the turn owner.
            if (this.enabled && this.phase === 'player' && this.playerCount === 2 &&
                (this.turnPlayer === 0 || this.turnPlayer === 1)) {
                document.body.dataset.focusPlayer = String(this.turnPlayer);
            } else {
                delete document.body.dataset.focusPlayer;
            }
        }
    }

    static toggleButton(): HTMLButtonElement {
        const button = document.createElement('button');
        button.type = 'button';
        button.id = 'mobile-dynamic-card-focus';
        button.className = 'button';
        const update = () => {
            button.textContent = '동적 카드 확대: ' + (this.enabled ? '켜기' : '끄기');
            button.setAttribute('aria-pressed', String(this.enabled));
        };
        button.onclick = () => {
            this.enabled = !this.enabled;
            try { localStorage.setItem(this.key, this.enabled ? 'on' : 'off'); } catch {}
            this.apply();
            update();
        };
        update();
        return button;
    }
}
