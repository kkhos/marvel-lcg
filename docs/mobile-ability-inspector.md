# Mobile ability inspector and resource-payment audit

Version 0.5.101. Read-only mobile UI. No changes to server legality, resource generation, cost rules, or confirmation handlers.

## Why an unaffordable card may be highlighted

- `game/effect/effect_checker.py: CheckCondition, UpdatePayResources`: checks conditions and legal targets, then calculates each destination's cost and asks CheckPlayerCanPayCost for eligible resource-generation effects. UpdatePayResources returns True; there is no aggregate affordability check here.
- `game/effect/effect_target_cost.py`: collects cost and payment candidates per target. They are individual eligible effects, not necessarily mutually compatible or sufficient together.
- `game/effect/effect.py`: serializes current failure_reason and target_payment.
- `public/js/marvel/data.ts`: existing guard treats a positive required cost with no candidates as unpayable, except optional/zero alternatives. Some candidates does not mean sufficient resources.
- `public/js/marvel/select.ts: setCost` validates selected resource amounts/types and alternatives; `btn_ok.ts: setCancel` disables confirmation when the selected payment is insufficient.
- `game/effect/effect_checker.py: CheckBeforeActive` checks actual spent resources against cost. Special payment restrictions exist (e.g. Mr. Hollywood).

## Presentation

Show explicit failure_reason for the current option only; translate known exact reasons and use a generic fallback for unknown callbacks. If no option is offered, do not invent a reason. Hidden/reverse/generated/status card faces and target/payment stages do not show inferred availability. Distinguish "currently selectable" from "can pay"; do not sum candidates or assume costs can be met. During payment report only a deficit in the currently selected resources, or a generic unmatched payment condition. Keep legal action highlighting, original handlers, optional/forced timing and server checks unchanged.

Known limitation: the engine may omit rejected abilities entirely. Broader preflight affordability analysis requires engine-specific treatment of shared/exclusive generators, alternate/target-dependent costs, resource types, discounts and dynamic payments; it must not simply sum icons. Investigate separately with fixtures before changing legality. No new modal or input recovery mechanism is introduced.

## v0.5.102 printed conditions fallback

For visible player-owned cards with no option, separately label explicit printed Hero/Alter-Ego ability headers, form-only restrictions, interrupt/response timing and resource abilities as informational. Read the owning player's face-up identity (not the current seat), prefer original card text and fall back to Korean text if needed. Do not label these as engine failures or enable/disable any effect. Unknown or unrecognized text remains unknown. The absence of a matching timing window does not prove all other triggering conditions are satisfied.
