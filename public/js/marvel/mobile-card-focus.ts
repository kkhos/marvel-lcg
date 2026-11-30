// Mobile presentation only: preserve engine coordinates and card identity.
export class MobileCardFocus {
    private static key = 'marvel.mobile.dynamicCardFocus';
    private static enabled = true;
    private static phase = 'neutral';
    private static playerCount = 0;
    private static turnPlayer = -1;
    private static promptPlayer = -1;
    private static manualPlayer = -1;
    private static askingPlayers: number[] = [];
    private static phaseKey = '';
    private static timingPrompt = false;

    static init() {
        try { this.enabled = localStorage.getItem(this.key) !== 'off'; } catch {}
        this.apply();
    }

    static setPhase(phase: string, playerCount = this.playerCount) {
        if (phase !== this.phaseKey || playerCount !== this.playerCount) this.manualPlayer = -1;
        this.phaseKey = phase;
        this.playerCount = playerCount;
        const turn = /^Player (\d+) Turn$/.exec(phase);
        this.turnPlayer = turn ? Number(turn[1]) - 1 : -1;
        this.phase = playerCount === 2 && ['End Phase','Player Turn End'].includes(phase) ? 'discard' :
            phase === 'Resolve Mulligans' && playerCount === 2 ? 'mulligan' :
            /^Player(?: \d+)? Turn$/.test(phase) ? 'player' :
            ['Main Scheme Place Threat','Enemy Activation','Deal Encounter Cards','Reveal Encounter Cards'].includes(phase)
                ? 'villain' : 'neutral';
        this.apply();
    }

    // Server asks, not a viewed/animated card, determine temporary ownership.
    static syncAskingPlayers(players: number[], newGame = false) {
        const changed = newGame || players.join(',') !== this.askingPlayers.join(',');
        this.askingPlayers = [...players];
        if (changed) {
            this.timingPrompt = false;
            this.manualPlayer = -1;
            this.promptPlayer = players.length === 1 ? players[0] : -1;
        }
        if (!players.includes(this.promptPlayer)) this.promptPlayer = -1;
        this.apply();
    }

    static setPromptPlayer(player: number | undefined) {
        this.promptPlayer = player !== undefined && this.askingPlayers.includes(player) ? player : -1;
        this.manualPlayer = -1;
        this.apply();
    }

    // A timing window can occur during any phase, even a solo villain turn.
    static setTimingPrompt(abilityType = '') {
        this.timingPrompt = ['Interrupt','ForcedInterrupt','Response','ForcedResponse'].includes(abilityType);
        this.apply();
    }

    // Existing P1/P2 viewing controls can temporarily enlarge either seat.
    // Tapping the same seat again restores the prompt/turn owner.
    static toggleManualPlayer(player: number) {
        if (!this.enabled || this.playerCount !== 2 || ![0,1].includes(player)) return;
        this.manualPlayer = this.manualPlayer === player ? -1 : player;
        this.apply();
    }

    private static apply() {
        if (document.body.classList.contains('mobile-layout')) {
            document.body.dataset.cardFocus = this.enabled ? this.phase : 'off';
            const timing = this.enabled && this.timingPrompt;
            document.body.toggleAttribute('data-timing-focus', timing);
            const player = this.manualPlayer >= 0 ? this.manualPlayer :
                this.promptPlayer >= 0 ? this.promptPlayer : this.turnPlayer;
            if (this.enabled && this.playerCount === 2 &&
                (['player','villain','mulligan','discard'].includes(this.phase) || timing) && (player === 0 || player === 1)) {
                document.body.dataset.focusPlayer = String(player);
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
            this.manualPlayer = -1;
            try { localStorage.setItem(this.key, this.enabled ? 'on' : 'off'); } catch {}
            this.apply();
            update();
        };
        update();
        return button;
    }
}
