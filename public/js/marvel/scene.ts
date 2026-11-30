import { Lib } from './lib.js'
import { Setting } from "./settings.js";
import { HoverCard } from './hover.js';
import { MobileForecast } from './mobile-forecast.js';

export class Scene {
    static scale: number = 0
    // Keep logical board coordinates constant throughout a game session.
    static mobileBoardWidth = 0
    static mobilePerspective = 6000;
    static mobileTilt = 12;
    static mobileInset = 0.96;

    static get mobile3d() {
        return document.body.classList.contains('mobile-layout') && Setting.scene_3d;
    }

    static applyMobile3d() {
        if (!document.body.classList.contains('mobile-layout')) return;
        const scene = document.getElementById('scene')!;
        document.body.classList.toggle('mobile-scene-3d', this.mobile3d);
        scene.style.transformOrigin = this.mobile3d ? '50% 50%' : '';
        scene.style.transform = this.mobile3d
            ? `perspective(${this.mobilePerspective}px) rotateX(${this.mobileTilt}deg) scale(${this.mobileInset})` : '';
    }

    static setMobile3d(enabled: boolean) {
        if (!document.body.classList.contains('mobile-layout')) return;
        Setting.scene_3d = enabled;
        this.applyMobile3d();
        try {
            const config = JSON.parse(localStorage.getItem('form_cache_data') || '{}');
            config.scene_3d = enabled;
            localStorage.setItem('form_cache_data', JSON.stringify(config));
        } catch {}
        // Keep a reload/resume consistent with the current toggle.
        try {
            const url = new URL(location.href);
            url.searchParams.delete('3d');
            url.searchParams.delete('3d_scene');
            if (enabled) url.searchParams.set('3d_scene','');
            history.replaceState(history.state, '', url);
        } catch {}
        HoverCard.set(null);
        HoverCard.updateRect();
    }

    static mobile3dButton() {
        const button = document.createElement('button');
        button.type = 'button'; button.id = 'mobile-scene-3d-toggle'; button.className = 'button';
        const update = () => {
            button.textContent = '3D 테이블 (실험적): ' + (this.mobile3d ? '켜기' : '끄기');
            button.setAttribute('aria-pressed', String(this.mobile3d));
        };
        button.onclick = () => { this.setMobile3d(!this.mobile3d); update(); };
        update();
        return button;
    }

    static init() {
        const mobile = /Android|iPhone|iPad/i.test(navigator.userAgent) || matchMedia('(pointer: coarse)').matches;
        document.body.classList.toggle('mobile-layout', mobile);
        if (mobile) {
            if (!Setting.scene_3d) {
                try { Setting.scene_3d = JSON.parse(localStorage.getItem('form_cache_data') || '{}').scene_3d === true; } catch {}
            }
            this.applyMobile3d();
            // Keep the existing game controls and handlers, but separate their
            // layout from the camera so prompts cannot cover selectable cards.
            const rail = document.createElement('aside');
            rail.id = 'mobile-action-rail';
            rail.setAttribute('aria-label', '게임 진행 및 능력 선택');
            const prompt = document.getElementById('prompt-box-container')!;
            const options = document.getElementById('option-buttons')!;
            const controls = document.createElement('div');
            controls.id = 'mobile-action-confirm';
            controls.append(document.getElementById('btn-end')!, document.getElementById('btn-ok')!);
            const header = document.createElement('header');
            header.id = 'mobile-progress-bar';
            header.setAttribute('aria-label', '게임 진행 상황');
            header.append(prompt);
            MobileForecast.init(header);
            rail.setAttribute('aria-label', '능력 선택 및 확인');
            rail.append(options, controls);
            document.body.append(header, rail);
        }
        // Layout viewport is stable when transient Android bars or dialogs
        // change only visualViewport. Coalesce genuine resizes to one frame.
        let resizeFrame = 0;
        const scheduleResize = () => {
            if (resizeFrame) return;
            resizeFrame = requestAnimationFrame(() => {
                resizeFrame = 0;
                adjustSceneScale();
            });
        };
        document.addEventListener('DOMContentLoaded', scheduleResize);
        adjustSceneScale();
        window.addEventListener('resize', mobile ? scheduleResize : adjustSceneScale);
        if (mobile) {
            window.addEventListener('pageshow', scheduleResize);
            // Android immersive mode can report a smaller actual visible
            // viewport than the layout viewport. Coalesce and ignore no-ops.
            window.visualViewport?.addEventListener('resize', scheduleResize);
            window.visualViewport?.addEventListener('scroll', scheduleResize);
        }

        // import { HoverCard } from "./hover.js";
        if( Setting.scene_3d && !mobile ) {
            Lib.loader.loadCSS("/public/css/marvel/scene-3d.css")
            document.body.classList.add('scene-3d')
        }
    }
}

