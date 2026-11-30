import { CardImages } from '../module/card_images.js';

// Statistics images are ordinary <img> elements rather than board cards.
// Scheme art can be a native landscape bitmap or the old sideways portrait.
export function statisticsCardThumbnail(source: string, landscape: boolean, detectNativeLandscape = false): HTMLElement {
    const frame = document.createElement('span');
    frame.className = 'statistics-card-thumbnail';
    if (landscape) frame.classList.add('landscape');
    const img = document.createElement('img');
    img.alt = source;
    const update = () => {
        if (!img.naturalWidth || !img.naturalHeight) return;
        const nativeLandscape = img.naturalWidth > img.naturalHeight;
        frame.dataset.artOrientation = nativeLandscape ? 'landscape' : 'portrait';
        if (detectNativeLandscape && nativeLandscape) frame.classList.add('landscape');
    };
    img.addEventListener('load', update);
    frame.append(img);
    CardImages.setImage(img, source);
    if (img.complete) update();
    return frame;
}