// In the mobile 3D mode the scene is a single projected plane. Keep the
// camera itself untransformed except for its original viewport scale.
// Project/invert around the same center as CSS; never use the rotated
// bounding rectangle as the logical scene origin.
function mobilePlane() {
    const scene = document.getElementById('scene')!;
    const camera = document.getElementById('camera')!.getBoundingClientRect();
    const a = Scene.mobileTilt * Math.PI / 180;
    return {camera, cx:scene.offsetWidth/2, cy:scene.offsetHeight/2,
        s:Scene.mobileInset, c:Math.cos(a), k:Math.sin(a)/Scene.mobilePerspective};
}

// Function to convert scene position to window position
export function convertScenePosToWindowPos(sceneX: number, sceneY: number) {
    if (Scene.mobile3d) {
        const p = mobilePlane();
        const x = (sceneX-p.cx)*p.s, y = (sceneY-p.cy)*p.s;
        const w = 1-y*p.k;
        return {x:p.camera.left+Scene.scale*(p.cx+x/w),
            y:p.camera.top+Scene.scale*(p.cy+y*p.c/w)};
    }
    const scene = document.getElementById('scene')!;
    const rect = scene.getBoundingClientRect(); // Get the bounding rectangle of the scene

    // Get the current scale of the scene
    const scale = Scene.scale; // Assuming Scene.scale holds the current scale value

    // Calculate the window position
    const windowX = (sceneX * scale) + rect.left; // Adjusted X position in window coordinates
    const windowY = (sceneY * scale) + rect.top;  // Adjusted Y position in window coordinates

    return { x: windowX, y: windowY };
}

// Function to get mouse position relative to the scene
export function getMousePositionInScene(windowX: number, windowY: number) {
    if (Scene.mobile3d) {
        const p = mobilePlane();
        const x = (windowX-p.camera.left)/Scene.scale-p.cx;
        const y = (windowY-p.camera.top)/Scene.scale-p.cy;
        const logicalY = y/(p.c+y*p.k);
        return {x:p.cx+x*(1-logicalY*p.k)/p.s, y:p.cy+logicalY/p.s};
    }
    const scene = document.getElementById('scene')!;
    const rect = scene.getBoundingClientRect(); // Get the bounding rectangle of the scene

    // Calculate the mouse position relative to the scene
    const mouseX = windowX - rect.left; // Mouse X relative to the scene
    const mouseY = windowY - rect.top;  // Mouse Y relative to the scene

    // Adjust for scaling
    const scale = Scene.scale; // Extract the scale value
    const sceneX = mouseX / scale; // Adjusted X position
    const sceneY = mouseY / scale; // Adjusted Y position

    return { x: sceneX, y: sceneY };
}

export function adjustSceneScale() {
    const camera = document.getElementById('camera')!;
    const rootStyles = getComputedStyle(document.documentElement); // Get the root element's styles

    let sceneWidth = parseFloat(rootStyles.getPropertyValue('--scene-width'));
    const sceneHeight = parseFloat(rootStyles.getPropertyValue('--scene-height'));
    const mobile = document.body.classList.contains('mobile-layout');
    const vv = mobile && window.visualViewport?.scale === 1 ? window.visualViewport : null;
    const viewportWidth = mobile ? Math.min(window.innerWidth, document.documentElement.clientWidth || window.innerWidth, vv?.width || Infinity) : window.innerWidth;
    const viewportHeight = mobile ? Math.min(window.innerHeight, document.documentElement.clientHeight || window.innerHeight, vv?.height || Infinity) : window.innerHeight;
    if (![viewportWidth, viewportHeight, sceneWidth, sceneHeight].every(n => Number.isFinite(n) && n > 0)) return;
    const originX = vv ? Math.max(0, vv.offsetLeft) : 0;
    const originY = vv ? Math.max(0, vv.offsetTop) : 0;
    const header = mobile ? document.getElementById('mobile-progress-bar') : null;
    
    if (mobile) {
        const body = document.body.style;
        for (const [name, value] of Object.entries({
            '--mobile-vp-left': originX, '--mobile-vp-top': originY,
            '--mobile-vp-width': viewportWidth, '--mobile-vp-height': viewportHeight
        })) {
            const px = `${value}px`;
            if (body.getPropertyValue(name) !== px) body.setProperty(name, px);
        }
    }
    const headerHeight = header?.offsetHeight ?? 0;
    const boardWidth = viewportWidth;
    const boardHeight = viewportHeight - headerHeight;
    if (boardWidth <= 0 || boardHeight <= 0) return;

    // Widen the logical tabletop on wide phones rather than leaving large
    // blank side margins. Preserve the original card dimensions and height.
    // Initialize only once; later keyboard/system viewport changes must not
    // cause a card re-layout or change engine/selection state.
    if (mobile && !Scene.mobileBoardWidth) {
        Scene.mobileBoardWidth = Math.max(sceneWidth, Math.round(boardWidth * sceneHeight / boardHeight));
        document.documentElement.style.setProperty('--scene-width', String(Scene.mobileBoardWidth));
        // Give each upper-right pile room even for a landscape scheme card.
        const anchors: Record<string, number> = {
            'victory-display': 880, 'area-removed': 660, 'removed-pool': 660,
            'nemesis-pool': 440, 'area-advanced': 220,
            'area-schemes-main': 40, 'area-schemes-side': 40
        };
        for (const [id, inset] of Object.entries(anchors)) {
            document.getElementById(id)?.style.setProperty('--x', String(Scene.mobileBoardWidth - inset));
        }
    }
    if (mobile && Scene.mobileBoardWidth) sceneWidth = Scene.mobileBoardWidth;
    const nextScale = Math.min(boardWidth / sceneWidth, boardHeight / sceneHeight);
    const left = `${originX + (boardWidth - sceneWidth * nextScale) / 2}px`;
    const top = `${originY + headerHeight + (boardHeight - sceneHeight * nextScale) / 2}px`;
    if (mobile && Scene.scale === nextScale && camera.style.left === left &&
        camera.style.top === top && camera.style.display === "unset") return;
    Scene.scale = nextScale;

    // Apply the scale transformation only for a genuine layout change.
    camera.style.transform = `scale(${Scene.scale})`;
    if (mobile) Scene.applyMobile3d();
    else if( Setting.scene_3d ) {
        document.getElementById('scene')!.style.transform = `scale(1) rotateX(20deg)`;
    }
    camera.style.display = "unset";

    // Center the scene in the viewport
    camera.style.left = left;
    camera.style.top = top;

    // Set the new value for the CSS variable
    // Must use `parseInt`
    const x = parseInt(rootStyles.getPropertyValue('--font-size'));
    document.documentElement.style.setProperty('--font-size-out', `${x * Scene.scale}px`);

    HoverCard.updateRect()
}

